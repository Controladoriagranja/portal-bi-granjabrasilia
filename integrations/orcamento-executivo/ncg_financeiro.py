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
 if not tables:raise ValueError('Tabela gerencial com contas e meses não encontrada; carga anterior preservada')
 table=max(tables,key=lambda t:len(t['linhas']))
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
      if re.fullmatch(r'\d{2}/\d{4}',col) or (new==latestnew):item[1][col]=v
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
 @router.get('/ncg')
 def ncg(empresa:str|None=None):
  with banco() as c:
   if not c.execute("SELECT to_regclass('orcamento_html.ncg_gerencial') t").fetchone()['t']:return {'ok':True,'empresas':[],'dados':None}
   empresas=c.execute('SELECT empresa,nome,carregado_em FROM orcamento_html.ncg_gerencial ORDER BY empresa::integer').fetchall()
   # Reutilizar a identificacao oficial do Agrosys da ultima carga de Projetos.
   nomes={'1':'Granja Brasilia Agroindustrial Avicola Ltda','2':'Granja Salome Ltda.'}
   if c.execute("SELECT to_regclass('orcamento_html.projetos') IS NOT NULL AND to_regclass('orcamento_html.projetos_cargas') IS NOT NULL t").fetchone()['t']:
    for r in c.execute("""SELECT empresa,max(nullif(trim(secoes#>>'{0,linhas,4,2}'),'')) nome FROM orcamento_html.projetos WHERE carga_id=(SELECT max(id) FROM orcamento_html.projetos_cargas WHERE status='OK') GROUP BY empresa""").fetchall():
     if r['nome']:nomes[str(r['empresa'])]=r['nome']
   empresas=[{**r,'nome':nomes.get(str(r['empresa']),r['nome'])} for r in empresas]
   selecionadas=set(empresa.split(',')) if empresa else {empresas[0]['empresa']} if empresas else set()
   ids=[r['empresa'] for r in empresas if r['empresa'] in selecionadas]
   rows=c.execute('SELECT dados,carregado_em FROM orcamento_html.ncg_gerencial WHERE empresa=ANY(%s) ORDER BY empresa::integer',[ids]).fetchall() if ids else []
  return {'ok':True,'empresas':empresas,'dados':consolidar_ncg([r['dados'] for r in rows]),'carregado_em':min((r['carregado_em'] for r in rows),default=None)}
if __name__=='__main__':importar(*sys.argv[1:])
