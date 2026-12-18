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
 if not tables:raise ValueError('Tabela gerencial com contas e meses não encontrada; carga anterior preservada')
 table=max(tables,key=lambda t:len(t['linhas']))
 with connection() as conn,conn.cursor() as c:
  c.execute('CREATE TABLE IF NOT EXISTS orcamento_html.ncg_gerencial(empresa text PRIMARY KEY,nome text NOT NULL,carregado_em timestamptz NOT NULL DEFAULT now(),dados jsonb NOT NULL)')
  c.execute('INSERT INTO orcamento_html.ncg_gerencial(empresa,nome,dados) VALUES(%s,%s,%s::jsonb) ON CONFLICT(empresa) DO UPDATE SET nome=excluded.nome,dados=excluded.dados,carregado_em=now()',[empresa,nome,json.dumps(table,ensure_ascii=False)])
  from psycopg2 import sql
  c.execute("SELECT DISTINCT grantee FROM information_schema.role_table_grants WHERE table_schema='orcamento_html' AND table_name='acompanhamento_atual' AND privilege_type='SELECT' AND grantee<>'PUBLIC'")
  for (role,) in c.fetchall():c.execute(sql.SQL('GRANT SELECT ON orcamento_html.ncg_gerencial TO {}').format(sql.Identifier(role)))
 print(json.dumps({'empresa':empresa,'linhas':len(table['linhas'])}))

def registrar_ncg(router,banco):
 @router.get('/ncg')
 def ncg(empresa:str|None=None):
  with banco() as c:
   if not c.execute("SELECT to_regclass('orcamento_html.ncg_gerencial') t").fetchone()['t']:return {'ok':True,'empresas':[],'dados':None}
   empresas=c.execute('SELECT empresa,nome,carregado_em FROM orcamento_html.ncg_gerencial ORDER BY empresa::integer').fetchall()
   row=c.execute('SELECT dados,carregado_em FROM orcamento_html.ncg_gerencial WHERE empresa=%s',[empresa or (empresas[0]['empresa'] if empresas else '')]).fetchone()
  return {'ok':True,'empresas':empresas,'dados':row['dados'] if row else None,'carregado_em':row['carregado_em'] if row else None}
if __name__=='__main__':importar(*sys.argv[1:])
