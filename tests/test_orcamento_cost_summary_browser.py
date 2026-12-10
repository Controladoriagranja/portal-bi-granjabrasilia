"""Validate summary values/filters with intercepted API responses, no live writes."""
import json,mimetypes,os,unittest
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
ART=Path(os.environ.get('ORCAMENTO_COST_ARTIFACTS',r'C:\BI_Granja\Automacao\Orcamento_Custo_Resumo_20261210'))
class CostSummaryTest(unittest.TestCase):
 def test_periods_companies_missing_zero_and_layout(self):
  payloads=json.loads((ART/'payloads.json').read_text(encoding='utf-8-sig'))
  with sync_playwright()as p:
   browser=p.chromium.launch(channel='msedge',headless=True)
   page=browser.new_page(viewport={'width':1440,'height':900})
   inject_empty=[False]
   errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.add_init_script("sessionStorage.setItem('granjabi_auth_token','intercepted-test-only')")
   def route(r):
    u=urlsplit(r.request.url)
    if u.hostname=='localhost':
     file=ROOT/u.path.lstrip('/')
     if file.is_dir():file=file/'index.html'
     if not file.is_file():r.fulfill(status=404,body='');return
     r.fulfill(status=200,body=file.read_bytes(),content_type=mimetypes.guess_type(str(file))[0]or'application/octet-stream');return
    if u.path.endswith('/filtros-dre'):
     r.fulfill(status=200,json=json.loads((ART/'dre-filtros.json').read_text(encoding='utf-8-sig')));return
    if u.path.endswith('/rendimento'):
     name='dre-multiple' if ',' in parse_qs(u.query).get('meses',[''])[0] else 'dre-day' if 'dia' in parse_qs(u.query) else 'dre'
     response=json.loads((ART/(name+'.json')).read_text(encoding='utf-8-sig'))
     if inject_empty[0]:
      from copy import deepcopy
      empty=deepcopy(response['periodos'][0]);empty['referencia']='2026-01-01'
      for account in empty['contas']:
       for cell in account['empresas'].values():cell['valor']=None;cell['percentual']=None
      response['periodos'].insert(0,empty)
     r.fulfill(status=200,json=response);return
    if u.path.endswith('/painel'):
     q=parse_qs(u.query);special=json.loads((ART/'executivo-filtros.json').read_text(encoding='utf-8-sig'))
     payload=special['day'] if 'dia' in q else special['filtered'] if q.get('meses',[''])[0]=='2026-10,2026-11,2026-12' else payloads[q['empresa'][0]]
     r.fulfill(status=200,json=payload);return
    r.fulfill(status=404,body='')
   page.route('**/*',route)
   page.goto('http://localhost/controladoria/orcamento/')
   ids={'annual':'ano','current':'mes_atual','previous':'mes_anterior','lastYear':'mes_anterior_ano_anterior'}
   for company,payload in payloads.items():
    page.locator('[data-company='+company+']').click()
    page.wait_for_function("name=>document.querySelector('#context').textContent.startsWith(name)",arg=payload['empresa_nome'])
    for ident,key in ids.items():
     for suffix,code in [('', '200'),('Cost','300')]:
      value=payload['acumulados'][key]['valores'][code]
      expected=page.evaluate("v=>v==null?'Sem dados':new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL',maximumFractionDigits:2}).format(v)",None if value is None else abs(value)if code=='300'else value)
      self.assertEqual(page.locator('#'+ident+suffix).inner_text(),expected)
   page.locator('[data-company=grupo]').click()
   page.wait_for_function("document.querySelector('#context').textContent.startsWith('Grupo Brasília')")
   for code in ['200','300','400','700','750','900']:
    page.locator('[data-account="'+code+'"]').click()
    points=page.evaluate("echarts.getInstanceByDom(document.getElementById('accountChart')).getOption().series[0].data")
    def color(value):
     if value is None:return '#64748b'
     if code=='200':return '#168cff'
     if code in ('300','400'):return '#d62839'
     return '#d62839'if value<0 else '#168cff'if value>0 else '#64748b'
    for point,month in zip(points,payloads['grupo']['mensal']):
     self.assertEqual(point['value'],month['valores'][code])
     self.assertEqual(point['itemStyle']['color'],color(point['value']))
     self.assertEqual(point['label']['backgroundColor'],color(point['value']))
    total=sum(month['valores'][code]for month in payloads['grupo']['mensal']if month['disponivel'])
    expected=page.evaluate("c=>{const e=document.createElement('span');e.style.color=c;return e.style.color}",color(total))
    self.assertEqual(page.locator('#accountTotal').evaluate('(e)=>e.style.color'),expected)
   page.locator('[data-account="200"]').click()
   self.assertEqual(page.locator('#currentTitle').inner_text(),'dezembro de 2026')
   self.assertEqual(page.locator('#previousTitle').inner_text(),'novembro de 2026')
   self.assertEqual(page.locator('#lastYearTitle').inner_text(),'dezembro de 2025')
   self.assertEqual(page.locator('.dre-filters-title').count(),0)
   for width,height in [(1920,1080),(1440,900),(1366,768),(900,950),(390,850)]:
    page.set_viewport_size({'width':width,'height':height});page.wait_for_timeout(150)
    overflow=page.evaluate("""()=>[...document.querySelectorAll('.kpi strong,.kpi small,.kpi>span')].filter(e=>{const p=e.closest('.kpi').getBoundingClientRect(),r=e.getBoundingClientRect();return r.right>p.right+1||r.bottom>p.bottom+1||r.top<p.top-1}).map(e=>e.id)""")
    self.assertEqual(overflow,[],(width,overflow))
    self.assertTrue(page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width)
    page.screenshot(path=str(ART/('summary-'+str(width)+'.png')),full_page=True)
   page.locator('#openHelp').click();self.assertIn('conta 300',page.locator('#help').inner_text())
   page.locator('[data-close=help]').click()
   page.set_viewport_size({'width':1440,'height':900})
   page.locator('[data-view=rendimento]').click()
   page.wait_for_function("document.querySelector('#context').textContent.startsWith('DRE Gerencial · ')")
   self.assertLess(page.locator('#incomeRows tr').count(),232)
   self.assertEqual(page.locator('#incomeRows tr').evaluate_all("rows=>rows.filter(r=>[...r.querySelectorAll('td')].slice(1).some(c=>c.textContent.trim()!=='—')).length"),page.locator('#incomeRows tr').count())
   self.assertIn('...CUSTO COM PESSOAL',page.locator('#incomeRows').inner_text())
   self.assertEqual(page.locator('#incomeRows tr:not([data-grau="1"]):not([data-grau="2"])').count(),0)
   page.locator('#dre-level summary').click()
   self.assertEqual(page.locator('#dre-level .dre-option input:not([data-all]):checked').count(),2)
   page.locator('#dre-level input[data-all]').check()
   page.locator('#dre-level input[data-all]').uncheck()
   page.locator('#dre-level input[value="1"]').check()
   self.assertGreater(page.locator('#incomeRows tr').count(),0)
   self.assertLessEqual(page.locator('#incomeRows tr').count(),18)
   self.assertEqual(page.locator('#incomeRows tr:not([data-grau="1"])').count(),0)
   page.locator('#dre-level input[data-all]').check()
   self.assertLess(page.locator('#incomeRows tr').count(),232)
   self.assertEqual(page.locator('#incomeRows tr').evaluate_all("rows=>rows.filter(r=>[...r.querySelectorAll('td')].slice(1).some(c=>c.textContent.trim()!=='—')).length"),page.locator('#incomeRows tr').count())
   page.locator('#dre-level summary').click()
   self.assertTrue(page.locator('#error').is_hidden())
   self.assertTrue(page.locator('#content').is_hidden())
   self.assertIn('Referência:',page.locator('.dre-reference').inner_text())
   self.assertLessEqual(page.locator('#incomeRows tr').first.bounding_box()['height'],25)
   for width,height in [(1920,1080),(1366,768)]:
    page.set_viewport_size({'width':width,'height':height})
    page.wait_for_timeout(100)
    page.screenshot(path=str(ART/('dre-compacta-'+str(width)+'.png')),full_page=True)
   page.set_viewport_size({'width':1440,'height':900})
   page.locator('#dre-company summary').click()
   page.locator('#dre-company input[value=salome]').uncheck()
   self.assertEqual(page.locator('#incomeHead tr').nth(1).locator('th').count(),4)
   page.locator('#dre-month summary').click()
   page.locator('#dre-month input[value="11"]').check()
   page.wait_for_function("document.querySelector('#incomeHead tr').children.length===3")
   self.assertEqual(page.locator('#incomeHead tr').nth(1).locator('th').count(),8)
   self.assertEqual(page.locator('#incomeRows tr').first.locator('td').count(),17)
   self.assertEqual(page.locator('#incomeRows tr').first.locator('.month-start').count(),2)
   self.assertEqual(page.locator('#incomeRows .month-start').first.evaluate("e=>getComputedStyle(e).borderLeftWidth"),'2px')
   page.locator('#dre-month summary').click()
   widths=page.locator('#incomeRows tr').first.locator('td').evaluate_all('(cells)=>cells.map(c=>c.getBoundingClientRect().width)')
   for x in [150,500,900,250,0]:
    page.locator('.income-scroll').evaluate('(e,x)=>{e.scrollLeft=x;e.scrollTop=100}',x)
    page.wait_for_timeout(50)
    self.assertEqual(page.locator('#incomeRows tr').first.locator('td').evaluate_all('(cells)=>cells.map(c=>c.getBoundingClientRect().width)'),widths)
    fixed=page.locator('#incomeRows tr .account-cell').first.bounding_box()
    container=page.locator('.income-scroll').bounding_box()
    self.assertAlmostEqual(fixed['x'],container['x'],delta=1)
   scroll=page.locator('.income-scroll').bounding_box()
   page.mouse.move(scroll['x']+scroll['width']/2,scroll['y']+scroll['height']/2)
   for dx in [280,220,-150,-350]:
    page.mouse.wheel(dx,0)
    aligned=page.evaluate('''async()=>{for(let n=0;n<8;n++){await new Promise(requestAnimationFrame);const h=document.querySelector('#incomeHead tr:nth-child(3) th'),d=document.querySelector('#incomeRows tr td:nth-child(2)');if(Math.abs(h.getBoundingClientRect().x-d.getBoundingClientRect().x)>1)return false;}return true;}''')
    self.assertTrue(aligned,'Cabeçalho e valores devem rolar juntos em cada quadro')
   page.locator('.income-scroll').evaluate('(e)=>{e.scrollTop=250}')
   page.wait_for_timeout(100)
   top=page.locator('#incomeHead').bounding_box()['y']
   self.assertAlmostEqual(top,scroll['y']-250,delta=1)
   page.locator('.income-scroll').evaluate('(e)=>{e.scrollTop=0;e.scrollLeft=500}')
   page.screenshot(path=str(ART/'dre-rolagem-horizontal.png'),full_page=True)
   page.locator('.income-scroll').evaluate('(e)=>{e.scrollTop=0;e.scrollLeft=0}')
   page.screenshot(path=str(ART/'dre-separacao-meses.png'),full_page=True)
   page.locator('#dre-day summary').click()
   page.locator('#dre-day input[value="2026-12-10"]').click()
   page.wait_for_function("!document.querySelector('#loading').hidden===false")
   page.locator('#dreClear').click()
   page.wait_for_function("document.querySelector('#incomeHead tr').children.length===2")
   page.locator('#dre-company summary').click()
   page.locator('#dre-company input[type=search]').fill('Salomé')
   self.assertEqual(page.locator('#dre-company .dre-option:not(.dre-all):visible').count(),1)
   page.screenshot(path=str(ART/'dre-filtro-pcp.png'),full_page=True)
   page.locator('#dre-company input[type=search]').fill('')
   page.locator('#dre-company summary').click()
   page.screenshot(path=str(ART/'dre-layout-pcp.png'),full_page=True)
   self.assertTrue(page.locator('#executiveReference').is_hidden())
   page.locator('[data-view=orcamento]').click()
   page.wait_for_function("!document.querySelector('#content').hidden")
   self.assertTrue(page.locator('#dreFilters').is_visible())
   self.assertTrue(page.locator('#executiveReference').is_hidden())
   self.assertTrue(page.locator('#dre-company').is_hidden())
   self.assertTrue(page.locator('#dreClear').is_visible())
   page.locator('#openMenu').click()
   self.assertNotIn('Conferência de Fretes',page.locator('#navigation').inner_text())
   page.locator('#closeMenu').click()
   page.locator('#dre-month summary').click()
   page.locator('#dre-month input[data-all]').uncheck()
   for m in ['10','11','12']:page.locator('#dre-month input[value="'+m+'"]').check()
   page.wait_for_function("echarts.getInstanceByDom(document.getElementById('revenueChart')).getOption().series[0].data.length===3")
   page.locator('#dre-day summary').click()
   page.locator('#dre-day input[value="2026-12-10"]').click()
   page.wait_for_function("echarts.getInstanceByDom(document.getElementById('revenueChart')).getOption().series[0].data.length===1")
   page.locator('#dreClear').click()
   page.wait_for_function("echarts.getInstanceByDom(document.getElementById('revenueChart')).getOption().series[0].data.length===12")
   page.screenshot(path=str(ART/'executivo-filtros-pcp.png'),full_page=True)
   page.locator('[data-view=fluxo]').click()
   self.assertTrue(page.locator('#cashFlowContent').is_visible())
   self.assertIn('Aguardando desenvolvimento',page.locator('#cashFlowContent').inner_text())
   self.assertTrue(page.locator('#incomeContent').is_hidden())
   self.assertTrue(page.locator('#content').is_hidden())
   self.assertTrue(page.locator('#loading').is_hidden())
   page.locator('[data-view=rendimento]').click()
   page.wait_for_function("!document.querySelector('#incomeContent').hidden")
   self.assertTrue(page.locator('#cashFlowContent').is_hidden())
   inject_empty[0]=True
   page.locator('#refresh').click()
   page.wait_for_function("document.querySelector('#loading').hidden")
   self.assertNotIn('Janeiro',page.locator('#incomeHead').inner_text())
   self.assertNotIn('1070',page.locator('#incomeRows .dre-code').all_text_contents())
   self.assertNotIn('1050',page.locator('#incomeRows .dre-code').all_text_contents(),'Linha somente com zero deve ficar oculta')
   self.assertNotIn('3030',page.locator('#incomeRows .dre-code').all_text_contents())
   self.assertEqual(page.locator('#currentPeriod,#previousPeriod,#lastYearPeriod').count(),0)
   self.assertEqual(errors,[])
   browser.close()
if __name__=='__main__':unittest.main()
