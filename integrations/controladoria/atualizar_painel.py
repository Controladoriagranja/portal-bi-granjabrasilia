"""Consolida a auditoria em tabela de consulta rápida, sem acessar o ERP."""
from pathlib import Path
import sys,json,io,csv,time,msvcrt
ROOT=Path(r'X:/BI_Granja/Agrosys_Extractor')
sys.path.insert(0,str(ROOT/'Robo Banco/Fabrica Racao'))
sys.path.insert(0,r'C:/BI_Granja/API/api_zootecnico')
from infra.banco import connection
from psycopg2.extras import RealDictCursor
from controladoria_fretes import SQL,prepare

DDL="""CREATE TABLE IF NOT EXISTS controladoria.fretes_painel (
 grupo text NOT NULL,data date NOT NULL,unidade text NOT NULL,oc text NOT NULL,resumo text NOT NULL,
 cte text NOT NULL,titulo text NOT NULL,nota text NOT NULL,status text NOT NULL,
 transportador text NOT NULL,frete_total numeric,duplicidade boolean NOT NULL,situacao text NOT NULL,
 payload jsonb NOT NULL
);
CREATE INDEX IF NOT EXISTS fretes_painel_data ON controladoria.fretes_painel(data);
CREATE INDEX IF NOT EXISTS fretes_painel_grupo ON controladoria.fretes_painel(grupo);
CREATE TABLE IF NOT EXISTS controladoria.fretes_estado (
 chave text PRIMARY KEY,versao text NOT NULL,atualizado_em timestamptz,consolidado_em timestamptz NOT NULL DEFAULT now()
);"""

def run():
 started=time.monotonic()
 with connection(ROOT) as c,c.cursor(cursor_factory=RealDictCursor) as q:
  q.execute(DDL)
  q.execute('SELECT max(id)::text version,max(origem_atualizado_em) updated FROM controladoria.fretes_coletas');meta=q.fetchone();meta['version']+='-v2'
  q.execute("SELECT versao FROM controladoria.fretes_estado WHERE chave='fretes'");old=q.fetchone()
  if old and old['versao']==meta['version']:return
  q.execute(SQL);rows=prepare(q.fetchall())
  stream=io.StringIO();writer=csv.writer(stream,lineterminator='\n')
  for r in rows:
   writer.writerow([r[k] if r[k] is not None else r'\N' for k in ('grupo','data','unidade','oc','resumo','cte','titulo','nota','status','transportador','frete_total','duplicidade','situacao')]+[json.dumps(r,ensure_ascii=False)])
  stream.seek(0)
  q.execute('CREATE TEMP TABLE staged_fretes (LIKE controladoria.fretes_painel) ON COMMIT DROP')
  q.copy_expert("COPY staged_fretes FROM STDIN WITH(FORMAT CSV,NULL '\\N')",stream)
  # Substitui somente a projeção do painel. Histórico e versões nunca são apagados.
  q.execute('DELETE FROM controladoria.fretes_painel')
  q.execute('INSERT INTO controladoria.fretes_painel SELECT * FROM staged_fretes')
  q.execute("INSERT INTO controladoria.fretes_estado(chave,versao,atualizado_em) VALUES('fretes',%s,%s) ON CONFLICT(chave) DO UPDATE SET versao=EXCLUDED.versao,atualizado_em=EXCLUDED.atualizado_em,consolidado_em=now()",(meta['version'],meta['updated']))
  c.commit()
  print('Conferência atualizada:',len(rows),'documentos;',round(time.monotonic()-started,2),'s',flush=True)
if __name__=='__main__':
 with Path(__file__).with_suffix('.lock').open('a+b') as lock:
  lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0)
  try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
  except OSError:sys.exit(0)
  try:run()
  finally:lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
