"""Bi Econômico - Financeiro — Controle de Projetos (Agrosys wrc750d01)."""
from datetime import datetime,date
from zoneinfo import ZoneInfo
from decimal import Decimal
from fastapi import APIRouter,HTTPException,Query

def situacao_prazo(row,today=None):
    today=today or datetime.now(ZoneInfo('America/Sao_Paulo')).date()
    situation=str(row.get('situacao')or'').upper()
    if 'CANCEL' in situation:return 'Cancelado'
    if 'ENCERR' in situation or 'CONCLU' in situation or str(row.get('status_projeto'))=='2' or row.get('encerramento'):return 'Encerrado'
    end=row.get('previsao_encerramento')
    if isinstance(end,str):end=date.fromisoformat(end[:10])
    return 'Sem previsão'if end is None else 'Atrasado'if end<today else 'No prazo'

def serial(row):
    return {k:float(v)if isinstance(v,Decimal)else v.isoformat()if isinstance(v,(date,datetime))else v for k,v in row.items()}

def criar_router_projetos(banco):
    router=APIRouter()
    def carga(conn,obrigatoria=True):
        if not conn.execute("SELECT to_regclass('orcamento_html.projetos_cargas') tabela").fetchone()['tabela']:
            if not obrigatoria:return None
            raise HTTPException(503,'A primeira coleta de Projetos ainda está em processamento.')
        found=conn.execute("SELECT id,carregado_em,parametros FROM orcamento_html.projetos_cargas WHERE status='OK' ORDER BY id DESC LIMIT 1").fetchone()
        if not found and not obrigatoria:return None
        if not found:raise HTTPException(503,'A primeira coleta de Projetos ainda está em processamento.')
        return found
    @router.get('/projetos')
    def projetos():
        with banco()as conn:
            current=carga(conn,obrigatoria=False)
            if current is None:return {'ok':True,'modulo':'Bi Econômico - Financeiro','projetos':[],'em_processamento':True,'mensagem':'Coletando o histórico de projetos de 2019 até hoje no Agrosys.'}
            rows=conn.execute("SELECT empresa,secoes#>>'{0,linhas,4,2}' empresa_nome,unidade,secoes#>>'{0,linhas,5,2}' unidade_nome,projeto,descricao,criacao,previsao_encerramento,situacao,valor_previsto,valor_real,valor_previsto-valor_real diferenca,secoes#>>'{0,linhas,1,1}' status_projeto,nullif(secoes#>>'{0,linhas,19,1}','') encerramento FROM orcamento_html.projetos WHERE carga_id=%s ORDER BY empresa,unidade,projeto",(current['id'],)).fetchall()
        return {'ok':True,'modulo':'Bi Econômico - Financeiro','atualizado_em':current['carregado_em'],'periodo':current.get('parametros',{}),'projetos':[serial({**r,'status':situacao_prazo(r)})for r in rows]}
    @router.get('/projetos/detalhe')
    def detalhe(empresa:str=Query(...,pattern=r'^\d{1,10}$'),unidade:str=Query(...,pattern=r'^\d{1,10}$'),projeto:str=Query(...,pattern=r'^\d{1,15}$')):
        with banco()as conn:
            current=carga(conn)
            row=conn.execute("SELECT empresa,secoes#>>'{0,linhas,4,2}' empresa_nome,unidade,secoes#>>'{0,linhas,5,2}' unidade_nome,projeto,descricao,criacao,previsao_encerramento,situacao,valor_previsto,valor_real,valor_previsto-valor_real diferenca,secoes#>>'{0,linhas,1,1}' status_projeto,nullif(secoes#>>'{0,linhas,19,1}','') encerramento,secoes FROM orcamento_html.projetos WHERE carga_id=%s AND empresa=%s AND unidade=%s AND projeto=%s",(current['id'],empresa,unidade,projeto)).fetchone()
        if not row:raise HTTPException(404,'Projeto não localizado na coleta atual.')
        sections=row.pop('secoes')
        return {'ok':True,'modulo':'Bi Econômico - Financeiro','atualizado_em':current['carregado_em'],'projeto':serial({**row,'status':situacao_prazo(row)}),'secoes':sections}
    return router
