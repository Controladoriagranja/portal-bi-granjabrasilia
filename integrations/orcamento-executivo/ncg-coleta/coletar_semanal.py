"""Relatório Gerencial wge130d: empresas sequenciais, processo retomável e importação API."""
from pathlib import Path
import os,sys,json,time,subprocess
from datetime import datetime
ROOT=Path(r"\\192.168.1.139\Controladoria\BI_Granja")
now=datetime.now();start_index=now.year*12+now.month-1-3;start_year,start_month=divmod(start_index,12);start_month+=1
OUT=ROOT/('Exportacoes/Controladoria/NCG/semanal/'+now.strftime('%Y%m%d'))
OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(ROOT/'Agrosys_Extractor'))
os.environ['AGROSYS_POOL_CONTAS']='2'
os.environ['AGROSYS_CONTA_FIXA']='2'
# Filtros exatamente como enviados; somente a empresa muda.
PAYLOAD={'vemp-empresa-cons':'','vemp-nome-cons':'Consolidadas','vfil-filial-cons':'','vfil-nome-cons':'','vuni-unidade-cons':'','vuni-nome-cons':'','vccu-ccusto-cons':'','vccu-nome-cons':'','vmes-ini':str(start_month),'vano-ini':str(start_year),'vmes-fim':str(now.month),'vano-fim':str(now.year),'vpla-plano':'152','vcta-ctaaux':'','vcon-grau':'8','vconstc':'N','vagrupar':'N','vexibtotal':'S','vmstr-med':'N','vmstr-perc':'N','vpad-btdisp.x':'Disparar'}
statefile=OUT/'estado.json'
state=json.loads(statefile.read_text(encoding='utf-8')) if statefile.exists() else {}
# Uma conta por execução; retomadas mantêm a conta do processo original.
if any(isinstance(v,dict) and v.get('status')=='SOLICITADO' for v in state.values()) and state.get('conta')!=2:raise RuntimeError('Existe processo pendente em outra conta; conferir antes de trocar')
from Core.agrosys_runtime import BASE_AGROSYS,USUARIO_AGROSYS,SENHA_AGROSYS,PASTA_HTML
from Core.agrosys_engine import AgrosysEngine
from Core.agrosys_contas import carregar_config,contas_configuradas
from bs4 import BeautifulSoup
state['conta']=next(n for n,u,_ in contas_configuradas(carregar_config()) if u==USUARIO_AGROSYS)
def save():
 tmp=statefile.with_suffix('.tmp');tmp.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(statefile)
ag=AgrosysEngine(BASE_AGROSYS,USUARIO_AGROSYS,SENHA_AGROSYS,PASTA_HTML)
try:
 ag.login();ag.configurar_unidade('1','30032','26464')
 # Mesma lista de empresas confirmada nas coletas de Projetos.
 if not state.get('empresas'):
  state['empresas']=[{'codigo':str(code),'nome':'Empresa '+str(code)} for code in range(1,20)];save()
 for company in state['empresas']:
  code=company['codigo'];item=state.setdefault(code,{})
  if item.get('status')=='IMPORTADO':continue
  ag.deadline_tarefa=time.monotonic()+7200
  for attempt in range(3):
   ag.configurar_unidade('1','30032','26464')
   ag.session.cookies.set('semp-empresa',code,domain='sistema.granjabrasilia.com.br',path='/')
   url,form=ag.abrir_tela('/webpro/webctb/wge130d','30032')
   if BeautifulSoup(form,'html.parser').find(attrs={'name':'vpla-plano'}):break
   (OUT/('formulario_erro_'+code+'.html')).write_text(form,encoding='utf-8')
   time.sleep(5);ag.login()
  else:raise RuntimeError('Formulário gerencial indisponível após três tentativas para empresa '+code)
  if not item.get('processo'):
   if item.get('status')=='RESERVADO':raise RuntimeError('Conferir solicitação não confirmada antes de repetir')
   payload=dict(PAYLOAD);payload['vemp-empresa-cons']='';payload['vemp-nome-cons']='Consolidadas'
   item.update(status='RESERVADO',payload=payload);save()
   response=ag.disparar_relatorio(url,payload);process=ag.capturar_processo(response)
   (OUT/('disparo_'+code+'.html')).write_text(response,encoding='utf-8')
   if not process:raise RuntimeError('Processo não confirmado; não redisparar automaticamente')
   item.update(status='SOLICITADO',processo=process);save()
  if item.get('status')=='BAIXADO' and Path(item.get('arquivo','')).is_file():
   subprocess.run([sys.executable,'C:/BI_Granja/API/api_zootecnico/ncg_financeiro.py',item['arquivo'],code,company['nome']],check=True)
   item.update(status='IMPORTADO',finalizado_em=datetime.now().isoformat());save();continue
  process=item['processo']
  if not item.get('confirmado'):
   resp=ag.session.get(BASE_AGROSYS+'/webpro/webpad/wpd007m1',params={'vpad-modo':'INC','vmodal':'1','vparam':f'{int(process):010d}','vcampo':'','vpadForm':'yes'},headers={'Referer':url},timeout=60)
   if 'efetuada com sucesso' not in BeautifulSoup(resp.content,'html.parser').get_text(' ',strip=True).lower():raise RuntimeError('Confirmação não reconhecida')
   item['confirmado']=True;save()
  html=ag.baixar_relatorio(process,url,espera=30,manter_processo=True)
  if '\ufffd' in html:
   response=ag.session.get(f'{BASE_AGROSYS}/sistema/reports/{USUARIO_AGROSYS}-{int(process):010d}.php',timeout=60);response.raise_for_status();html=response.content.decode('cp1252')
  target=OUT/('empresa_'+code+'.html');target.write_text(html,encoding='utf-8')
  item.update(status='BAIXADO',arquivo=str(target));save()
  subprocess.run([sys.executable,'C:/BI_Granja/API/api_zootecnico/ncg_financeiro.py',str(target),code,company['nome']],check=True)
  item.update(status='IMPORTADO',finalizado_em=datetime.now().isoformat());save();print('IMPORTADO',code,company['nome'],flush=True)
finally:ag.session.close()
