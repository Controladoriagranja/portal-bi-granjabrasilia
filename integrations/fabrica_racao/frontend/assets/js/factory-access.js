/* Permissão da sessão obtida no Worker autenticado. Não contém regra por e-mail. */
window.FactoryPageAccess = (() => {
  const ALL = ['consumo-racao','custo-producao','producao-formula','diario-fabrica'];
  let session = '', pending = null;
  function failure(message, status=503) {
    const error = new Error(message); error.status=status; error.code='FACTORY_PAGE_ACCESS'; return error;
  }
  function currentPage() {
    if (document.body?.dataset.page) return document.body.dataset.page;
    const file=location.pathname.split('/').pop();
    return ({'consumo-medio-racao.html':'consumo-racao','producao-formula-realizado.html':'producao-formula',
      'diario-da-fabrica.html':'diario-fabrica','custo-producao.html':'custo-producao',
      'movimentacao-materiais.html':'custo-producao','gastos-detalhamento.html':'custo-producao',
      'frete-detalhamento.html':'custo-producao'})[file] || 'diario-fabrica';
  }
  function denyPage() {
    document.querySelectorAll('body > header, body > main').forEach(el=>{
      if(!el.hasAttribute('data-factory-display')) {
        el.dataset.factoryDisplay=el.style.display;el.dataset.factoryPriority=el.style.getPropertyPriority('display');
        el.dataset.factoryHidden=el.hidden?'1':'0';
      }
      el.hidden=true;el.style.setProperty('display','none','important');
    });
    if(document.getElementById('factoryPageDenied'))return;
    const notice=document.createElement('section');notice.id='factoryPageDenied';notice.setAttribute('role','alert');
    notice.style.cssText='margin:30px;padding:24px;border:1px solid #d6dee6;border-radius:12px;background:#fff;color:#17334d';
    const title=document.createElement('h2');title.textContent='Tela não autorizada';
    const text=document.createElement('p');text.textContent='Seu acesso não inclui Custo Produção ou seus detalhamentos. As outras telas continuam disponíveis no menu.';
    notice.append(title,text);document.body.append(notice);
  }
  function restorePage() {
    document.querySelectorAll('[data-factory-display]').forEach(el=>{
      el.style.setProperty('display',el.dataset.factoryDisplay,el.dataset.factoryPriority);
      el.hidden=el.dataset.factoryHidden==='1';
      delete el.dataset.factoryDisplay;delete el.dataset.factoryPriority;delete el.dataset.factoryHidden;
    });
    document.getElementById('factoryPageDenied')?.remove();
  }
  function load() {
    const token=getPortalToken();
    if(!token)return Promise.reject(failure('Entre pela CENTRAL para consultar suas permissões.',401));
    if(session===token && pending)return pending;
    session=token;
    pending=(async()=>{
      const controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),15000);
      try {
        const base=new URL(APP_CONFIG.API_URL);
        const response=await fetch(new URL('/api/portal/fabrica_racao/acesso',base),{
          method:'GET',cache:'no-store',credentials:'omit',redirect:'error',signal:controller.signal,
          headers:{Accept:'application/json',Authorization:'Bearer '+token}
        });
        if(getPortalToken()!==token)throw failure('A sessão foi alterada. Abra novamente pela CENTRAL.',401);
        if(!response.ok)throw failure('Não foi possível validar as telas autorizadas. Reabra pela CENTRAL.',response.status);
        const policy=await response.json();
        const expected=ALL.filter(page=>page!=='custo-producao'||policy.costProductionAllowed);
        if(policy.ok!==true || policy.policyVersion!==1 || typeof policy.costProductionAllowed!=='boolean' ||
           !Array.isArray(policy.pageIds) || policy.pageIds.length!==expected.length || !expected.every(page=>policy.pageIds.includes(page)))
          throw failure('Resposta de permissões inválida. Reabra pela CENTRAL.');
        if(!policy.pageIds.includes(currentPage()))denyPage();else restorePage();
        return Object.freeze({...policy,pageIds:Object.freeze([...policy.pageIds])});
      } finally {clearTimeout(timeout);}
    })();
    const request=pending;
    request.catch(()=>{if(session===token && pending===request)pending=null;});
    return request;
  }
  async function authorizeCurrentPage(token) {
    const policy=await load();
    if(getPortalToken()!==token)throw failure('A sessão foi alterada. Abra novamente pela CENTRAL.',401);
    if(!policy.pageIds.includes(currentPage()))throw failure('Seu acesso não inclui Custo Produção ou seus detalhamentos.',403);
    return policy;
  }
  return Object.freeze({load,authorizeCurrentPage});
})();
