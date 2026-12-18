"""Visão executiva do orçamento: contas oficiais, sem somar seus subtotais."""
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from calendar import monthrange
from zoneinfo import ZoneInfo
import json
from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from comercial_acesso import identity

COMPANIES = {'grupo':'Grupo Brasília','brasilia':'Granja Brasília','salome':'Granja Salomé','beira-rio':'Beira Rio','aas':'AAS'}
ACCOUNTS = {'200':'Receita operacional líquida','300':'Custo dos produtos e serviços vendidos','400':'Despesas operacionais','700':'EBITDA / LAJIDA / Lucro bruto','750':'EBIT / LAJIR / Lucro operacional','900':'Resultado do exercício','990':'RESULTADO LIQUIDO DO EXERCICIO','7000':'DEPRECIACAO','7500':'DESPESAS/RECEITAS FINANCEIRAS','7700':'OUTRAS RECEITAS E DESPESAS','8000':'IMPOSTOS DIVERSOS','8500':'PARTICIPACAO','9000':'INVESTIMENTO'}
ZERO = Decimal(0)

def admin(user):
    return user.get('isAdmin') is True or str(user.get('role') or '').strip().lower() in {'admin', 'director', 'diretor'} or str(user.get('perfil') or '').strip().lower() in {'admin', 'director', 'diretor'}

async def authorize(request: Request):
    user = await run_in_threadpool(identity, request)
    if not admin(user):
        raise HTTPException(403, 'Econômico Financeiro disponível somente para administradores e diretores.')

def month_shift(month, offset):
    n = month.year * 12 + month.month - 1 + offset
    return date(n // 12, n % 12 + 1, 1)

def serial(value):
    if isinstance(value, dict): return {k: serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)): return [serial(v) for v in value]
    if isinstance(value, (date, datetime)): return value.isoformat()
    if isinstance(value, Decimal): return float(value)
    return value

def build(rows, reference, selected_months=None):
    current = reference.replace(day=1)
    previous = month_shift(current, -1)
    year_previous = month_shift(current, -12)
    chart_months = selected_months or [month_shift(current, i) for i in range(-11, 1)]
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
        'mes_atual':point(current),'mes_anterior':point(previous),'mes_atual_ano_anterior':point(year_previous),'mes_anterior_ano_anterior':point(year_previous)},
        'mensal':[point(m) for m in chart_months], 'quantidade_areas':len({r['area'] for r in rows})})

def mappings():
    return json.loads(Path(__file__).with_name('orcamento_executivo_empresas.json').read_text(encoding='utf-8'))


# Sequência gerencial da DRE; os valores são os subtotais oficiais da origem.
DRE_CODES = '100 1000 1100 1500 200 300 3000 3100 3200 3298 3300 3400 3900 350 400 410 4000 4100 4300 4400 4900 510 5100 610 6000 6100 6200 6300 6400 6900 700 7000 750 7500 7503 7600 7700 800 8000 850 8500 900 9000 9100 9200 9400 9500 990'.split()
DRE_TOTALS = set('100 1500 200 300 350 400 410 510 610 700 750 800 850 900 990'.split())

def dre_plan_order(plan):
    children=defaultdict(list)
    indexed={r['conta']:r for r in plan}
    if len(indexed)!=len(plan):raise ValueError('Conta duplicada no Plano Auxiliar.')
    for row in plan:
        parent=str(row['superior'] or '0')
        if parent!='0' and parent not in indexed:raise ValueError('Conta superior ausente no Plano Auxiliar.')
        children[parent].append(row)
    result=[];seen=set()
    def walk(parent):
        for row in sorted(children[parent],key=lambda r:(r['sequencia'],int(r['conta']))):
            if row['conta'] in seen:raise ValueError('Hierarquia circular no Plano Auxiliar.')
            seen.add(row['conta']);result.append(row);walk(row['conta'])
    walk('0')
    if len(seen)!=len(plan):raise ValueError('Hierarquia incompleta no Plano Auxiliar.')
    return result


def build_rendimento(rows, mapping, plan):
    if not rows:return []
    ordered=dre_plan_order(plan)
    codes=[r['conta'] for r in ordered]
    catalog={r['conta']:r for r in ordered}
    companies = ['salome', 'beira-rio', 'brasilia', 'aas', 'grupo']
    values = {key:{} for key in companies}
    seen = set()
    for r in rows:
        identity = (r['area'], r['conta'])
        if identity in seen: raise ValueError('Conta duplicada na base de orçamento.')
        seen.add(identity)
        for key in companies:
            ids = {str(a) for v in mapping.values() for a in v} if key == 'grupo' else {str(a) for a in mapping[key]}
            if str(r['area']) in ids:
                values[key][r['conta']] = values[key].get(r['conta'], ZERO) + r['realizado']
    result = []
    for code in codes:
        source = catalog[code]
        cells = {}
        for key in companies:
            value = values[key].get(code)
            revenue = values[key].get('200')
            # Custos e despesas são participação absoluta; resultados preservam o sinal.
            numerator = abs(value) if value is not None and code not in ('350','700','750','800','850','900','990') else value
            cells[key] = {'valor': value, 'percentual': numerator / abs(revenue) * 100 if revenue and numerator is not None else None}
        result.append({'conta': code, 'descricao': '.'*(3*(source['grau']-1))+source['descricao'].lstrip('. '), 'grau':source['grau'], 'nivel':source['grau'], 'superior':source['superior'], 'sequencia':source['sequencia'], 'ordem':len(result), 'totalizador': source['grau']==1 or source['total'], 'empresas': cells})
    return serial(result)


def build_rendimento_anual(rows,mapping,plan,years,today):
    grouped=defaultdict(dict);seen=set();months=defaultdict(set)
    for r in rows:
        identity=(r['mes'],r['area'],r['conta'])
        if identity in seen:raise ValueError('Conta duplicada na base mensal de orçamento.')
        seen.add(identity);year=r['mes'].year;key=(r['area'],r['conta']);months[year].add(r['mes'])
        if key not in grouped[year]:grouped[year][key]={**r,'realizado':ZERO}
        grouped[year][key]['realizado']+=r['realizado']
    periods=[]
    for year in sorted(years):
        current=[r for r in rows if r['mes'].year==year]
        expected={date(year,m,1)for m in range(1,(today.month if year==today.year else 12)+1)}
        periods.append({'referencia':date(year,1,1).isoformat(),'ano':year,
                        'dados_ate':serial(max((r['referencia']for r in current),default=None)),
                        'contas':build_rendimento(list(grouped[year].values()),mapping,plan),
                        'quantidade_areas':len({r['area']for r in current}),
                        'quantidade_meses':len(months[year]),'meses_esperados':len(expected),
                        'meses_faltantes':serial(sorted(expected-months[year]))})
    return periods


def criar_router_orcamento_executivo(banco):
    router = APIRouter(prefix='/api/controladoria/orcamento-executivo', dependencies=[Depends(authorize)], tags=['Bi Econômico - Financeiro'])
    @router.get('/painel')
    def painel(empresa: str='grupo', referencia: date|None=None, meses: str|None=None, dia: date|None=None):
        today = datetime.now(ZoneInfo('America/Sao_Paulo')).date()
        reference = referencia or today
        selected=None
        if meses:
            try: selected=sorted({date.fromisoformat(v+'-01') for v in meses.split(',')})
            except ValueError: raise HTTPException(422,'Meses inválidos.')
            if not selected or len(selected)>24 or any(m.year<2020 or m>today for m in selected):
                raise HTTPException(422,'Selecione até 24 meses disponíveis, até a data atual.')
            reference=selected[-1]
        if dia and dia>today: raise HTTPException(422,'Dia inválido.')
        if reference < today:
            reference = min(today, reference.replace(day=monthrange(reference.year,reference.month)[1]))
        if reference > today or reference.year < 2020: raise HTTPException(422, 'Referência inválida.')
        if empresa not in COMPANIES: raise HTTPException(422, 'Empresa inválida.')
        mapping = mappings()
        ids = mapping.get('areas', {}).get(empresa)
        if empresa == 'grupo':
            ids = sorted({area for values in mapping['areas'].values() for area in values})
        start = min(reference.replace(month=1, day=1), month_shift(reference.replace(day=1), -13))
        if selected: start=min(start,selected[0])
        with banco() as c:
            available = c.execute('SELECT min(mes) inicio,max(mes) fim FROM orcamento_html.acompanhamento_atual').fetchone()
            if empresa != 'grupo' and not ids:
                return {'ok':True, 'empresa':empresa, 'empresa_nome':COMPANIES[empresa], 'configuracao_pendente':True,
                        'aviso':'Falta confirmar quais áreas do orçamento pertencem a '+COMPANIES[empresa]+'. Nenhum valor de outra empresa foi utilizado.', 'empresas':COMPANIES, 'contas':ACCOUNTS, 'base':serial(available)}
            where = ' AND area=ANY(%s)'
            args = [start, reference.replace(day=1), ['AREA', *ACCOUNTS]]
            args.append([str(x) for x in ids])
            if dia:
                rows=c.execute('''WITH escolhidas AS (SELECT DISTINCT ON (mes) id,mes,referencia,carregado_em
                    FROM orcamento_html.cargas WHERE mes BETWEEN %s AND %s AND referencia<=%s
                    ORDER BY mes,referencia DESC,carregado_em DESC,id DESC)
                    SELECT r.mes,r.area,r.conta,r.realizado,c.referencia,c.carregado_em FROM orcamento_html.registros r
                    JOIN escolhidas c ON c.id=r.carga_id WHERE r.conta=ANY(%s) AND r.area=ANY(%s)
                    ORDER BY r.mes,r.area,r.conta''',[start,reference.replace(day=1),dia,['AREA',*ACCOUNTS],[str(x) for x in ids]]).fetchall()
            else:
                rows = c.execute('SELECT mes,area,conta,realizado,referencia,carregado_em FROM orcamento_html.acompanhamento_atual WHERE mes BETWEEN %s AND %s AND conta=ANY(%s)'+where+' ORDER BY mes,area,conta', args).fetchall()
        result = build(rows, reference, selected)
        result['dia_consulta']=serial(dia)
        current_refs = [r['referencia'] for r in rows if r['mes']==reference.replace(day=1)]
        return {'ok':True, 'empresa':empresa, 'empresa_nome':COMPANIES[empresa], 'empresas':COMPANIES, 'contas':ACCOUNTS,
                'configuracao_pendente':False, 'vinculos':mapping['areas'], 'base':serial(available), 'dados_ate':min(reference,max(current_refs)).isoformat() if current_refs else None,
                'aviso':('Consolidado das áreas da base de orçamento. O vínculo por empresa aguarda confirmação.' if not mapping.get('completo') and empresa=='grupo' else ''), **result}
    @router.get('/filtros-dre')
    def filtros_dre():
        with banco() as c:
            periods=c.execute('SELECT DISTINCT mes,referencia FROM orcamento_html.cargas ORDER BY mes,referencia').fetchall()
            levels=c.execute('SELECT DISTINCT grau FROM orcamento_html.plano_auxiliar ORDER BY grau').fetchall()
        return {'ok':True,'periodos':serial(periods),'graus':[r['grau'] for r in levels],'empresas':COMPANIES}

    @router.get('/rendimento')
    def rendimento(referencia: date|None=None, meses: str|None=None, dia: date|None=None, agrupamento: str='mensal', anos: str|None=None):
        today = datetime.now(ZoneInfo('America/Sao_Paulo')).date()
        reference = referencia or today
        if reference > today or reference.year < 2020: raise HTTPException(422, 'Referência inválida.')
        if agrupamento not in ('mensal','anual'):raise HTTPException(422,'Agrupamento inválido.')
        years=[]
        if agrupamento=='anual':
            if meses or dia:raise HTTPException(422,'O acumulado anual utiliza os anos completos disponíveis, sem filtro de mês ou dia.')
            try:years=sorted({int(v)for v in anos.split(',')})if anos else[reference.year]
            except ValueError:raise HTTPException(422,'Anos inválidos.')
            if not years or len(years)>10 or any(y<2020 or y>today.year for y in years):raise HTTPException(422,'Selecione anos disponíveis, até o ano atual.')
            selected=[date(y,m,1)for y in years for m in range(1,(today.month if y==today.year else 12)+1)]
        else:
            if anos:raise HTTPException(422,'O filtro de anos acumulados requer agrupamento anual.')
            try:selected=sorted({date.fromisoformat(v+'-01') for v in meses.split(',')}) if meses else [reference.replace(day=1)]
            except ValueError:raise HTTPException(422,'Meses inválidos.')
            if not selected or len(selected)>24 or any(m.year<2020 or m>today for m in selected) or (dia and dia>today):raise HTTPException(422,'Selecione até 24 meses disponíveis, até a data atual.')
        mapping = mappings()['areas']
        ids = sorted({str(a) for v in mapping.values() for a in v})
        with banco() as c:
            plan=c.execute('SELECT conta,descricao,sequencia,total,superior,grau FROM orcamento_html.plano_auxiliar').fetchall()
            if dia:
                rows=c.execute("""WITH escolhidas AS (SELECT DISTINCT ON (mes) id,mes,referencia,carregado_em
                  FROM orcamento_html.cargas WHERE mes=ANY(%s) AND referencia=%s ORDER BY mes,carregado_em DESC,id DESC)
                  SELECT r.mes,r.area,r.conta,r.descricao,r.ordem,r.realizado,c.referencia,c.carregado_em
                  FROM orcamento_html.registros r JOIN escolhidas c ON c.id=r.carga_id
                  WHERE r.area=ANY(%s) AND r.conta<>'AREA' ORDER BY r.mes,r.ordem,r.area""",[selected,dia,ids]).fetchall()
            else:
                rows = c.execute("SELECT mes,area,conta,descricao,ordem,realizado,referencia,carregado_em FROM orcamento_html.acompanhamento_atual WHERE mes=ANY(%s) AND area=ANY(%s) AND conta<>'AREA' ORDER BY mes,ordem,area", [selected, ids]).fetchall()
        periods=build_rendimento_anual(rows,mapping,plan,years,today)if agrupamento=='anual'else[]
        if agrupamento=='mensal':
            for m in selected:
                current=[r for r in rows if r['mes']==m]
                periods.append({'referencia':m.isoformat(),'dados_ate':serial(max((r['referencia'] for r in current),default=None)),
                                'contas':build_rendimento(current,mapping,plan),'quantidade_areas':len({r['area'] for r in current})})
        first=periods[0]
        return {'ok':True,'agrupamento':agrupamento,'referencia':first['referencia'],'empresas':COMPANIES,
                'atualizado_em':serial(max((r['carregado_em'] for r in rows),default=None)),
                'dados_ate':first['dados_ate'],'contas':first['contas'],'quantidade_areas':len({r['area'] for r in rows}),
                'periodos':periods,'ordem_contas':[r['conta'] for r in dre_plan_order(plan)],'dia_consulta':serial(dia)}
    from projetos_financeiro import criar_router_projetos
    router.include_router(criar_router_projetos(banco))
    from ncg_financeiro import registrar_ncg
    registrar_ncg(router,banco)
    return router
