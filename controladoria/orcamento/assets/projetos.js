window.ProjetosFinanceiro=(()=>{
 'use strict';
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const money=v=>v==null?'—':Number(v).toLocaleString('pt-BR',{style:'currency',currency:'BRL'}),day=v=>{const d=iso(v);return d?d.split('-').reverse().join('/'):'—';};
 function iso(value){const v=String(value||'').trim();if(/^\d{4}-\d{2}-\d{2}/.test(v))return v.slice(0,10);const m=v.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);return m?m[3]+'-'+m[2]+'-'+m[1]:'';}
 function today(){return new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Sao_Paulo',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());}
 function situation(value){return String(value||'').replace(/\s+(?:EM\s+)?\d{2}\/\d{2}\/\d{4}.*$/i,'').trim();}
 function lead(row){if(/CANCEL/i.test(row.situacao))return 'Não se aplica';const forecast=iso(row.previsao_encerramento),closed=iso(row.encerramento);if(!forecast)return 'Sem previsão';if(row.status==='Encerrado'&&!closed)return 'Encerramento não informado';const days=Math.round((Date.parse(closed||today())-Date.parse(forecast))/86400000);return closed?(days>0?days+' dias de atraso':days<0?Math.abs(days)+' dias antecipado':'Encerrado no prazo'):(days>0?days+' dias de atraso':days<0?Math.abs(days)+' dias restantes':'Vence hoje');}
 let controller,generation=0,rows=[],active=false,mounted=false,period={},pending=false,selectedKey='',detailGeneration=0;
 const $=id=>document.getElementById(id);
 function mount(){
  if(mounted)return;mounted=true;
  $('projectsContent').classList.add('projects-panel');
  $('projectsContent').innerHTML='<header class="projects-heading"><div><h2>Projetos</h2><p>Acompanhamento de prazos e valores previstos e realizados</p></div></header><div class="projects-filters"><label>Empresa<select id="projectsCompany"><option value="">Todas</option></select></label><label>Unidade<select id="projectsUnit"><option value="">Todas</option></select></label><label>Situação do projeto<select id="projectsSituation"><option value="">Todas</option></select></label><label>Status<select id="projectsStatus"><option value="">Todos</option></select></label><label>Ano de criação<select id="projectsYear"></select></label><label>Mês de criação<select id="projectsMonth"></select></label><label>Dia de criação<select id="projectsDay"></select></label><label class="projects-search">Pesquisar projeto<input id="projectsSearch" type="search" placeholder="Código ou descrição"></label></div><p id="projectsState" role="status"></p><div id="projectsTable" class="projects-scroll"></div>';
  const panel=document.createElement('section');panel.id='projectDetail';panel.className='project-detail project-detail-page';panel.hidden=true;panel.innerHTML='<header><div><h2 id="projectTitle">Projeto</h2><p id="projectSubtitle"></p></div><button id="projectClose" type="button">← Voltar aos projetos</button></header><div id="projectBody" class="project-detail-body"></div>';$('projectsContent').append(panel);
  $('projectClose').onclick=()=>{history.pushState(null,'',location.pathname+location.search);showList();};
  window.addEventListener('popstate',()=>{if(active)route();});
  for(const id of ['projectsYear','projectsMonth','projectsDay'])$(id).onchange=()=>{dateOptions();render();};
  for(const id of ['projectsCompany','projectsUnit','projectsSituation','projectsStatus'])$(id).onchange=render;
  const filters=$('projectsContent').querySelector('.projects-filters');filters.id='projectsFilters';document.querySelector('.executive-filters').insertBefore(filters,document.querySelector('.filter-actions'));
  $('projectsSearch').oninput=render;
  $('projectsTable').onclick=e=>{const button=e.target.closest('[data-project-row]');if(button)detail(rows[Number(button.dataset.projectRow)]);};
  setInterval(()=>{if(active&&!document.hidden&&!selectedKey)load();},60000);
 }
 function options(id,field){const selected=$(id).value;$(id).innerHTML='<option value="">'+(id==='projectsStatus'?'Todos':'Todas')+'</option>'+[...new Set(rows.map(r=>r[field]).filter(v=>v!=null&&v!==''))].sort((a,b)=>String(a).localeCompare(String(b),'pt-BR',{numeric:true})).map(v=>'<option value="'+esc(v)+'">'+esc(v)+'</option>').join('');$(id).value=selected;}
 function dateOptions(){
  const months=['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'];
  for(const [id,part]of [['projectsYear',0],['projectsMonth',1],['projectsDay',2]]){
   const select=$(id),selected=select.value,values=[...new Set(rows.map(r=>iso(r.criacao)).filter(Boolean).map(d=>d.split('-')).filter(d=>part===0||((!$('projectsYear').value||d[0]===$('projectsYear').value)&&(part!==2||!$('projectsMonth').value||d[1]===$('projectsMonth').value))).map(d=>d[part]))].sort();
   select.innerHTML='<option value="">Todos</option>'+values.map(v=>'<option value="'+v+'">'+(part===1?months[Number(v)-1]:v)+'</option>').join('');select.value=values.includes(selected)?selected:'';
  }
 }
 function showList(){selectedKey='';detailGeneration++;$('projectDetail').hidden=true;for(const node of [$('projectsContent').querySelector('.projects-heading'),$('projectsState'),$('projectsTable')])node.hidden=false;}
 function route(){const match=location.hash.match(/^#projeto=(\d+)\/(\d+)\/(\d+)$/);if(!match){showList();return;}const row=rows.find(r=>String(r.empresa)===match[1]&&String(r.unidade)===match[2]&&String(r.projeto)===match[3]);if(row)detail(row,false);else showList();}
 function render(){
  if(pending)return;
  const search=$('projectsSearch').value.trim().toLocaleLowerCase('pt-BR');
  const visible=rows.map((r,index)=>({...r,index})).filter(r=>[['projectsCompany','empresa'],['projectsUnit','unidade'],['projectsSituation','situacao'],['projectsStatus','status']].every(([id,k])=>!$(id).value||String(r[k])===$(id).value)&&[['projectsYear',0],['projectsMonth',1],['projectsDay',2]].every(([id,part])=>!$(id).value||iso(r.criacao).split('-')[part]===$(id).value)&&(!search||(r.projeto+' '+r.descricao).toLocaleLowerCase('pt-BR').includes(search)));
  $('projectsState').textContent=visible.length+' de '+rows.length+' projeto(s)'+(period.inicio_movimento==='1900-01-01'?' · Base provisória · Histórico até '+day(period.fim_movimento):period.inicio_movimento?' · Movimento: '+day(period.inicio_movimento)+' a '+day(period.fim_movimento):'');
  const headers=['Empresa','Unidade','Projeto','Descrição do projeto','Criação','Previsão de encerramento','Data de encerramento','Situação do projeto','Prazo (dias)','Valor previsto','Valor real','Diferença','Status'];
  $('projectsTable').innerHTML=visible.length?'<table class="projects-table"><thead><tr>'+headers.map(h=>'<th scope="col">'+h+'</th>').join('')+'</tr></thead><tbody>'+visible.map(r=>'<tr><td>'+esc(r.empresa)+'</td><td>'+esc(r.unidade)+'</td><td><button type="button" class="project-link" data-project-row="'+r.index+'" aria-label="Detalhar projeto '+esc(r.projeto)+'">'+esc(r.projeto)+'</button></td><td><button type="button" class="project-link" data-project-row="'+r.index+'">'+esc(r.descricao)+'</button></td><td>'+day(r.criacao)+'</td><td>'+day(r.previsao_encerramento)+'</td><td>'+day(r.encerramento)+'</td><td>'+esc(r.situacao)+'</td><td class="'+(lead(r).includes('atraso')?'project-late':'')+'">'+esc(lead(r))+'</td><td>'+money(r.valor_previsto)+'</td><td>'+money(r.valor_real)+'</td><td class="'+(r.diferenca<0?'project-over-budget':'')+'">'+money(r.diferenca)+'</td><td><span class="project-status '+(r.status==='Atrasado'?'project-late':'')+'">'+esc(r.status)+'</span></td></tr>').join('')+'</tbody></table>':'<p class="projects-empty">Nenhum projeto encontrado para os filtros selecionados.</p>';
 }
 function clear(){for(const id of ['projectsCompany','projectsUnit','projectsSituation','projectsStatus','projectsSearch','projectsYear','projectsMonth','projectsDay'])$(id).value='';dateOptions();showList();history.replaceState(null,'',location.pathname+location.search);render();}
 function summary(data,row){
  const metadata=(data.secoes||[]).find(s=>s.titulo==='Informações do projeto');
  const lines=metadata?.linhas.map(line=>line[0]==='Situação'?[line[0],situation(line[1]),line[2]]:line)||[['Projeto',row.projeto,row.descricao],['Empresa',row.empresa,''],['Unidade',row.unidade,''],['Situação',row.situacao,''],['Valor previsto',money(row.valor_previsto),''],['Valor real',money(row.valor_real),'']];
  const groups=metadata?[lines.slice(0,9),lines.slice(9,17),lines.slice(17)]:[lines];
  return '<div class="project-report-summary">'+groups.map(group=>'<dl>'+group.map(([label,value,description])=>'<div><dt>'+esc(label)+'</dt><dd><span>'+esc(value||'—')+'</span>'+(description&&description!=='-'?'<span>'+esc(description)+'</span>':'')+'</dd></div>').join('')+'</dl>').join('')+'</div><p class="project-report-result"><span>Status: <strong class="'+(row.status==='Atrasado'?'project-late':'')+'">'+esc(row.status)+'</strong></span><span>Prazo: <strong>'+esc(lead(row))+'</strong></span><span>Diferença: <strong class="'+(row.diferenca<0?'project-over-budget':'')+'">'+money(row.diferenca)+'</strong></span></p>';
 }
 async function detail(row,navigate=true){
  const key=[row.empresa,row.unidade,row.projeto].join('/'),request=++detailGeneration;selectedKey=key;if(navigate)history.pushState(null,'','#projeto='+key);for(const node of [$('projectsContent').querySelector('.projects-heading'),$('projectsState'),$('projectsTable')])node.hidden=true;$('projectTitle').textContent=row.projeto+' · '+row.descricao;$('projectSubtitle').textContent='Empresa '+row.empresa+' · Unidade '+row.unidade;$('projectBody').textContent='Consultando o projeto...';$('projectDetail').hidden=false;$('projectBody').scrollTop=0;$('projectDetail').dataset.key=key;
  try{
   const data=await SuprimentosApi.get('projetos/detalhe',{empresa:row.empresa,unidade:row.unidade,projeto:row.projeto});if(request!==detailGeneration||!active||selectedKey!==key)return;
   $('projectBody').innerHTML=summary(data,row)+(data.secoes||[]).filter(section=>section.titulo!=='Informações do projeto').map(section=>'<section class="project-section"><h3>'+esc(section.titulo.startsWith('Nr. AP')?'Movimentos do projeto':section.titulo.startsWith('OC ·')?'Ordens de compra':section.titulo)+'</h3><div class="projects-scroll"><table class="projects-table"><thead><tr>'+section.colunas.map(h=>'<th scope="col">'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+section.linhas.map(line=>'<tr>'+line.map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div></section>').join('')+'<p class="project-source-note">Valor real e diferença seguem o cabeçalho do projeto no Agrosys. O resumo financeiro mantém os valores originais do relatório.</p>'+(!data.secoes?.length?'<p>O relatório não informa movimentos ou itens para este projeto.</p>':'');
  }catch(e){if(request===detailGeneration&&active)$('projectBody').textContent=e.message;}
 }
 async function load(){
  mount();active=true;$('projectsFilters').hidden=false;document.querySelector('.executive-filters').classList.add('projects-active');const id=++generation;controller?.abort();controller=new AbortController();$('projectsContent').hidden=false;$('projectsState').textContent='Consultando os projetos...';
  $('error').hidden=true;$('notice').hidden=true;$('context').textContent='';$('loading').hidden=true;
  try{const data=await SuprimentosApi.get('projetos',{},controller.signal);if(id!==generation||!active)return;if(data.em_processamento){pending=true;rows=[];$('projectsState').textContent=data.mensagem;$('projectsTable').innerHTML='<p class="projects-empty">Os dados aparecerão automaticamente quando a coleta terminar.</p>';$('updated').textContent='—';return;}pending=false;rows=data.projetos.map(r=>({...r,situacao:situation(r.situacao),encerramento:iso(r.encerramento)||iso((String(r.situacao).match(/\d{2}\/\d{2}\/\d{4}/)||[])[0])}));period=data.periodo||{};for(const [key,field]of [['projectsCompany','empresa'],['projectsUnit','unidade'],['projectsSituation','situacao'],['projectsStatus','status']])options(key,field);dateOptions();render();if(selectedKey){const selected=rows.find(r=>[r.empresa,r.unidade,r.projeto].join('/')===selectedKey);if(selected)detail(selected,false);else showList();}else route();$('updated').textContent=data.atualizado_em?new Date(data.atualizado_em).toLocaleString('pt-BR',{timeZone:'America/Sao_Paulo'}):'—';}
  catch(e){if(e.name!=='AbortError'&&id===generation){rows=[];$('projectsTable').replaceChildren();$('projectsState').textContent=e.message;}}
 }
 function hide(){active=false;generation++;controller?.abort();if($('projectsFilters'))$('projectsFilters').hidden=true;document.querySelector('.executive-filters').classList.remove('projects-active');detailGeneration++;selectedKey='';if($('projectDetail'))$('projectDetail').hidden=true;if(location.hash.startsWith('#projeto='))history.replaceState(null,'',location.pathname+location.search);}
 return{load,hide,clear};
})();
