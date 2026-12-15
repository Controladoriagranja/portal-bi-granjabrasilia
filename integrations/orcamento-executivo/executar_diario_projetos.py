"""Coleta diária de Projetos: 00h30, uma fotografia por data, contas 1–3."""
from pathlib import Path
from datetime import datetime,date
from zoneinfo import ZoneInfo
import argparse,json,os,sys,subprocess,msvcrt,ctypes,traceback
BASE=Path(__file__).resolve().parent
AGENDA=Path(r'C:\BI_Granja\Automacao\Agenda_2h')
CONFIG=json.loads((BASE/'agendamento.json').read_text(encoding='utf-8-sig'))
def save(path,value):
 tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(path)
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--simular',action='store_true');parser.add_argument('--referencia');args=parser.parse_args()
 current=datetime.now(ZoneInfo(CONFIG['fuso']));reference=date.fromisoformat(args.referencia)if args.referencia else current.date()
 checkpoint=Path(r'\\192.168.1.139\Controladoria\BI_Granja\Exportacoes\Suprimentos\Controle Projetos')/reference.strftime('%Y%m%d')/'estado.json'
 if args.simular:
  print(json.dumps({**CONFIG,'referencia':reference.isoformat(),'checkpoint':str(checkpoint),'somente_simulacao':True},ensure_ascii=True));return 0
 if reference>current.date():raise ValueError('Referência futura')
 pause=AGENDA/'pausa_periodica.json'
 rule=json.loads(pause.read_text(encoding='utf-8-sig'))if pause.exists()else{}
 if rule.get('ativa') and 'projetos' not in rule.get('setores_permitidos',[]):
  save(BASE/'estado_diario.json',{'status':'PAUSADO_POR_SOLICITACAO','verificado_em':current.isoformat()});return 75
 with (BASE/'execucao_diaria.lock').open('a+b')as lock:
  lock.seek(0,2)
  if not lock.tell():lock.write(b'0');lock.flush()
  lock.seek(0)
  try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
  except OSError:return 0
  try:
   state=json.loads(checkpoint.read_text(encoding='utf-8-sig'))if checkpoint.exists()else{}
   if state.get('status')=='IMPORTADO':
    save(BASE/'estado_diario.json',{'status':'JA_ATUALIZADO','referencia':reference.isoformat(),'verificado_em':current.isoformat(),'importacao':state.get('importacao')});return 0
   folder=BASE/'logs_diarios';folder.mkdir(exist_ok=True)
   env={**os.environ,'AGROSYS_POOL_CONTAS':'1,2,3','PYTHONIOENCODING':'utf-8','PYTHONUNBUFFERED':'1'};env.pop('AGROSYS_CONTA_FIXA',None)
   save(BASE/'estado_diario.json',{'status':'EXECUTANDO','referencia':reference.isoformat(),'inicio':current.isoformat(),'checkpoint':str(checkpoint),'contas':[1,2,3]})
   ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
   with (folder/(reference.strftime('%Y%m%d')+'.log')).open('a',encoding='utf-8')as log:
    code=subprocess.run([str(Path(sys.executable).with_name('python.exe')),'-u',str(BASE/'coletar_projetos.py'),'--referencia',reference.isoformat()],stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,env=env,creationflags=subprocess.CREATE_NO_WINDOW,timeout=8100).returncode
   save(BASE/'estado_diario.json',{'status':'OK'if code==0 else 'PENDENTE','referencia':reference.isoformat(),'fim':datetime.now(ZoneInfo(CONFIG['fuso'])).isoformat(),'codigo':code,'checkpoint':str(checkpoint)})
   return code
  finally:
   ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
   lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
if __name__=='__main__':
 try:raise SystemExit(main())
 except Exception:
  with (BASE/'falha_diaria.log').open('a',encoding='utf-8')as log:traceback.print_exc(file=log)
  raise SystemExit(1)
