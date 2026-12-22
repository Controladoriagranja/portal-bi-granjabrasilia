"""Offline responsive navigation checks; permission helpers use local fixtures."""
from pathlib import Path
import re
import subprocess
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

ROOT = Path(__file__).resolve().parents[1]


def main():
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    drivers = list((Path.home() / '.cache/selenium/chromedriver/win64').glob('*/chromedriver.exe'))
    options = Options()
    for arg in ('--headless=new', '--disable-background-networking', '--disable-extensions', '--disable-gpu'):
        options.add_argument(arg)
    options.set_capability('goog:loggingPrefs', {'browser': 'ALL'})
    driver = webdriver.Chrome(service=Service(str(max(drivers, key=lambda p: tuple(map(int, p.parent.name.split('.'))))), log_output=subprocess.DEVNULL), options=options)
    checks = 0
    try:
        driver.execute_cdp_cmd('Network.enable', {})
        driver.execute_cdp_cmd('Network.setBlockedURLs', {'urls': ['http://*', 'https://*']})
        driver.get('about:blank')
        driver.execute_script('document.documentElement.innerHTML=arguments[0]', html)
        # Execute only the real navigation and report-authorization functions.
        source = html[html.index('function getUserReports()'):html.index('function canOpenReportPage')]
        source += html[html.index("let activeSectorTab = 'all';"):html.index('\nfunction reportCard')]
        driver.execute_script("""
          const script=document.createElement('script');script.textContent=arguments[0];document.head.append(script);
        """, """
          let currentUser={role:'admin'};
          let SECTORS=['second','first','hidden'];
          const db={reports:[
            {id:1,title:'Produ\u00e7\u00e3o',desc:'Aves e ra\u00e7\u00e3o',sector:'first'},
            {id:2,title:'Custos',desc:'Produ\u00e7\u00e3o mensal',sector:'second'},
            {id:3,title:'Privado',desc:'Restrito',sector:'hidden'}]};
          function isUserManagementOnly(){return false;}
          function reportRoleAllowed(r,u){return true;}
          function canAccessGeneralView(u){return u.role==='admin';}
          function sectorColor(){return '#34d399';}
          function sectorLabel(s){return s==='first'?'F\u00e1brica de Farinha e \u00d3leo':s;}
          function sectorTagStyle(){return '';}
          window.opened=[];function openReport(id){opened.push(id);}
        """ + source + """
          document.querySelectorAll('.screen,.view').forEach(e=>e.classList.remove('active'));
          document.getElementById('screen-portal').classList.add('active');
          document.getElementById('view-reports').classList.add('active');
          renderReportTabs();
        """)
        def check(js):
            nonlocal checks
            assert driver.execute_script('return ' + js), js
            checks += 1
        check("document.querySelectorAll('#allReportGrid .report-card').length===3")
        check("[...document.querySelectorAll('#reportTabs .report-sector-chip')].map(b=>b.dataset.sector).join(',')==='all,second,first,hidden'")
        driver.execute_script("document.getElementById('reportSearch').value='PRODUCAO';filterReportTab('first');")
        check("document.querySelectorAll('#allReportGrid .report-card').length===1")
        check("document.querySelectorAll('#reportTabs input:checked').length===1")
        driver.execute_script("document.querySelector('#allReportGrid .btn-open').click()")
        check("opened[0]===1")
        driver.execute_script("document.getElementById('reportSearch').value='inexistente';filterReportTab();")
        check("!document.getElementById('reportEmpty').hidden")
        driver.execute_script("resetReportFilters();currentUser={role:'sector',sectors:['first']};renderReportTabs();")
        check("document.querySelectorAll('#allReportGrid .report-card').length===1")
        check("document.querySelectorAll('#reportTabs .report-sector-chip').length===2")
        driver.execute_script("filterReportTab('hidden')")
        check("document.querySelectorAll('#allReportGrid .report-card').length===1")
        driver.execute_script("currentUser={role:'sector',reportAccessMode:'specific',reportIds:[2]};renderReportTabs();")
        check("document.querySelector('#allReportGrid .report-title').textContent==='Custos'")
        driver.execute_script("currentUser={role:'admin'};SECTORS.unshift('new');db.reports.push({id:4,title:'Novo',desc:'',sector:'new'});renderReportTabs();")
        check("document.querySelectorAll('#reportTabs .report-sector-chip')[1].dataset.sector==='new'")
        driver.execute_script("db.reports[0].sector='new';renderReportTabs();")
        check("![...document.querySelectorAll('#reportTabs .report-sector-chip')].some(b=>b.dataset.sector==='first')")
        for width, height in ((1920,1080),(1366,768),(768,1024),(390,844),(360,800)):
            driver.set_window_size(width,height)
            check("document.documentElement.scrollWidth<=innerWidth")
            check("document.querySelector('#reportTabs').scrollWidth<=document.querySelector('#reportTabs').clientWidth")
            check("innerWidth<768 ? getComputedStyle(document.querySelector('#reportSectorToggle')).display!=='none' : getComputedStyle(document.querySelector('#reportTabs')).flexWrap==='wrap'")
        driver.execute_cdp_cmd('Emulation.setEmulatedMedia', {'features':[{'name':'prefers-reduced-motion','value':'reduce'}]})
        check("getComputedStyle(document.querySelector('#allReportGrid .report-card')).animationName==='none'")
        # Theme-variable compatibility, without changing the portal theme system.
        driver.execute_script("document.documentElement.style.setProperty('--surface','#161b22');document.documentElement.style.setProperty('--text','#e6edf3');")
        check("getComputedStyle(document.querySelector('#reportSectorToggle')).color==='rgb(230, 237, 243)'")
        errors=[entry for entry in driver.get_log('browser') if 'javascript' in entry.get('source','') and entry['level']=='SEVERE']
        assert not errors, errors
        print(f'{checks} checks passed: local browser, simulated users; no production requests.')
    finally:
        driver.quit()


if __name__ == '__main__':
    main()
