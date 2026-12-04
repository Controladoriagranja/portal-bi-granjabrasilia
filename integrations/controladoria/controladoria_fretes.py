"""Conferência de fretes: leitura da exportação oficial, sem ações de pagamento."""
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from threading import Lock
from time import monotonic
import json, re
from urllib.request import Request as HttpRequest
from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from comercial_acesso import identity, OPENER, CENTRAL

UNITS={'10':'Ave Nova','111':'Real Alimentos','180':'CD Ribeirão das Neves'}
SITUATIONS=['Pendente de lançamento','Pendente de pagamento','Cadastro incompleto','Ausente na última consulta','Outros status']
_cache={'at':0,'version':None,'rows':[],'updated':None}
_lock=Lock()

def clean(value):
    value=str(value or '').strip()
    return '' if value in {'-','—','0','0.0','nan','None'} else value

def number(value):
    text=clean(value)
    if not text:return None
    try:return float(Decimal(text.replace('.','').replace(',','.')) if ',' in text else Decimal(text))
    except InvalidOperation:return None

def day(value):
    try:return date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:return None

def unit(source):
    source=source.lower()
    if '/frete/frete_avenova' in source:return '10'
    if '/frete/frete_real' in source:return '111'
    if '/frete/frete_cdribeiraodasneves' in source:return '180'
    return ''

def span(source):
    matches=re.findall(r'(\d{2}-\d{2}-\d{4}|\d{4}-\d{2}-\d{2})',source)
    if len(matches)<2:return 9999
    try:
        dates=[datetime.strptime(s,'%Y-%m-%d' if len(s.split('-')[0])==4 else '%d-%m-%Y').date() for s in matches[:2]]
        return abs((dates[1]-dates[0]).days)
    except ValueError:return 9999

def prepare(raw):
    # Escolhe a exportação de menor intervalo e mais recente para cada resumo.
    # Mantém todos os CT-es da mesma exportação; não apaga a evidência do alerta.
    snapshots=defaultdict(list)
    for r in raw:
        r=dict(r);r['unidade']=unit(r['source'])
        if not r['unidade'] or not day(r['data']):continue
        if not clean(r['oc']).isdigit() or not clean(r['resumo']).isdigit():continue
        r['empresa']='01';r['oc']=clean(r['oc']);r['resumo']=clean(r['resumo'])
        key=(r['empresa'],r['unidade'],r['oc'],r['resumo'])
        priority=(-span(r['source']),str(r.get('updated') or ''),r['source'])
        snapshots[key].append((priority,r))
    result=[]
    for group,records in snapshots.items():
        distinct={};priorities={}
        preferred=max(priority for priority,r in records)
        for priority,r in records:
            for k in ('cte','titulo','nota','status','romaneio','transportador'):r[k]=clean(r[k])
            r['status']=r['status'].upper()
            r['data']=day(r['data']);r['vencimento']=day(r['vencimento']);r['pagamento']=day(r['pagamento'])
            r['frete_total']=number(r['frete_total']);r['frete']=number(r['frete'])
            r['situacao']=('Pendente de lançamento' if not r['cte'] and not r['titulo'] else
                'Cadastro incompleto' if not r['cte'] or not r['titulo'] else
                'Pendente de pagamento' if r['status']=='PL' else 'Outros status')
            r['unidade_nome']=UNITS[r['unidade']]
            r['ultima_visualizacao']=str(r.get('updated') or '')
            r['presente']=priority==preferred and r.get('source_current',True)
            if not r['presente']:r['situacao']='Ausente na última consulta'
            key=(r['cte'],r['nota'],r['transportador'],r['romaneio'])
            if key not in priorities or priority>priorities[key]:
                distinct[key]=r;priorities[key]=priority
        # Um conhecimento preenchido posteriormente substitui a versão vazia
        # somente na visão corrente. A versão original permanece na auditoria.
        filled={(r['nota'],r['transportador'],r['romaneio']) for r in distinct.values() if r['cte']}
        distinct={k:r for k,r in distinct.items() if r['cte'] or (r['nota'],r['transportador'],r['romaneio']) not in filled}
        ctes={r['cte'] for r in distinct.values() if r['cte']}
        for r in distinct.values():
            r['ctes_distintos']=len(ctes);r['duplicidade']=len(ctes)>1
            r['grupo']='|'.join(group)
            result.append({k:v for k,v in r.items() if k not in {'source','updated','source_current'}})
    return result

SQL="""WITH latest AS MATERIALIZED (
 SELECT DISTINCT ON(caminho) caminho,id FROM controladoria.fretes_coletas
 ORDER BY caminho,origem_atualizado_em DESC,id DESC
) SELECT d._origem_arquivo source,d._capturado_em updated,
 d._versao_id=l.id source_current,
 d.c_data_x000d_de_entrega_1 data,d.c_ordem_x000d_de_carga_2 oc,
 d.c_resumo_x000d_de_frete_6 resumo,d.c_conhecimento_7 cte,d.c_titulo_9 titulo,
 d.c_nota_8 nota,d.c_status_10 status,d.c_romaneio_5 romaneio,
 d.c_transportador_4 transportador,d.c_data_x000d_de_vencimento_11 vencimento,
 d.c_data_x000d_de_pagamento_12 pagamento,d.c_frete_total_x000d_r_19 frete_total,
 d.c_frete_x000d_r_16 frete
 FROM controladoria.fretes_auditoria d JOIN latest l ON l.caminho=d._origem_arquivo
 WHERE trim(d.c_ordem_x000d_de_carga_2) ~ '^[0-9]+$'
 AND trim(d.c_resumo_x000d_de_frete_6) ~ '^[0-9]+$'
 AND d.c_data_x000d_de_entrega_1 ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}'"""

def dataset(banco):
    with _lock:
        if _cache['at'] and monotonic()-_cache['at']<60:return _cache
        with banco() as c:
            meta=c.execute("SELECT count(*) n,max(origem_atualizado_em) updated,max(id)::text version FROM controladoria.fretes_coletas").fetchone()
            if meta['version']!=_cache['version']:
                rows=prepare(c.execute(SQL).fetchall())
                _cache.update(rows=rows,version=meta['version'],updated=meta['updated'].isoformat() if meta['updated'] else None)
        _cache['at']=monotonic()
        return _cache

async def authorize(request:Request):
    user=await run_in_threadpool(identity,request)
    if user.get('isAdmin') is True or str(user.get('role','')).lower() in {'admin','director'}:return
    token=request.headers.get('x-portal-authorization','')
    try:
        with OPENER.open(HttpRequest(CENTRAL.split('/api/')[0]+'/api/portal-data',headers={'Authorization':token}),timeout=15) as response:catalog=json.load(response)
        reports=catalog.get('data',catalog).get('reports',[])
        for report in reports:
            if '/portal-bi-granjabrasilia/controladoria/' not in str(report.get('url','')):continue
            rid=str(report.get('dbId') or report.get('id') or '')
            if not rid.isdigit():continue
            with OPENER.open(HttpRequest(CENTRAL.rsplit('/',1)[0]+'/report-access?report_id='+rid,headers={'Authorization':token}),timeout=15) as response:access=json.load(response)
            if access.get('allowed') is True:return
    except Exception:raise HTTPException(503,'Não foi possível validar o acesso à Controladoria.') from None
    raise HTTPException(403,'Solicite acesso ao relatório de Conferência de Fretes na CENTRAL.')

def selected(value):return set(filter(None,value.split(',')))

def filter_rows(rows,inicio=None,fim=None,unidade='',situacao='',alerta='',q='',grupo='',transportador=''):
    result=[];units=selected(unidade);situations=selected(situacao);carriers=selected(transportador)
    for r in rows:
        if inicio and r['data']<str(inicio):continue
        if fim and r['data']>str(fim):continue
        if units and r['unidade'] not in units:continue
        if situations and r['situacao'] not in situations:continue
        if carriers and r['transportador'] not in carriers:continue
        if alerta=='duplicidade' and not r['duplicidade']:continue
        if grupo and r['grupo']!=grupo:continue
        if q and q.casefold() not in ' '.join(str(r[k]) for k in ('oc','resumo','cte','titulo','nota','transportador')).casefold():continue
        result.append(r)
    return result

def criar_router_controladoria(banco):
    router=APIRouter(prefix='/api/controladoria',dependencies=[Depends(authorize)],tags=['Controladoria'])
    @router.get('/fretes')
    def fretes(inicio:date|None=None,fim:date|None=None,unidade:str='',situacao:str='',alerta:str='',q:str='',grupo:str='',transportador:str='',ordenar:str='data',desc:bool=True,pagina:int=1,tamanho:int=200):
        if inicio and fim and inicio>fim:raise HTTPException(422,'Período inválido.')
        if pagina<1 or not 1<=tamanho<=500:raise HTTPException(422,'Paginação inválida.')
        where=['TRUE'];args=[]
        if inicio:where.append('data>=%s');args.append(inicio)
        if fim:where.append('data<=%s');args.append(fim)
        for key,value in [('unidade',unidade),('situacao',situacao),('transportador',transportador)]:
            if value:where.append(key+'=ANY(%s)');args.append(list(selected(value)))
        if alerta=='duplicidade':where.append('duplicidade')
        if grupo:where.append('grupo=%s');args.append(grupo)
        if q:
            where.append("concat_ws(' ',oc,resumo,cte,titulo,nota,transportador) ILIKE %s ESCAPE '~'")
            args.append('%'+q.replace('~','~~').replace('%','~%').replace('_','~_')+'%')
        keys={'data':'data','unidade_nome':"payload->>'unidade_nome'",'oc':'oc','resumo':'resumo','cte':'cte','titulo':'titulo','nota':'nota','status':'status','vencimento':"payload->>'vencimento'",'pagamento':"payload->>'pagamento'",'frete_total':'frete_total','transportador':'transportador','situacao':'situacao','ctes_distintos':"(payload->>'ctes_distintos')::int",'romaneio':"payload->>'romaneio'"}
        if ordenar not in keys:raise HTTPException(422,'Coluna inválida.')
        expression=keys[ordenar]
        if ordenar in {'oc','resumo','cte','titulo','nota','romaneio'}:expression="CASE WHEN "+expression+" ~ '^[0-9]+$' THEN ("+expression+")::numeric END"
        predicate=' AND '.join(where)
        with banco() as c:
            meta=c.execute("SELECT atualizado_em,consolidado_em FROM controladoria.fretes_estado WHERE chave='fretes'").fetchone()
            if not meta:raise HTTPException(503,'A primeira conferência dos fretes está sendo preparada.')
            summary=c.execute("SELECT count(*) total,count(DISTINCT grupo) FILTER(WHERE duplicidade) duplicidades,count(*) FILTER(WHERE duplicidade) registros_alerta,coalesce(sum(frete_total),0) valor FROM controladoria.fretes_painel WHERE "+predicate,args).fetchone()
            counts=c.execute('SELECT situacao,count(*) n FROM controladoria.fretes_painel WHERE '+predicate+' GROUP BY situacao',args).fetchall()
            rows=c.execute('SELECT payload FROM controladoria.fretes_painel WHERE '+predicate+' ORDER BY '+expression+(' DESC' if desc else ' ASC')+' NULLS LAST,grupo,cte,nota LIMIT %s OFFSET %s',[*args,tamanho,(pagina-1)*tamanho]).fetchall()
            carriers=c.execute("SELECT DISTINCT transportador FROM controladoria.fretes_painel WHERE transportador<>'' ORDER BY 1").fetchall()
        total=summary.pop('total');summary['valor']=float(summary['valor'])
        summary.update({s:0 for s in SITUATIONS});summary.update({r['situacao']:r['n'] for r in counts})
        return {'ok':True,'atualizado_em':meta['atualizado_em'].isoformat() if meta['atualizado_em'] else None,'total':total,'mais':pagina*tamanho<total,'dados':[r['payload'] for r in rows],'resumo':summary,'opcoes':{'unidades':UNITS,'situacoes':SITUATIONS,'transportadores':[r['transportador'] for r in carriers]}}
    return router
