"""Bi Econômico - Financeiro: fotografia integral do Controle de Projetos."""
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import sys,json,time,os,argparse
ROOT=Path(r'\\192.168.1.139\Controladoria\BI_Granja')
OUT=ROOT/'Exportacoes/Suprimentos/Controle Projetos'
STATE=Path(__file__).with_name('coleta.json')
CONFIG=json.loads(Path(__file__).with_name('agendamento.json').read_text(encoding='utf-8-sig'))
def save(data):
    tmp=STATE.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(STATE)
def main():
    global STATE
    parser=argparse.ArgumentParser();parser.add_argument('--referencia');args=parser.parse_args()
    now=datetime.now(ZoneInfo('America/Sao_Paulo'))
    reference=datetime.fromisoformat(args.referencia).date()if args.referencia else now.date()
    if reference>now.date():raise ValueError('Referência futura')
    if args.referencia:STATE=OUT/reference.strftime('%Y%m%d')/'estado.json'
    STATE.parent.mkdir(parents=True,exist_ok=True)
    state=json.loads(STATE.read_text(encoding='utf-8'))if STATE.exists()else{}
    if state.get('status')=='SOLICITADO'and state.get('processo'):
        ready=OUT/reference.strftime('%Y%m%d')/f"controle_projetos_empresa1_{state['processo']}.html"
        if ready.is_file():state.update(status='BAIXADO',arquivo=str(ready));save(state)
    if state.get('status')in ('BAIXADO','IMPORTADO')and Path(state['arquivo']).is_file():
        from projetos_dados import ingest
        result=ingest(state['arquivo'],base_aprovada=state.get('base_aprovada')is True);state.update(status='IMPORTADO',importacao=result);save(state);print(json.dumps(result),flush=True);return
    sys.path.insert(0,str(ROOT/'Agrosys_Extractor'))
    os.environ['AGROSYS_POOL_CONTAS']=','.join(map(str,CONFIG['contas_permitidas']))
    if state.get('status')=='SOLICITADO':
        from Core.agrosys_contas import carregar_config,contas_configuradas
        original=next((n for n,user,_ in contas_configuradas(carregar_config())if user==state.get('usuario')and n in CONFIG['contas_permitidas']),None)
        if original is None:raise RuntimeError('Conta original do processo não localizada entre 1, 2 e 3')
        os.environ['AGROSYS_CONTA_FIXA']=str(original)
    elif os.environ.get('AGROSYS_CONTA_FIXA')and int(os.environ['AGROSYS_CONTA_FIXA'])not in CONFIG['contas_permitidas']:
        raise RuntimeError('Projetos permite somente contas 1, 2 ou 3')
    from Core.agrosys_runtime import BASE_AGROSYS,USUARIO_AGROSYS,SENHA_AGROSYS,PASTA_HTML
    from Core.agrosys_engine import AgrosysEngine
    from bs4 import BeautifulSoup
    end=reference.strftime('%d/%m/%Y')
    folder=OUT/reference.strftime('%Y%m%d');folder.mkdir(parents=True,exist_ok=True)
    state=json.loads(STATE.read_text(encoding='utf-8'))if STATE.exists()else{}
    ag=AgrosysEngine(BASE_AGROSYS,USUARIO_AGROSYS,SENHA_AGROSYS,PASTA_HTML);ag.deadline_tarefa=time.monotonic()+int(CONFIG['espera_maxima_segundos'])
    try:
        ag.login();ag.configurar_unidade('1','30068','27932')
        url,html=ag.abrir_tela('/webpro/weball/wrc750d01','30068')
        if not BeautifulSoup(html,'html.parser').find('input',attrs={'name':'vpjt-codigo'}):
            (folder/'formulario_invalido.html').write_text(html,encoding='utf-8');raise RuntimeError('Formulário Controle de Projetos não localizado')
        if state.get('status')=='BAIXADO'and Path(state['arquivo']).is_file():print('JA_BAIXADO',flush=True);return
        if state.get('status')=='SOLICITADO':
            if state['usuario']!=USUARIO_AGROSYS:raise RuntimeError('Retomar com a conta original')
            process=state['processo']
        else:
            if state.get('status')=='RESERVADO':raise RuntimeError('Conferir processo não confirmado antes de redisparar')
            payload={'vpjt-codigo':'0','vuni-unidade':'0','vccu-ccusto':'0','vcon-conta':'0','vsel-projetos':'T','vstatus':'0','vtipo-execom':'T','vdata1':'01/01/2019','vdata2':end,'vdtmov1':'01/01/2019','vdtmov2':end,'vsel-listar':'1','vsel-oc':'1','vpad-btdisp.x':'Disparar'}
            state={'status':'RESERVADO','usuario':USUARIO_AGROSYS,'empresa':'1','payload':payload,'iniciado_em':now.isoformat()};save(state)
            response=ag.disparar_relatorio(url,payload);(folder/'disparo_projetos.html').write_text(response,encoding='utf-8');process=ag.capturar_processo(response)
            if not process:raise RuntimeError('Processo não confirmado; conferir Reports antes de repetir')
            state.update(status='SOLICITADO',processo=process);save(state)
        response=ag.session.get(BASE_AGROSYS+'/webpro/webpad/wppd004c',timeout=45)
        report=BeautifulSoup(response.content,'html.parser')
        (folder/'reports_diagnostico.html').write_text(str(report),encoding='utf-8')
        for tr in report.find_all('tr'):
            if str(process)in tr.get_text(' ',strip=True):print('SITUACAO_REPORTS',tr.get_text(' ',strip=True),flush=True)
        if not state.get('popup_confirmado'):
            popup=ag.session.get(BASE_AGROSYS+'/webpro/webpad/wpd007m1',params={'vpad-modo':'INC','vmodal':'1','vparam':f'{int(process):010d}','vcampo':'','vpadForm':'yes'},headers={'Referer':url,'User-Agent':'Mozilla/5.0'},timeout=60)
            popup.raise_for_status();(folder/f'confirmacao_{process}.html').write_text(popup.text,encoding='utf-8')
            if 'efetuada com sucesso'not in BeautifulSoup(popup.text,'html.parser').get_text(' ',strip=True).lower():raise RuntimeError('Confirmação de solicitação não reconhecida; conferir o processo no Agrosys')
            state['popup_confirmado']=True;save(state);print('SOLICITACAO_CONFIRMADA',process,flush=True)
        html=ag.baixar_relatorio(process,url,espera=int(CONFIG['intervalo_consulta_segundos']),manter_processo=True)
        if '\ufffd' in html:
            response=ag.session.get(f'{BASE_AGROSYS}/sistema/reports/{USUARIO_AGROSYS}-{int(process):010d}.php',timeout=45)
            response.raise_for_status();html=response.content.decode('cp1252')
        if 'Controle de Projetos'not in BeautifulSoup(html,'html.parser').get_text(' ',strip=True):raise RuntimeError('Relatório incompatível')
        target=folder/f'controle_projetos_empresa1_{process}.html';tmp=target.with_suffix('.tmp');tmp.write_text(html,encoding='utf-8');tmp.replace(target)
        state.update(status='BAIXADO',arquivo=str(target),finalizado_em=datetime.now(ZoneInfo('America/Sao_Paulo')).isoformat());save(state);print('BAIXADO',target,flush=True)
        from projetos_dados import ingest
        result=ingest(target);state.update(status='IMPORTADO',importacao=result);save(state);print(json.dumps(result),flush=True)
    finally:ag.session.close()
if __name__=='__main__':main()
