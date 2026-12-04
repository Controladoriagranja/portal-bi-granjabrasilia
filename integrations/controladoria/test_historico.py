exec(open(r'C:/BI_Granja/Temp/conferencia-diagnostico.py',encoding='utf-8-sig').read().split('with connection')[0])
import json,hashlib
with connection(root) as c,c.cursor() as q:
 p='Logistica/Frete/frete_Avenova_auditoria_teste.xlsx'
 for n,cte in [(1,'100'),(2,'101'),(3,None)]:
  q.execute('DELETE FROM ingestao.registros WHERE arquivo=%s',(p,))
  if cte:q.execute('INSERT INTO ingestao.registros(arquivo,conjunto,linha,valores) VALUES (%s,%s,1,%s::jsonb)',(p,'frete_f46f22c02237',json.dumps({'ordem_x000d_de_carga':'99999999','resumo_x000d_de_frete':'99999999','conhecimento':cte})))
  q.execute('INSERT INTO ingestao.arquivos(caminho,sha256,linhas,versao_importador) VALUES(%s,%s,%s,2) ON CONFLICT(caminho) DO UPDATE SET sha256=EXCLUDED.sha256,linhas=EXCLUDED.linhas,atualizado_em=now()',(p,hashlib.sha256(str(n).encode()).hexdigest(),int(cte is not None)))
 q.execute('SELECT count(*) FROM controladoria.fretes_coletas WHERE caminho=%s',(p,)); assert q.fetchone()[0]==3
 q.execute('SELECT array_agg(valores->>\'conhecimento\' ORDER BY versao_id) FROM controladoria.fretes_historico WHERE arquivo=%s',(p,));assert q.fetchone()[0]==['100','101']
 c.rollback()
 print('PASS: arquivo substituído duas vezes e esvaziado; versões anteriores preservadas. Teste revertido.')
