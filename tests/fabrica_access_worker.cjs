/* Worker real, consultas central/privada simuladas. Nenhuma rede. */
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(path.join(__dirname,'../integrations/zootecnico/worker/worker.js'),'utf8');
const origin='https://controladoriagranja.github.io';
const pages=['consumo-racao','custo-producao','producao-formula','diario-fabrica'];
const policy=allowed=>({policyVersion:1,costProductionAllowed:allowed,pageIds:pages.filter(p=>p!=='custo-producao'||allowed)});
async function run(endpoint,allowed=false,method='GET',custom={},payload=undefined) {
  let privateCalls=0,authCalls=0;
  class OfflineRequest extends Request {constructor(input,init={}){super(input,{...init,...(init.body&&typeof init.body==='object'?{duplex:'half'}:{})});}}
  const scope={URL,Headers,Request:OfflineRequest,Response,TextEncoder,TextDecoder,btoa,
    fetch:async()=>{authCalls++;return new Response(JSON.stringify({ok:true,user:{id:41,ativo:true,email:'fixture@example.invalid',factoryAccess:policy(allowed),...custom}}),{status:200});}};
  vm.createContext(scope);new vm.Script(source.replace('export default','globalThis.worker=')).runInContext(scope);
  const response=await scope.worker.fetch(new Request('https://worker.invalid'+endpoint,{method,headers:{Origin:origin,Authorization:'Bearer fixture-only','X-Portal-Authorization':'Bearer forged','X-Factory-Access':'all',...(payload===undefined?{}:{'Content-Type':'application/json'})},body:payload}),{
    API_USER:'fixture',API_PASSWORD:'fixture',PRIVATE_API:{fetch:async()=>{privateCalls++;return new Response('{}',{status:200});}}
  });
  return {response,privateCalls,authCalls};
}
(async()=>{
  let checks=0;
  function check(value,message){assert.ok(value,message);checks++;}
  const denied=['custo_producao_mensal','movimentacao_materiais','gastos_detalhes','gastos_conferencia','frete_detalhes','frete_conferencia'];
  for(const table of denied){
    let result=await run('/api/portal/fabrica_racao/dados/'+table+'?usuario_id=1&role=admin');
    check(result.response.status===403&&result.privateCalls===0,'Bloquear custos antes da API privada: '+table);
    result=await run('/api/portal/fabrica_racao/dados/'+table,true);
    check(result.response.status===200&&result.privateCalls===1,'Outros usuários continuam normais: '+table);
  }
  for(const table of ['consumo_medio_racao','metas','producao_formula_contexto_bi','producao_formula_realizado_bi']){
    const r=await run('/api/portal/fabrica_racao/dados/'+table+'?pagina=1&tamanho=500');
    check(r.response.status===200&&r.privateCalls===1,'Preservar '+table);
    check(r.authCalls===1,'Uma validação de sessão por consulta, sem polling');
  }
  check((await run('/api/portal/fabrica_racao/diario?ano=2026&mes=12')).response.status===200,'Preservar Diário');
  for(const endpoint of ['/api/portal/fabrica_racao/exportar/custo_producao_mensal',
    '/api/portal/fabrica_racao/dados/tabela_futura','/api/portal/fabrica_racao/dados/%63usto_producao_mensal',
    '/api/portal/fabrica_racao/dados/%2563usto_producao_mensal',
    '/api/portal/fabrica_racao/diario?tabela=custo_producao_mensal',
    '/api/portal/fabrica-racao/dados/custo_producao_mensal']) {
    const r=await run(endpoint);check(r.response.status===403&&r.privateCalls===0,'Sem bypass: '+endpoint);
  }
  check((await run('/api/portal/fabrica_racao/dados/consumo_medio_racao',false,'POST')).response.status===403,'Sem consultas alternativas via POST');
  let r=await run('/api/portal/fabrica_racao/acesso');
  check(r.response.status===200&&r.privateCalls===0,'Catálogo autenticado sem tocar API interna');
  const metadata=await r.response.json();check(metadata.pageIds.length===3&&!metadata.pageIds.includes('custo-producao'),'Retornar só três páginas');
  check(r.response.headers.get('Cache-Control')==='no-store','Nenhum cache de permissão');
  r=await run('/api/portal/fabrica_racao/dados/custo_producao_mensal',false,'GET',{factoryAccess:undefined});
  check(r.response.status===503&&r.privateCalls===0,'Falhar fechado com backend antigo');
  r=await run('/api/portal/fabrica_racao/dados/consumo_medio_racao',true,'GET',{userManagementOnly:true});
  check(r.response.status===403&&r.privateCalls===0,'Gestão exclusiva não abre BI');
  for(const endpoint of ['/api/bi/zootecnico/resumo','/api/portal/matrizes/dados/lotes']){
    r=await run(endpoint);check(r.response.status===200&&r.privateCalls===1,'Não alterar outros BIs');
  }
  r=await run('/api/portal/consultas',false,'POST',{},JSON.stringify({esquema:'fabrica_racao',tabela:'custo_producao_mensal'}));
  check(r.response.status===403&&r.privateCalls===0,'Sem bypass por origem de dados no JSON');
  r=await run('/api/portal/consultas',false,'POST',{},JSON.stringify({esquema:'matrizes',tabela:'lotes'}));
  check(r.response.status===200&&r.privateCalls===1,'Preservar consultas JSON dos outros BIs');
  r=await run('/api/portal/consultas',true,'POST',{},JSON.stringify({esquema:'fabrica_racao',tabela:'custo_producao_mensal'}));
  check(r.response.status===200&&r.privateCalls===1,'Outros usuários mantêm consultas de custos por JSON');
  r=await run('/api/portal/consultas',false,'POST',{},'{invalid');
  check(r.response.status===403&&r.privateCalls===0,'JSON inválido não é encaminhado sem validação');
  r=await run('/api/portal/consultas',false,'POST',{},JSON.stringify({esquema:'matrizes',dados:'x'.repeat(70000)}));
  check(r.response.status===403&&r.privateCalls===0,'Validação de origem tem limite de tamanho');
  console.log(JSON.stringify({checks,network:'simulada',workerRuntimeReal:false}));
})().catch(error=>{console.error(error);process.exitCode=1;});
