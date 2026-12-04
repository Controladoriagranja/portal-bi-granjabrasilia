import sys,unittest
sys.path.insert(0,r'C:/BI_Granja/API/api_zootecnico')
from controladoria_fretes import prepare

def row(**kw):
 r=dict(source='Logistica/Frete/frete_Avenova_04-12-2026_ate_04-12-2026.xlsx',updated='2026-12-04T09:00:00',source_current=True,data='2026-12-04',oc='10',resumo='20',cte='30',titulo='40',nota='50',status='PL ',romaneio='60',transportador='70 - Transportadora',vencimento=None,pagamento=None,frete_total='100.25',frete='100.25');r.update(kw);return r
class Rules(unittest.TestCase):
 def test_different_summary_is_not_duplicate(self):
  self.assertFalse(any(r['duplicidade'] for r in prepare([row(),row(resumo='21',cte='31')])))
 def test_different_ctes_same_key(self):
  r=prepare([row(),row(cte='31')]);self.assertTrue(all(x['duplicidade'] for x in r))
 def test_repeated_cte_and_distinct_invoices(self):
  self.assertFalse(any(r['duplicidade'] for r in prepare([row(),row(),row(nota='51')])))
 def test_numeric_identifiers_and_zero_value(self):
  r=prepare([row(),row(cte='0030.0',frete_total='0',updated='2026-12-04T10:00:00')]);self.assertEqual(len(r),1);self.assertFalse(r[0]['duplicidade']);self.assertEqual(r[0]['frete_total'],0)
 def test_statuses(self):
  for data,expected in [(row(cte='-',titulo='-'),'Pendente de lançamento'),(row(),'Pendente de pagamento'),(row(titulo='-'),'Cadastro incompleto')]:
   self.assertEqual(prepare([data])[0]['situacao'],expected)
 def test_history_keeps_removed_cte_and_alert(self):
  r=prepare([row(updated='2026-12-03',source_current=False),row(cte='31')]);self.assertEqual(len(r),2);self.assertTrue(all(x['duplicidade'] for x in r));self.assertEqual(next(x for x in r if x['cte']=='30')['situacao'],'Ausente na última consulta')
 def test_updated_title_and_payment(self):
  r=prepare([row(updated='2026-12-03',source_current=False),row(titulo='41',status='PG',pagamento='2026-12-04')]);self.assertEqual(len(r),1);self.assertEqual(r[0]['titulo'],'41');self.assertEqual(r[0]['status'],'PG')
 def test_empty_cte_superseded_but_history_retained_in_archive(self):
  r=prepare([row(cte='-',titulo='-',updated='2026-12-03',source_current=False),row()]);self.assertEqual(len(r),1);self.assertEqual(r[0]['cte'],'30')
 def test_units_do_not_mix(self):
  r=prepare([row(),row(source='Logistica/Frete/frete_Real_04-12-2026_ate_04-12-2026.xlsx',cte='31')]);self.assertFalse(any(x['duplicidade'] for x in r))
 def test_disappeared_group_never_marked_paid(self):
  r=prepare([row(source_current=False)]);self.assertEqual(r[0]['situacao'],'Ausente na última consulta');self.assertEqual(r[0]['pagamento'],None)
if __name__=='__main__':unittest.main()
