"""Arquivo de auditoria imutável: captura atômica no fechamento de cada importação."""
from pathlib import Path
import sys
ROOT=Path(r'X:/BI_Granja/Agrosys_Extractor')
sys.path.insert(0,str(ROOT/'Robo Banco/Fabrica Racao'))
from infra.banco import connection

DDL="""
CREATE SCHEMA IF NOT EXISTS controladoria;
CREATE TABLE IF NOT EXISTS controladoria.fretes_coletas (
 id bigserial PRIMARY KEY,caminho text NOT NULL,sha256 text NOT NULL,
 origem_atualizado_em timestamptz NOT NULL,registrado_em timestamptz NOT NULL DEFAULT now(),
 UNIQUE(caminho,sha256,origem_atualizado_em)
);
ALTER TABLE controladoria.fretes_coletas DROP CONSTRAINT IF EXISTS fretes_coletas_caminho_sha256_key;
CREATE UNIQUE INDEX IF NOT EXISTS fretes_coletas_evento ON controladoria.fretes_coletas(caminho,sha256,origem_atualizado_em);
CREATE TABLE IF NOT EXISTS controladoria.fretes_historico (
 versao_id bigint NOT NULL REFERENCES controladoria.fretes_coletas(id),
 arquivo text NOT NULL,conjunto text NOT NULL,linha integer NOT NULL,valores jsonb NOT NULL,
 PRIMARY KEY(versao_id,conjunto,linha)
);
CREATE OR REPLACE FUNCTION controladoria.capturar_frete(p_caminho text,p_sha text,p_at timestamptz)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE v_id bigint;
BEGIN
 IF p_caminho NOT LIKE 'Logistica/Frete/%%' THEN RETURN; END IF;
 INSERT INTO controladoria.fretes_coletas(caminho,sha256,origem_atualizado_em)
 VALUES(p_caminho,p_sha,p_at) ON CONFLICT(caminho,sha256,origem_atualizado_em) DO NOTHING RETURNING id INTO v_id;
 IF v_id IS NULL THEN RETURN; END IF;
 INSERT INTO controladoria.fretes_historico(versao_id,arquivo,conjunto,linha,valores)
 SELECT v_id,arquivo,conjunto,linha,valores FROM ingestao.registros WHERE arquivo=p_caminho;
END; $$;
CREATE OR REPLACE FUNCTION controladoria.capturar_frete_importado()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 PERFORM controladoria.capturar_frete(NEW.caminho,NEW.sha256,NEW.atualizado_em);
 RETURN NEW;
END; $$;
DROP TRIGGER IF EXISTS controladoria_frete_importado ON ingestao.arquivos;
CREATE TRIGGER controladoria_frete_importado AFTER INSERT OR UPDATE OF sha256 ON ingestao.arquivos
FOR EACH ROW WHEN (NEW.caminho LIKE 'Logistica/Frete/%%')
EXECUTE FUNCTION controladoria.capturar_frete_importado();
"""

def install():
 with connection(ROOT) as c,c.cursor() as q:
  q.execute(DDL)
  q.execute("SELECT controladoria.capturar_frete(caminho,sha256,atualizado_em) FROM ingestao.arquivos WHERE caminho LIKE 'Logistica/Frete/%'")
  q.fetchall()
  q.execute("SELECT pg_get_viewdef('dados.frete_f46f22c02237'::regclass,true)")
  view=q.fetchone()[0].rstrip(';\n ')
  view=view.replace('SELECT arquivo AS', 'SELECT h.versao_id AS _versao_id,c.origem_atualizado_em AS _capturado_em,c.sha256 AS _sha256, arquivo AS',1)
  view=view.replace('FROM ingestao.registros','FROM controladoria.fretes_historico h JOIN controladoria.fretes_coletas c ON c.id=h.versao_id')
  q.execute('CREATE OR REPLACE VIEW controladoria.fretes_auditoria AS '+view)
  q.execute('SELECT count(*) FROM controladoria.fretes_historico');print('Linhas preservadas:',q.fetchone()[0])
  q.execute('SELECT count(*) FROM controladoria.fretes_coletas');print('Versões preservadas:',q.fetchone()[0])
  c.commit()
if __name__=='__main__':install()
