"""HTML e JS reais em Chrome offline; Worker/Render/API simulados. Sem produção."""
from pathlib import Path
import re
import subprocess
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

ROOT=Path(__file__).resolve().parents[1]
BI=ROOT.parent/'bi-fabrica-racao'

def main():
    drivers=list((Path.home()/'.cache/selenium/chromedriver/win64').glob('*/chromedriver.exe'))
    if not drivers:raise RuntimeError('Requer ChromeDriver já instalado; não baixar dependências.')
    options=Options();options.binary_location=r'C:\Program Files\Google\Chrome\Application\chrome.exe'
    for arg in ('--headless=new','--disable-background-networking','--disable-extensions','--disable-sync','--no-first-run'):
        options.add_argument(arg)
    options.set_capability('goog:loggingPrefs',{'browser':'ALL'})
    driver=webdriver.Chrome(service=Service(str(max(drivers,key=lambda p:tuple(map(int,p.parent.name.split('.'))))),log_output=subprocess.DEVNULL),options=options)
    def inject(source):
        driver.execute_script("const s=document.createElement('script');s.textContent=arguments[0];document.head.appendChild(s)",source)
    def load_html(file):
        driver.get('data:text/html,<html><head></head><body></body></html>')
        driver.execute_script('document.documentElement.innerHTML=arguments[0]',file.read_text(encoding='utf-8'))
    checks=0
    try:
        driver.execute_cdp_cmd('Network.enable',{})
        driver.execute_cdp_cmd('Network.setBlockedURLs',{'urls':['http://*','https://*']})
        for page in ('custo-producao.html','movimentacao-materiais.html','gastos-detalhamento.html','frete-detalhamento.html',
                     'consumo-medio-racao.html','producao-formula-realizado.html','diario-da-fabrica.html'):
            load_html(BI/page)
            for name in ('config.js','factory-access.js','api.js'):
                inject((BI/'assets/js'/name).read_text(encoding='utf-8'))
            driver.execute_script("""
              window.fixtureToken='restricted-fixture';getPortalToken=()=>fixtureToken;
              window.calls=[];window.failPolicy=false;
              window.fetch=async(url,options)=>{
                const path=new URL(url).pathname;calls.push({path,options});
                if(path.endsWith('/acesso')){
                  const allowed=options.headers.Authorization==='Bearer other-fixture';
                  const pageIds=['consumo-racao','custo-producao','producao-formula','diario-fabrica'].filter(p=>p!=='custo-producao'||allowed);
                  return new Response(JSON.stringify({ok:true,policyVersion:1,costProductionAllowed:allowed,pageIds}),{status:failPolicy?503:200});
                }
                return new Response(JSON.stringify({ok:true,dados:[]}),{status:200});
              };
            """)
            result=driver.execute_async_script("""
              const done=arguments[0];(async()=>{
                const policy=await FactoryPageAccess.load();
                const blocked=document.body.dataset.page==='custo-producao';
                if(policy.pageIds.length!==3 || policy.costProductionAllowed!==false)throw Error('Exceção deveria retornar 3 telas');
                let rejected=false;
                try {await apiGet('/api/portal/fabrica_racao/dados/custo_producao_mensal');}catch(error){rejected=error.status===403;}
                if(blocked && (!rejected || calls.some(c=>c.path.endsWith('custo_producao_mensal'))))throw Error('Página de custo fez consulta');
                if(blocked && !document.getElementById('factoryPageDenied'))throw Error('Faltou aviso de página negada');
                if(!blocked && document.getElementById('factoryPageDenied'))throw Error('Tela permitida foi bloqueada');
                const count=calls.filter(c=>c.path.endsWith('/acesso')).length;
                await FactoryPageAccess.load();
                if(calls.filter(c=>c.path.endsWith('/acesso')).length!==count)throw Error('Repetiu consulta de permissão na mesma sessão');
                done({ok:true});
              })().catch(error=>done({error:error.message}));
            """)
            assert result.get('ok'),(page,result)
            inject((BI/'assets/js/sidebar.js').read_text(encoding='utf-8'))
            from selenium.webdriver.support.ui import WebDriverWait
            WebDriverWait(driver,5).until(lambda d:d.execute_script("return document.querySelectorAll('.side-nav-link').length===3"))
            assert not driver.execute_script("return !!document.querySelector('.side-nav-link[href=\"custo-producao.html\"]')"),page
            other=driver.execute_async_script("""
              const done=arguments[0];fixtureToken='other-fixture';
              (async()=>{const p=await FactoryPageAccess.load();await apiGet('/api/portal/fabrica_racao/dados/custo_producao_mensal');
              done({all:p.pageIds.length===4&&p.costProductionAllowed,allowed:calls.at(-1).path.endsWith('custo_producao_mensal'),restored:!document.getElementById('factoryPageDenied')&&!document.querySelector('main')?.hidden});})().catch(e=>done({error:e.message}));
            """)
            assert other.get('all') and other.get('allowed') and other.get('restored'),(page,other)
            checks+=5
        # Formulário original do Portal: nenhum botão/campo novo, nem escrita do escopo.
        load_html(ROOT/'index.html')
        html=(ROOT/'index.html').read_text(encoding='utf-8')
        for source in re.findall(r'<script>([\s\S]*?)</script>',html):inject(source)
        inject((ROOT/'assets/js/user-management.js').read_text(encoding='utf-8'))
        result=driver.execute_async_script("""
          const done=arguments[0];(async()=>{
            db.sectors=['integracao','matrizes','fabrica_de_racao'];db.sectorMeta={};db.reports=[];syncSectors();
            db.users=[{id:1,dbId:1,name:'Admin',email:'admin@example.invalid',role:'admin',status:'active',sectors:[]},
              {id:41,dbId:41,name:'Pessoa restrita',email:'restricted@example.invalid',role:'sector',status:'active',sectors:['integracao','matrizes','fabrica_de_racao'],factoryAccess:{costProductionAllowed:false}},
              {id:42,dbId:42,name:'Outra pessoa',email:'other@example.invalid',role:'sector',status:'active',sectors:['fabrica_de_racao']}];
            currentUser=db.users[0];setCommercialAccessForm=()=>{};loadZootecnicoAccessForm=async()=>{};
            readZootecnicoAccessForm=()=>({formVersion:3,mode:'none',userIds:[],identityId:null,allowPending:true});
            let saved;portalApiRequest=async(path,options)=>{saved={path,body:JSON.parse(options.body)};return {ok:true};};
            showToast=()=>{};refreshAdminCrudViews=()=>{};
            openEditUser(41);
            if(document.getElementById('euFactoryCostAccess'))throw Error('Não deve existir campo novo');
            await saveEditUser();
            if(saved.path!=='/api/admin/usuarios/41'||'factoryAccess' in saved.body)throw Error('Formulário não deve sobrescrever a configuração interna');
            if(saved.body.sectors.join(',')!=='integracao,matrizes,fabrica_de_racao')throw Error('Setores foram alterados');
            openEditUser(42);if(document.getElementById('euFactoryCostAccess'))throw Error('Campo indevido para outros usuários');
            openEditUser(1);if(document.getElementById('euFactoryCostAccess'))throw Error('Campo indevido para Admin');
            done({ok:true});
          })().catch(error=>done({error:error.message,stack:error.stack}));
        """)
        assert result.get('ok'),result
        checks+=5
        errors=[r for r in driver.get_log('browser') if r['level']=='SEVERE' and r.get('source')=='javascript']
        assert not errors,errors
        print(f'Chrome offline: {checks} verificações de páginas/menu/sessão/formulário; sem erros JavaScript. API simulada.')
    finally:driver.quit()

if __name__=='__main__':main()
