"""Relatório Gerencial NCG: preservar linhas e totais originais, sem recalcular subtotais."""
import json,re,sys
from datetime import datetime
from fastapi import HTTPException

def importar(path,empresa,nome):
 from html.parser import HTMLParser
 sys.path.insert(0,str(__import__('pathlib').Path(r'\\192.168.1.139\Controladoria\BI_Granja')/'PortalBI/BI_Suprimentos_novo/etl'))
 from suprimentos_store import connection
 class Rows(HTMLParser):
  def __init__(self):super().__init__();self.rows=[];self.row=None;self.cell=None
  def handle_starttag(self,t,attrs):
   if t=='tr':self.row=[]
   if t in ('td','th') and self.row is not None:self.cell=[]
  def handle_data(self,d):
   if self.cell is not None:self.cell.append(d)
  def handle_endtag(self,t):
   if t in ('td','th') and self.cell is not None:
    if self.row is not None:self.row.append(' '.join(' '.join(self.cell).split()))
    self.cell=None
   if t=='tr' and self.row is not None:self.rows.append(self.row);self.row=None
 parser=Rows();parser.feed(open(path,encoding='utf-8').read());rows=parser.rows;tables=[]
 for i,row in enumerate(rows):
  if any(re.fullmatch(r'\d{2}/\d{4}',v) for v in row) and any('conta' in v.lower() for v in row):
   selected=[r for r in rows[i+1:] if len(r)==len(row) and re.fullmatch(r'\d+',r[0] or '')]
   if selected:tables.append(dict(colunas=row,linhas=selected))
 identity=next((r[0] for r in rows if r and re.match(r'^0*'+re.escape(str(int(empresa)))+r'\s*-\s*',r[0])),None)
 if not identity:raise ValueError('Empresa esperada não confirmada no cabeçalho do relatório')
 nome=re.sub(r'^\d+\s*-\s*','',identity)
 if not tables:
  period=next((r[4] for r in rows if r and r[0]==identity and len(r)>5 and r[5].startswith('152 -')),None)
  match=re.fullmatch(r'Jan/(\d{2}) at[eé] Dez/\1',period or '')
  if not match:raise ValueError('Fonte sem tabela nem período anual confirmado: carga preservada')
  year='20'+match[1];table={'colunas':['Conta','Conta Nome',*[f'{m:02}/'+year for m in range(1,13)]],'linhas':[]}
 else:table=max(tables,key=lambda t:len(t['linhas']))
 with connection() as conn,conn.cursor() as c:
  c.execute('CREATE TABLE IF NOT EXISTS orcamento_html.ncg_gerencial(empresa text PRIMARY KEY,nome text NOT NULL,carregado_em timestamptz NOT NULL DEFAULT now(),dados jsonb NOT NULL)')
  c.execute('SELECT dados FROM orcamento_html.ncg_gerencial WHERE empresa=%s FOR UPDATE',[empresa])
  previous=c.fetchone()
  if previous:
   old=previous[0];incoming=table
   months=lambda t:[v for v in t['colunas'][2:] if re.fullmatch(r'\d{2}/\d{4}',v)]
   oldmonths,newmonths=months(old),months(incoming)
   allmonths=sorted(set(oldmonths+newmonths),key=lambda v:(v[3:],v[:2]))
   latestnew=max(newmonths,key=lambda v:(v[3:],v[:2]))>=max(oldmonths,key=lambda v:(v[3:],v[:2]))
   merged={}
   for t,new in [(old,False),(incoming,True)]:
    for row in t['linhas']:
     item=merged.setdefault(row[0],[row[1],{}])
     for col,v in zip(t['colunas'][2:],row[2:]):
      if (re.fullmatch(r'\d{2}/\d{4}',col) and (new or col not in newmonths)) or (not re.fullmatch(r'\d{2}/\d{4}',col) and new==latestnew):item[1][col]=v
   totals=[v for v in (incoming if latestnew else old)['colunas'][2:] if v not in allmonths]
   table={'colunas':incoming['colunas'][:2]+allmonths+totals,'linhas':[[code,item[0],*[item[1].get(col,'') for col in allmonths+totals]] for code,item in sorted(merged.items(),key=lambda kv:int(kv[0]))]}
  c.execute('INSERT INTO orcamento_html.ncg_gerencial(empresa,nome,dados) VALUES(%s,%s,%s::jsonb) ON CONFLICT(empresa) DO UPDATE SET nome=excluded.nome,dados=excluded.dados,carregado_em=now()',[empresa,nome,json.dumps(table,ensure_ascii=False)])
  from psycopg2 import sql
  c.execute("SELECT DISTINCT grantee FROM information_schema.role_table_grants WHERE table_schema='orcamento_html' AND table_name='acompanhamento_atual' AND privilege_type='SELECT' AND grantee<>'PUBLIC'")
  for (role,) in c.fetchall():c.execute(sql.SQL('GRANT SELECT ON orcamento_html.ncg_gerencial TO {}').format(sql.Identifier(role)))
 print(json.dumps({'empresa':empresa,'linhas':len(table['linhas'])}))

def _valor_ncg(value):
 from decimal import Decimal
 value=str(value or '').strip()
 if value in ('','-','\u2014','\u2013'):return None
 negative=value.startswith('(') and value.endswith(')')
 number=Decimal(value.strip('()').replace('.','').replace(',','.'))
 return -number if negative else number

def _formatar_ncg(value):
 if value is None:return ''
 formatted=f'{abs(value):,.2f}'.replace(',','_').replace('.',',').replace('_','.')
 return f'({formatted})' if value<0 else formatted

def consolidar_ncg(tabelas):
 if not tabelas:return None
 if len(tabelas)==1:return tabelas[0]
 from decimal import Decimal
 meses=sorted({v for t in tabelas for v in t['colunas'][2:] if re.fullmatch(r'\d{2}/\d{4}',v)},key=lambda v:(v[3:],v[:2]))
 extras=list(dict.fromkeys(v for t in tabelas for v in t['colunas'][2:] if v not in meses))
 colunas=tabelas[0]['colunas'][:2]+meses+extras
 contas={}
 for t in tabelas:
  for linha in t['linhas']:
   codigo=str(linha[0]).strip()
   conta=contas.setdefault(codigo,[linha[1],{}])
   for col,value in zip(t['colunas'][2:],linha[2:]):
    n=_valor_ncg(value)
    if n is not None:conta[1][col]=conta[1].get(col,Decimal(0))+n
 linhas=[[codigo,nome,*[_formatar_ncg(valores.get(col)) for col in colunas[2:]]] for codigo,(nome,valores) in sorted(contas.items(),key=lambda item:int(item[0]))]
 return {'colunas':colunas,'linhas':linhas}

def registrar_ncg(router,banco):
 @router.get('/roce')
 def roce(empresa:str|None=None):
  from orcamento_executivo import mappings
  ids=sorted({str(v)for a in mappings().get('areas',{}).values()for v in a})
  with banco()as c:
   rows=c.execute("SELECT r.mes,r.valor_origem,r.ativo_origem,r.passivo_origem,-r.valor_origem capital,r.carregado_em,(SELECT sum(d.realizado) FROM orcamento_html.acompanhamento_atual d WHERE d.conta='750' AND d.mes=r.mes AND d.area=ANY(%s)) ebit FROM orcamento_html.roce_capital r ORDER BY r.mes",[ids]).fetchall()
  months=[r['mes'].strftime('%m/%Y')for r in rows]
  fmt=lambda v:_formatar_ncg(v)if v is not None else '—'
  values=[['1','CAPITAL EMPREGADO',*[fmt(r['valor_origem'])for r in rows]],['2','...Ativo Total',*[fmt(r['ativo_origem'])for r in rows]],['3','...Passivo Circulante',*[fmt(r['passivo_origem'])for r in rows]],['750','EBIT/LAJIR/LUCRO OPERACIONAL (REAL)',*[fmt(r['ebit'])for r in rows]],['—','Capital Empregado',*[fmt(r['capital'])for r in rows]],['—','ROCE (REAL)',*[fmt(r['ebit']/r['capital']*100)+'%'if r['ebit']is not None and r['capital']else '—'for r in rows]]]
  return {'ok':True,'empresas':[{'empresa':'grupo','nome':'Grupo Brasília · Empresas 1 a 18'}],'dados':{'colunas':['Conta','Descrição',*months],'linhas':values}if empresa!='-'else None,'carregado_em':max((r['carregado_em']for r in rows),default=None)}

 @router.get('/ncg')
 def ncg(empresa:str|None=None):
  with banco() as c:
   if not c.execute("SELECT to_regclass('orcamento_html.ncg_gerencial') t").fetchone()['t']:return {'ok':True,'empresas':[],'dados':None}
   empresas=c.execute('SELECT empresa,nome,carregado_em FROM orcamento_html.ncg_gerencial WHERE validada ORDER BY empresa::integer').fetchall()
   # Reutilizar a identificacao oficial do Agrosys da ultima carga de Projetos.
   nomes={'1':'Granja Brasilia Agroindustrial Avicola Ltda','2':'Granja Salome Ltda.'}
   if c.execute("SELECT to_regclass('orcamento_html.projetos') IS NOT NULL AND to_regclass('orcamento_html.projetos_cargas') IS NOT NULL t").fetchone()['t']:
    for r in c.execute("""SELECT empresa,max(nullif(trim(secoes#>>'{0,linhas,4,2}'),'')) nome FROM orcamento_html.projetos WHERE carga_id=(SELECT max(id) FROM orcamento_html.projetos_cargas WHERE status='OK') GROUP BY empresa""").fetchall():
     if r['nome']:nomes[str(r['empresa'])]=r['nome']
   empresas=[{**r,'nome':nomes.get(str(r['empresa']),r['nome'])} for r in empresas]
   selecionadas=set(empresa.split(',')) if empresa else {empresas[0]['empresa']} if empresas else set()
   ids=[r['empresa'] for r in empresas if r['empresa'] in selecionadas]
   rows=c.execute('SELECT dados,carregado_em FROM orcamento_html.ncg_gerencial WHERE validada AND empresa=ANY(%s) ORDER BY empresa::integer',[ids]).fetchall() if ids else []
  return {'ok':True,'empresas':empresas,'dados':consolidar_ncg([r['dados'] for r in rows]),'carregado_em':min((r['carregado_em'] for r in rows),default=None)}
 @router.get('/endividamento')
 def endividamento(empresa:str|None=None):
  from decimal import Decimal
  from datetime import date
  from orcamento_executivo import mappings,month_shift
  empresa=','.join(v.strip() for v in empresa.split(',') if v.strip()!='19') or '-' if empresa is not None else None
  report=ncg(empresa)
  report['empresas']=[r for r in report['empresas'] if r['empresa']!='19']
  if not report['dados']:return report
  table=report['dados'];months=[v for v in table['colunas'] if re.fullmatch(r'\d{2}/\d{4}',v)]
  source={r[0]:dict(zip(table['colunas'][2:],r[2:])) for r in table['linhas']}
  selected=set(empresa.split(',')) if empresa else {report['empresas'][0]['empresa']}
  names={'1':'brasilia','2':'salome'};areas=mappings().get('areas',{})
  if len(report['empresas'])==18 and selected=={r['empresa'] for r in report['empresas']}:ids=sorted({str(v) for a in areas.values() for v in a})
  elif selected and all(v in names for v in selected):ids=sorted({str(a) for v in selected for a in areas.get(names[v],[])})
  else:ids=[]
  dre={}
  if ids:
   with banco() as c:
    rows=c.execute("SELECT mes,conta,sum(realizado) valor FROM orcamento_html.acompanhamento_atual WHERE conta IN ('700','7503') AND area=ANY(%s) GROUP BY mes,conta",[ids]).fetchall()
   dre={(r['mes'].strftime('%m/%Y'),r['conta']):r['valor'] for r in rows}
  def val(code,m):return _valor_ncg(source.get(code,{}).get(m))
  def minus(a,b):return None if a is None or b is None else a-b
  def ratio(a,b):return None if a is None or not b else a/b
  def sum_all(v):return None if any(x is None for x in v) else sum(v)
  values={}
  for m in months:
   dt=date(int(m[3:]),int(m[:2]),1);prev=month_shift(dt,-1).strftime('%m/%Y')
   ebitda=dre.get((m,'700'));financial=dre.get((m,'7503'));financial=abs(financial) if financial is not None else None
   delta=minus(val('100',m),val('100',prev))
   short,long=val('5100',m),val('5105',m)
   duplicates=val('5101',m)
   if duplicates is None:duplicates=Decimal(0)
   # Plano 152 apresenta disponibilidades com sinal credor/negativo.
   cash=[-v if v is not None else None for v in [val('1250',m),val('1200',m),val('1100',m)]]
   loan=sum_all([short,long,duplicates]);debt=minus(loan,sum_all(cash))
   rolling=sum_all([dre.get((month_shift(dt,-n).strftime('%m/%Y'),'700')) for n in range(12)])
   adjusted=minus(ebitda,delta)
   values[m]=[financial,ebitda,ratio(financial,ebitda),financial,adjusted,ebitda,delta,ratio(financial,adjusted),debt,loan,short,long,*cash,rolling,ratio(debt,rolling)]
  historical_years=sorted({m[3:] for m in months if m[3:]<max(x[3:] for x in months)})
  for year in historical_years:
   end='12/'+year;prior='12/'+str(int(year)-1)
   if end not in values:continue
   v=list(values[end]);annual_ebitda=sum_all([dre.get((f'{m:02}/'+year,'700')) for m in range(1,13)])
   annual_fin=sum_all([abs(dre[(f'{m:02}/'+year,'7503')]) if (f'{m:02}/'+year,'7503') in dre else None for m in range(1,13)])
   delta=minus(val('100',end),val('100',prior));adjusted=minus(annual_ebitda,delta)
   v[:8]=[annual_fin,annual_ebitda,ratio(annual_fin,annual_ebitda),annual_fin,adjusted,annual_ebitda,delta,ratio(annual_fin,adjusted)]
   v[15]=annual_ebitda;v[16]=ratio(v[8],annual_ebitda);values[year]=v
  months=[m for m in months if m.endswith('/2026')]
  labels=['PMT (Despesas financeiras) · Conta 7503','EBITDA mensal · Conta 700','Cobertura de juros % (1)','PMT (Despesas financeiras) · Conta 7503','EBITDA − Δ NCG','EBITDA · Conta 700','Δ NCG','Cobertura de juros % (2)','Dívida onerosa','Saldo devedor de empréstimos e financiamentos','Endividamento bancário curto prazo · Conta 5100','Endividamento bancário longo prazo · Conta 5105','Aplicações bancárias · Conta 1250','Contas bancárias · Conta 1200','Caixa · Conta 1100','EBITDA · Últimos 12 meses','Dívida em múltiplo de EBITDA']
  output=[]
  for i,label in enumerate(labels):
   if i in (0,3,8):output.append(['', {0:'Cobertura de juros · 1',3:'Cobertura de juros · 2',8:'Dívida em múltiplo de EBITDA'}[i],*['' for m in months]])
   cells=[]
   for m in months:
    v=values[m][i]
    cells.append('—' if v is None else (_formatar_ncg(v*100)+'%' if i in (2,7) else _formatar_ncg(v)))
   output.append([str(i+1),label,*cells])
   if i==11:output.append(['5101','Endividamento Duplicatas · Conta 5101',*[_formatar_ncg(val('5101',m) or Decimal(0)) for m in months]])
  report['dados']={'colunas':['','Indicador',*months],'linhas':output}
  report['aviso']='Base: NCG plano 152 e contas 700/7503 da DRE. Indicadores sem base completa são apresentados com travessão.'
  return report
if __name__=='__main__':importar(*sys.argv[1:])
