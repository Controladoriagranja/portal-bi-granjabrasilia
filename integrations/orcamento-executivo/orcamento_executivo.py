"""Visão executiva do orçamento: contas oficiais, sem somar seus subtotais."""
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from calendar import monthrange
from zoneinfo import ZoneInfo
import json
from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from comercial_acesso import identity

COMPANIES = {'grupo':'Grupo Brasília','brasilia':'Granja Brasília','salome':'Granja Salomé','beira-rio':'Beira Rio','aas':'AAS'}
ACCOUNTS = {'200':'Receita operacional líquida','300':'Custo dos produtos e serviços vendidos','400':'Despesas operacionais','700':'EBITDA / LAJIDA / Lucro bruto','750':'EBIT / LAJIR / Lucro operacional','900':'Resultado do exercício'}
ZERO = Decimal(0)

def admin(user):
    return user.get('isAdmin') is True or str(user.get('role') or '').strip().lower() == 'admin' or str(user.get('perfil') or '').strip().lower() == 'admin'

async def authorize(request: Request):
    user = await run_in_threadpool(identity, request)
    if not admin(user):
        raise HTTPException(403, 'Dashboard de orçamento disponível somente para administradores.')

def month_shift(month, offset):
    n = month.year * 12 + month.month - 1 + offset
    return date(n // 12, n % 12 + 1, 1)

def serial(value):
    if isinstance(value, dict): return {k: serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)): return [serial(v) for v in value]
    if isinstance(value, (date, datetime)): return value.isoformat()
    if isinstance(value, Decimal): return float(value)
    return value

def build(rows, reference):
    current = reference.replace(day=1)
    previous = month_shift(current, -1)
    year_previous = month_shift(previous, -12)
    chart_months = [month_shift(current, i) for i in range(-11, 1)]
    year_months = [date(current.year, i, 1) for i in range(1, current.month + 1)]
    by_month = {}
    # A fonte possui uma chave única por mês/área/conta. Somente os seis códigos
    # selecionados entram no cálculo; contas filhas nunca são somadas aos pais.
    seen = set()
    for r in rows:
        key = (r['mes'], r['area'], r['conta'])
        if key in seen: raise ValueError('Conta duplicada na base de orçamento.')
        seen.add(key)
        values = by_month.setdefault(r['mes'], {'valores':{code:ZERO for code in ACCOUNTS}, 'referencia':r['referencia'], 'areas':set()})
        values['areas'].add(r['area'])
        values['referencia'] = max(values['referencia'], r['referencia'])
        if r['conta'] in ACCOUNTS: values['valores'][r['conta']] += r['realizado']
    def point(month):
        v = by_month.get(month)
        values = v['valores'] if v else {code:None for code in ACCOUNTS}
        revenue = values['200']
        return {'mes':month, 'disponivel':v is not None, 'referencia':v['referencia'] if v else None, 'valores':values,
                'percentuais':{code:((abs(value) if code in ('300','400') else value)/abs(revenue)*100 if revenue else None) for code,value in values.items()}}
    missing = [m for m in year_months if m not in by_month]
    annual_values = {code:sum((by_month[m]['valores'][code] for m in year_months if m in by_month), ZERO) if not missing else None for code in ACCOUNTS}
    return serial({'referencia':reference, 'atualizado_em':max((r['carregado_em'] for r in rows), default=None),
        'ano':current.year, 'meses_ausentes_ano':missing, 'acumulados':{'ano':{'valores':annual_values,'meses_disponiveis':len(year_months)-len(missing),'meses_esperados':len(year_months)},
        'mes_atual':point(current),'mes_anterior':point(previous),'mes_anterior_ano_anterior':point(year_previous)},
        'mensal':[point(m) for m in chart_months], 'quantidade_areas':len({r['area'] for r in rows})})

def mappings():
    return json.loads(Path(__file__).with_name('orcamento_executivo_empresas.json').read_text(encoding='utf-8'))

def criar_router_orcamento_executivo(banco):
    router = APIRouter(prefix='/api/controladoria/orcamento-executivo', dependencies=[Depends(authorize)], tags=['Orçamento executivo'])
    @router.get('/painel')
    def painel(empresa: str='grupo', referencia: date|None=None):
        today = datetime.now(ZoneInfo('America/Sao_Paulo')).date()
        reference = referencia or today
        if reference < today:
            reference = min(today, reference.replace(day=monthrange(reference.year,reference.month)[1]))
        if reference > today or reference.year < 2020: raise HTTPException(422, 'Referência inválida.')
        if empresa not in COMPANIES: raise HTTPException(422, 'Empresa inválida.')
        mapping = mappings()
        ids = mapping.get('areas', {}).get(empresa)
        if empresa == 'grupo':
            ids = sorted({area for values in mapping['areas'].values() for area in values})
        start = min(reference.replace(month=1, day=1), month_shift(reference.replace(day=1), -13))
        with banco() as c:
            available = c.execute('SELECT min(mes) inicio,max(mes) fim FROM orcamento_html.acompanhamento_atual').fetchone()
            if empresa != 'grupo' and not ids:
                return {'ok':True, 'empresa':empresa, 'empresa_nome':COMPANIES[empresa], 'configuracao_pendente':True,
                        'aviso':'Falta confirmar quais áreas do orçamento pertencem a '+COMPANIES[empresa]+'. Nenhum valor de outra empresa foi utilizado.', 'empresas':COMPANIES, 'contas':ACCOUNTS, 'base':serial(available)}
            where = ' AND area=ANY(%s)'
            args = [start, reference.replace(day=1), ['AREA', *ACCOUNTS]]
            args.append([str(x) for x in ids])
            rows = c.execute('SELECT mes,area,conta,realizado,referencia,carregado_em FROM orcamento_html.acompanhamento_atual WHERE mes BETWEEN %s AND %s AND conta=ANY(%s)'+where+' ORDER BY mes,area,conta', args).fetchall()
        result = build(rows, reference)
        current_refs = [r['referencia'] for r in rows if r['mes']==reference.replace(day=1)]
        return {'ok':True, 'empresa':empresa, 'empresa_nome':COMPANIES[empresa], 'empresas':COMPANIES, 'contas':ACCOUNTS,
                'configuracao_pendente':False, 'vinculos':mapping['areas'], 'base':serial(available), 'dados_ate':min(reference,max(current_refs)).isoformat() if current_refs else None,
                'aviso':('Consolidado das áreas da base de orçamento. O vínculo por empresa aguarda confirmação.' if not mapping.get('completo') and empresa=='grupo' else ''), **result}
    return router
