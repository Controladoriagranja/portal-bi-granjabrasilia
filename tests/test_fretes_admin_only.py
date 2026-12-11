import sys,unittest,ast,asyncio
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'api'))
import user_management as m
from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool
class Tests(unittest.TestCase):
 def test_catalog_only_admin(self):
  report={'id':91,'title':'Conferência de Fretes','url':'https://controladoriagranja.github.io/portal-bi-granjabrasilia/controladoria/'};other={'id':2,'title':'Logística','url':'https://example.invalid/logistica/'}
  for role in ['sector','director','seller','supervisor']:
   user={'role':role,'ativo':True};self.assertEqual(m.portal_data({'reports':[report,other]},user)['reports'],[other])
  self.assertEqual(len(m.portal_data({'reports':[report,other]},{'role':'admin'})['reports']),2)
 def test_executive_directors_only(self):
  report={'id':92,'title':'Econômico Financeiro','url':'https://controladoriagranja.github.io/portal-bi-granjabrasilia/controladoria/orcamento/'}
  for role,allowed in [('admin',True),('director',True),('sector',False),('seller',False),('supervisor',False)]:
   user={'role':role,'reportIds':[92]}
   self.assertEqual(m.report_role_allowed(report,user),allowed)
   self.assertEqual(bool(m.portal_data({'reports':[report]},user)['reports']),allowed)
 def test_executive_api_roles(self):
  p=ROOT/'integrations/orcamento-executivo/orcamento_executivo.py'
  tree=ast.parse(p.read_text(encoding='utf-8'))
  nodes=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name in ('admin','authorize')]
  for user,allowed in [({'role':'admin'},True),({'role':'director'},True),({'perfil':'diretor'},True),({'role':'sector'},False),({'role':'supervisor'},False)]:
   scope={'Request':object,'identity':lambda request:user,'run_in_threadpool':run_in_threadpool,'HTTPException':HTTPException}
   exec(compile(ast.Module(body=nodes,type_ignores=[]),str(p),'exec'),scope)
   if allowed:asyncio.run(scope['authorize'](object()))
   else:
    with self.assertRaises(HTTPException) as error:asyncio.run(scope['authorize'](object()))
    self.assertEqual(error.exception.status_code,403)
 def test_url_fallback(self):
  self.assertTrue(m.admin_only_report({'url':'https://controladoriagranja.github.io/portal-bi-granjabrasilia/controladoria/index.html?v=1','title':'Novo nome'}));self.assertFalse(m.admin_only_report({'title':'Frete / CTe','url':'https://example.invalid/suprimentos/'}))
 def test_data_api_admin_only(self):
  p=Path(r'C:\BI_Granja\API\api_zootecnico\controladoria_fretes.py')
  if not p.exists():self.skipTest('Teste do serviço executado no servidor da API')
  tree=ast.parse(p.read_text(encoding='utf-8'));f=next(n for n in tree.body if isinstance(n,ast.AsyncFunctionDef) and n.name=='authorize');f.returns=None
  for user,allowed in [({'role':'admin'},True),({'isAdmin':True},True),({'role':'director'},False),({'role':'sector'},False),({'role':'sector','reportIds':[91]},False)]:
   scope={'Request':object,'identity':lambda request:user,'run_in_threadpool':run_in_threadpool,'HTTPException':HTTPException};exec(compile(ast.Module(body=[f],type_ignores=[]),str(p),'exec'),scope)
   if allowed:asyncio.run(scope['authorize'](object()))
   else:
    with self.assertRaises(HTTPException) as error:asyncio.run(scope['authorize'](object()))
    self.assertEqual(error.exception.status_code,403)
 def test_frontend(self):
  from playwright.sync_api import sync_playwright
  html=(ROOT/'index.html').read_text(encoding='utf-8');script=html[html.index('function isAdminOnlyReport('):html.index('// DASHBOARD',html.index('function isAdminOnlyReport('))];script=script.rsplit('// ═',1)[0]
  with sync_playwright() as p:
   browser=p.chromium.launch(channel='msedge',headless=True);page=browser.new_page();page.goto('about:blank')
   for role,expected in [('admin',True),('director',False),('sector',False)]:
    result=page.evaluate('''role=>{const currentUser={role,sectors:['controladoria'],reportAccessMode:'specific',reportIds:[91,2]},db={reports:[{id:91,title:'Conferência de Fretes',url:'https://controladoriagranja.github.io/portal-bi-granjabrasilia/controladoria/',sector:'controladoria'},{id:92,title:'Econômico Financeiro',url:'https://controladoriagranja.github.io/portal-bi-granjabrasilia/controladoria/orcamento/',sector:'controladoria'},{id:2,title:'Outro',url:'https://example.invalid/',sector:'controladoria'}]};const GENERAL_ADMIN_REPORT={id:-1};function isUserManagementOnly(){return false}function canAccessGeneralView(u){return ['admin','director'].includes(u.role)}\n'''+script+'''return {visible:getUserReports().some(r=>r.id===91),open:canOpenReportPage(91),other:canOpenReportPage(2),executive:canOpenReportPage(92)};}''',role)
    self.assertEqual(result,{'visible':expected,'open':expected,'other':True,'executive':role in ('admin','director')})
   browser.close()
if __name__=='__main__':unittest.main()
