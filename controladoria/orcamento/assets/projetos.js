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
 const chartInstances=new Map(),tableSorts=new Map(),chartSelections=new Map();let chartRows=[];
 const collator=new Intl.Collator('pt-BR',{numeric:true,sensitivity:'base'});
 const fields=new Map(),filterDefs=[['projectsCompany','Empresa','empresa'],['projectsUnit','Unidade','unidade'],['projectsSituation','Situação do projeto','situacao'],['projectsStatus','Status','status'],['projectsYear','Ano de criação',0],['projectsMonth','Mês de criação',1],['projectsDay','Dia de criação',2]];
 const entity=(row,key)=>String(row[key])+(row[key+'_nome']?' · '+row[key+'_nome']:'');
 function mount(){
  if(mounted)return;mounted=true;
  $('projectsContent').classList.add('projects-panel');
  $('projectsContent').innerHTML='<header class="projects-heading"><div><h2>Projetos</h2></div><dl id="projectsTotals" class="projects-totals" aria-label="Totais dos projetos filtrados" aria-live="polite"></dl></header><div id="projectsFilters" class="projects-filters">'+filterDefs.map(([id,label])=>'<div class="dre-field"><span>'+label+'</span><details class="dre-multi" id="'+id+'"><summary><span class="dre-summary">Todos</span><span>⌄</span></summary><div class="dre-menu"><div class="dre-search"><input type="search" placeholder="Pesquisar..." aria-label="Pesquisar '+label+'"></div><div class="dre-options"></div><div class="dre-count"></div></div></details></div>').join('')+'<label class="projects-search">Pesquisar projeto<input id="projectsSearch" type="search" placeholder="Código ou descrição"></label></div><p id="projectsState" role="status"></p><div id="projectsTable" class="projects-scroll"></div>';
  const charts=document.createElement('div');charts.id='projectsCharts';charts.className='projects-charts';charts.innerHTML=[['situation','Situação do projeto'],['status','Status']].map(([key,label])=>'<figure><h3>'+(key==='situation'?'Valor por situação do projeto':'Valor real por status')+'</h3>'+(key==='situation'?'<p class="projects-chart-basis">Bloqueado: valor previsto · Demais situações: valor real</p>':'')+'<div id="projectsChart-'+key+'" class="projects-chart" role="img" aria-label="'+(key==='situation'?'Valor por situação: bloqueado usa o previsto; demais usam o real':'Valor real por status')+'"></div><figcaption class="projects-chart-caption"></figcaption></figure>').join('');$('projectsContent').insertBefore(charts,$('projectsContent').firstChild);
  new ResizeObserver(()=>{if(active&&!selectedKey&&charts.clientWidth)drawCharts(chartRows);}).observe(charts);
  document.addEventListener('dashboard:theme-changed',()=>{if(active&&!selectedKey)drawCharts(chartRows);});
  const panel=document.createElement('section');panel.id='projectDetail';panel.className='project-detail project-detail-page';panel.hidden=true;panel.innerHTML='<header><div><h2 id="projectTitle">Projeto</h2><p id="projectSubtitle"></p></div><button id="projectClose" type="button">← Voltar aos projetos</button></header><div id="projectBody" class="project-detail-body"></div>';$('projectsContent').append(panel);
  $('projectClose').onclick=()=>{history.pushState(null,'',location.pathname+location.search);showList();};
  window.addEventListener('popstate',()=>{if(active)route();});
  const filters=$('projectsFilters');document.querySelector('.executive-filters').insertBefore(filters,document.querySelector('.filter-actions'));
  for(const [id]of filterDefs){
   const host=$(id),field={host,options:[],selected:id==='projectsStatus'?new Set(['Atrasado','No prazo']):null};fields.set(id,field);
   host.addEventListener('toggle',()=>{if(host.open)for(const other of fields.values())if(other!==field)other.host.open=false;});
   host.querySelector('.dre-search input').oninput=()=>searchOptions(field);
   host.querySelector('.dre-options').onchange=e=>{
    chartSelections.delete(id);const input=e.target;if(input.hasAttribute('data-all'))field.selected=input.checked?null:new Set();
    else{if(field.selected===null)field.selected=new Set(field.options.map(o=>o.value));input.checked?field.selected.add(input.value):field.selected.delete(input.value);}
    updateOptions();render();
   };
  }
  document.addEventListener('click',e=>{if(!filters.contains(e.target))closeFilters();});
  document.addEventListener('keydown',e=>{if(e.key==='Escape')closeFilters();});
  $('projectsSearch').oninput=render;
  $('projectsTable').onclick=e=>{const button=e.target.closest('[data-project-row]');if(button)detail(rows[Number(button.dataset.projectRow)]);};
  setInterval(()=>{if(active&&!document.hidden&&!selectedKey)load();},60000);
 }
 function closeFilters(){for(const field of fields.values())field.host.open=false;}
 function accepts(id,value){const f=fields.get(id);return f.selected===null||f.selected.has(String(value));}
 function searchOptions(field){const query=field.host.querySelector('.dre-search input').value.toLocaleLowerCase('pt-BR');field.host.querySelectorAll('.dre-option:not(.dre-all)').forEach(label=>label.hidden=!label.textContent.toLocaleLowerCase('pt-BR').includes(query));}
 function paintOptions(id,options){
  const f=fields.get(id);f.options=options;if(f.selected!==null)f.selected=new Set([...f.selected].filter(v=>options.some(o=>o.value===v)));
  const count=f.selected===null?options.length:f.selected.size,all=options.length>0&&count===options.length;
  f.host.querySelector('.dre-options').innerHTML='<label class="dre-option dre-all"><input type="checkbox" data-all '+(all?'checked':'')+'>Selecionar todos</label>'+options.map(o=>'<label class="dre-option"><input type="checkbox" value="'+esc(o.value)+'" '+(f.selected===null||f.selected.has(o.value)?'checked':'')+'><span>'+esc(o.label)+'</span></label>').join('');
  f.host.querySelector('[data-all]').indeterminate=count>0&&!all;
  f.host.querySelector('.dre-summary').textContent=!options.length?'Sem opções':!count?'Nenhum':all?'Todos':count===1?options.find(o=>f.selected.has(o.value)).label:count+' selecionados';
  f.host.querySelector('.dre-count').textContent=options.length+' opções';searchOptions(f);
 }
 function updateOptions(){
  const months=['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'];
  for(const [id,,key]of filterDefs){
   const candidates=rows.filter(r=>id!=='projectsUnit'||accepts('projectsCompany',r.empresa));
   const values=new Map();
   for(const row of candidates){
    let value,label;
    if(typeof key==='number'){
     const parts=iso(row.criacao).split('-');if(parts.length!==3)continue;
     if(key>0&&!accepts('projectsYear',parts[0]))continue;
     if(key>1&&!accepts('projectsMonth',parts[1]))continue;
     value=parts[key];label=key===1?months[Number(value)-1]:value;
    }else{value=String(row[key]??'');label=['empresa','unidade'].includes(key)?entity(row,key):value;}
    if(value)values.set(value,label);
   }
   const options=[...values].sort(([a],[b])=>a.localeCompare(b,'pt-BR',{numeric:true})).map(([value,label])=>({value,label}));
   if(id==='projectsYear')options.reverse();paintOptions(id,options);
  }
 }
 function showList(){selectedKey='';detailGeneration++;$('projectDetail').hidden=true;for(const node of [$('projectsCharts'),$('projectsContent').querySelector('.projects-heading'),$('projectsState'),$('projectsTable')])node.hidden=false;$('projectsState').hidden=!pending;if(pending)$('projectsCharts').hidden=true;else drawCharts(chartRows);}
 function route(){const match=location.hash.match(/^#projeto=(\d+)\/(\d+)\/(\d+)$/);if(!match){showList();return;}const row=rows.find(r=>String(r.empresa)===match[1]&&String(r.unidade)===match[2]&&String(r.projeto)===match[3]);if(row)detail(row,false);else showList();}
 function drawCharts(visible){
  chartRows=visible;const host=$('projectsCharts');if(!host||host.hidden||!active||selectedKey||!host.clientWidth)return;
  const style=getComputedStyle(document.body),color=style.getPropertyValue('--text').trim()||'#342725',border=style.getPropertyValue('--border').trim()||'#e6ddd7';
  const colors={BLOQUEADO:'#c28a20',ENCERRADO:'#677784',LIBERADO:'#20866a',Atrasado:'#c32438',Encerrado:'#677784','No prazo':'#20866a'};
  for(const [key,field]of [['situation','situacao'],['status','status']]){
   const sums=new Map();for(const row of visible){const label=row[field]||'Não informado';sums.set(label,(sums.get(label)||0)+Math.round(Number((key==='situation'&&label.toUpperCase()==='BLOQUEADO'?row.valor_previsto:row.valor_real)||0)*100));}
   const groups=[...sums].sort(([a],[b])=>a.localeCompare(b,'pt-BR')),element=$('projectsChart-'+key);
   let chart=chartInstances.get(key);if(!chart){chart=echarts.init(element);chartInstances.set(key,chart);chart.on('click',event=>{const label=event.componentType==='yAxis'?event.value:event.componentType==='series'?event.name:null;if(label==null||!active||selectedKey)return;const id=key==='situation'?'projectsSituation':'projectsStatus',filter=fields.get(id),previous=chartSelections.get(id);if(previous?.label===String(label)&&filter.selected?.size===1&&filter.selected.has(String(label))){filter.selected=previous.selected===null?null:new Set(previous.selected);chartSelections.delete(id);}else{chartSelections.set(id,{label:String(label),selected:filter.selected===null?null:new Set(filter.selected)});filter.selected=new Set([String(label)]);}closeFilters();updateOptions();render();$('projectsTable').scrollTop=0;$('projectsTable').scrollIntoView({block:'nearest',behavior:'smooth'});});}chart.resize();
   element.parentElement.querySelector('figcaption').textContent=groups.length?groups.map(([label,cents])=>label+' ('+(key==='situation'&&label.toUpperCase()==='BLOQUEADO'?'previsto':'real')+'): '+money(cents/100)).join(' · '):'Nenhum projeto nos filtros selecionados.';
   chart.setOption({animation:false,textStyle:{color},aria:{enabled:true},grid:{left:95,right:95,top:8,bottom:25,containLabel:false},tooltip:{trigger:'item',confine:true,formatter:p=>esc(p.name)+'<br>'+(key==='situation'&&p.name.toUpperCase()==='BLOQUEADO'?'Valor previsto':'Valor real')+': <strong>'+money(p.value)+'</strong>'},xAxis:{type:'value',splitNumber:element.clientWidth<500?2:5,axisLabel:{hideOverlap:true,fontSize:10,color,formatter:v=>compactMoney(v)},splitLine:{lineStyle:{color:border}},axisLine:{show:false},axisTick:{show:false}},yAxis:{type:'category',triggerEvent:true,inverse:true,data:groups.map(([label])=>label),axisLabel:{fontSize:11,color},axisLine:{show:false},axisTick:{show:false}},series:[{type:'bar',cursor:'pointer',barMaxWidth:24,data:groups.map(([label,cents])=>({value:cents/100,itemStyle:{color:colors[label]||'#7a1726',borderRadius:[0,4,4,0]}})),label:{show:true,position:'right',fontSize:11,color,formatter:p=>compactMoney(p.value)}}],graphic:groups.length?[]:[{type:'text',left:'center',top:'middle',style:{text:'Nenhum projeto nos filtros selecionados.',fill:color,fontSize:11}}]},true);
  }
 }
 function compactMoney(value){const a=Math.abs(value),scale=a>=1e9?1e9:a>=1e6?1e6:a>=1e3?1e3:1;return 'R$ '+(value/scale).toLocaleString('pt-BR',{maximumFractionDigits:scale===1?2:1})+(scale===1e9?' bi':scale===1e6?' mi':scale===1e3?' mil':'');}
 function sortableValue(cell){
  const text=cell?.textContent.trim()||'';if(!text||text==='—'||text==='-')return null;
  const date=text.match(/^(\d{2})\/(\d{2})\/(\d{4})(?:\s+(\d{2}):(\d{2})(?::(\d{2}))?)?$/);
  if(date)return Date.UTC(+date[3],+date[2]-1,+date[1],+(date[4]||0),+(date[5]||0),+(date[6]||0));
  const days=text.match(/^(\d+) dias? (?:de atraso|restantes?|antecipado)$/);
  if(days)return +days[1]*(/restante|antecipado/.test(text)?-1:1);
  if(text==='Vence hoje'||text==='Encerrado no prazo')return 0;
  if(['Sem previsão','Não se aplica','Encerramento não informado'].includes(text))return null;
  const numeric=text.replace(/R\$|%|\s/g,'');
  if(/^[+-]?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?$/.test(numeric))return Number(numeric.replace(/\./g,'').replace(',','.'));
  return text;
 }
 function makeSortable(table,key){
  if(!table)return;
  const headers=[...table.tHead.rows[0].cells];
  headers.forEach((header,column)=>{const text=header.textContent;header.setAttribute('aria-sort','none');header.innerHTML='<button class="project-sort" type="button" data-sort-column="'+column+'" title="Ordenar '+esc(text)+'"><span>'+esc(text)+'</span><span class="project-sort-arrow" aria-hidden="true">↕</span></button>';});
  function apply(){
   const state=tableSorts.get(key);if(!state||state.column>=headers.length)return;
   const body=table.tBodies[0],ordered=[...body.rows].map((row,index)=>({row,index,value:sortableValue(row.cells[state.column])}));
   ordered.sort((a,b)=>{if(a.value==null||b.value==null)return a.value===b.value?a.index-b.index:a.value==null?1:-1;const comparison=typeof a.value==='number'&&typeof b.value==='number'?a.value-b.value:collator.compare(String(a.value),String(b.value));return comparison*state.direction||a.index-b.index;});
   body.append(...ordered.map(item=>item.row));
   headers.forEach((header,index)=>{const selected=index===state.column;header.setAttribute('aria-sort',selected?(state.direction===1?'ascending':'descending'):'none');header.querySelector('.project-sort-arrow').textContent=selected?(state.direction===1?'▲':'▼'):'↕';});
  }
  table.tHead.onclick=event=>{const button=event.target.closest('[data-sort-column]');if(!button)return;const column=Number(button.dataset.sortColumn),previous=tableSorts.get(key);tableSorts.set(key,{column,direction:previous?.column===column?-previous.direction:-1});apply();};apply();
 }
 function render(){
  if(pending)return;
  const search=$('projectsSearch').value.trim().toLocaleLowerCase('pt-BR');
  const visible=rows.map((r,index)=>({...r,index})).filter(r=>[['projectsCompany','empresa'],['projectsUnit','unidade'],['projectsSituation','situacao'],['projectsStatus','status']].every(([id,k])=>accepts(id,r[k]))&&[['projectsYear',0],['projectsMonth',1],['projectsDay',2]].every(([id,part])=>accepts(id,iso(r.criacao).split('-')[part]||''))&&(!search||(r.projeto+' '+r.descricao).toLocaleLowerCase('pt-BR').includes(search)));
  drawCharts(visible);
  const totals=visible.reduce((sum,row)=>{sum[0]+=Math.round(Number(row.valor_previsto||0)*100);sum[1]+=Math.round(Number(row.valor_real||0)*100);return sum;},[0,0]);
  $('projectsTotals').hidden=false;$('projectsTotals').innerHTML=[['Valor previsto',totals[0]],['Valor real',totals[1]],['Diferença',totals[0]-totals[1]]].map(([label,cents])=>'<div><dt>'+label+'</dt><dd class="'+(cents<0?'project-over-budget':'')+'">'+money(cents/100)+'</dd></div>').join('');
  $('projectsState').textContent='';$('projectsState').hidden=true;
  const headers=['Empresa','Unidade','Projeto','Descrição do projeto','Criação','Previsão de encerramento','Data de encerramento','Situação do projeto','Prazo (dias)','Valor previsto','Valor real','Diferença','Status'];
  $('projectsTable').innerHTML=visible.length?'<table class="projects-table"><thead><tr>'+headers.map(h=>'<th scope="col">'+h+'</th>').join('')+'</tr></thead><tbody>'+visible.map(r=>'<tr><td>'+esc(entity(r,'empresa'))+'</td><td>'+esc(entity(r,'unidade'))+'</td><td><button type="button" class="project-link" data-project-row="'+r.index+'" aria-label="Detalhar projeto '+esc(r.projeto)+'">'+esc(r.projeto)+'</button></td><td><button type="button" class="project-link" data-project-row="'+r.index+'">'+esc(r.descricao)+'</button></td><td>'+day(r.criacao)+'</td><td>'+day(r.previsao_encerramento)+'</td><td>'+day(r.encerramento)+'</td><td>'+esc(r.situacao)+'</td><td class="'+(lead(r).includes('atraso')?'project-late':'')+'">'+esc(lead(r))+'</td><td>'+money(r.valor_previsto)+'</td><td>'+money(r.valor_real)+'</td><td class="'+(r.diferenca<0?'project-over-budget':'')+'">'+money(r.diferenca)+'</td><td><span class="project-status '+(r.status==='Atrasado'?'project-late':'')+'">'+esc(r.status)+'</span></td></tr>').join('')+'</tbody></table>':'<p class="projects-empty">Nenhum projeto encontrado para os filtros selecionados.</p>';
  makeSortable($('projectsTable').querySelector('table'),'projects');
 }
 function clear(){chartSelections.clear();for(const [id,f]of fields){f.selected=id==='projectsStatus'?new Set(['Atrasado','No prazo']):null;f.host.querySelector('.dre-search input').value='';}closeFilters();$('projectsSearch').value='';updateOptions();showList();history.replaceState(null,'',location.pathname+location.search);render();}
 function summary(data,row){
  const metadata=(data.secoes||[]).find(s=>s.titulo==='Informações do projeto');
  const lines=metadata?.linhas.map(line=>line[0]==='Situação'?[line[0],situation(line[1]),line[2]]:line)||[['Projeto',row.projeto,row.descricao],['Empresa',row.empresa,''],['Unidade',row.unidade,''],['Situação',row.situacao,''],['Valor previsto',money(row.valor_previsto),''],['Valor real',money(row.valor_real),'']];
  const groups=metadata?[lines.slice(0,9),lines.slice(9,17),lines.slice(17)]:[lines];
  return '<div class="project-report-summary">'+groups.map(group=>'<dl>'+group.map(([label,value,description])=>'<div><dt>'+esc(label)+'</dt><dd><span>'+esc(value||'—')+'</span>'+(description&&description!=='-'?'<span>'+esc(description)+'</span>':'')+'</dd></div>').join('')+'</dl>').join('')+'</div><p class="project-report-result"><span>Status: <strong class="'+(row.status==='Atrasado'?'project-late':'')+'">'+esc(row.status)+'</strong></span><span>Prazo: <strong>'+esc(lead(row))+'</strong></span><span>Diferença: <strong class="'+(row.diferenca<0?'project-over-budget':'')+'">'+money(row.diferenca)+'</strong></span></p>';
 }
 function financialSummary(data){
  const section=(data.secoes||[]).find(s=>s.titulo==='Resumo financeiro');if(!section)return '';
  return '<footer class="project-financial-footer"><h3>Resumo financeiro</h3><dl>'+section.linhas.map(([label,value])=>'<div><dt>'+esc(label)+'</dt><dd>'+esc(value)+'</dd></div>').join('')+'</dl></footer>';
 }
 async function detail(row,navigate=true){
  const key=[row.empresa,row.unidade,row.projeto].join('/'),request=++detailGeneration;selectedKey=key;if(navigate)history.pushState(null,'','#projeto='+key);for(const node of [$('projectsCharts'),$('projectsContent').querySelector('.projects-heading'),$('projectsState'),$('projectsTable')])node.hidden=true;$('projectTitle').textContent=row.projeto+' · '+row.descricao;$('projectSubtitle').textContent='Empresa '+entity(row,'empresa')+' · Unidade '+entity(row,'unidade');closeFilters();$('projectBody').textContent='Consultando o projeto...';$('projectDetail').hidden=false;$('projectBody').scrollTop=0;$('projectDetail').dataset.key=key;
  try{
   const data=await SuprimentosApi.get('projetos/detalhe',{empresa:row.empresa,unidade:row.unidade,projeto:row.projeto});if(request!==detailGeneration||!active||selectedKey!==key)return;
   $('projectBody').innerHTML=summary(data,row)+(data.secoes||[]).filter(section=>section.titulo!=='Informações do projeto'&&section.titulo!=='Resumo financeiro').map(section=>'<section class="project-section"><h3>'+esc(section.titulo.startsWith('Nr. AP')?'Movimentos do projeto':section.titulo.startsWith('OC ·')?'Ordens de compra':section.titulo)+'</h3><div class="projects-scroll"><table class="projects-table"><thead><tr>'+section.colunas.map(h=>'<th scope="col">'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+section.linhas.map(line=>'<tr>'+line.map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div></section>').join('')+financialSummary(data)+'<p class="project-source-note">Valor real e diferença seguem o cabeçalho do projeto no Agrosys. O resumo financeiro mantém os valores originais do relatório.</p>'+(!data.secoes?.length?'<p>O relatório não informa movimentos ou itens para este projeto.</p>':'');
   $('projectBody').querySelectorAll('.project-section table').forEach((table,index)=>makeSortable(table,'detail:'+index+':'+[...table.tHead.rows[0].cells].map(cell=>cell.textContent).join('|')));
  }catch(e){if(request===detailGeneration&&active)$('projectBody').textContent=e.message;}
 }
 async function load(){
  mount();active=true;$('projectsFilters').hidden=false;document.querySelector('.executive-filters').classList.add('projects-active');const id=++generation;controller?.abort();controller=new AbortController();$('projectsContent').hidden=false;$('projectsState').hidden=false;$('projectsState').textContent='Consultando os projetos...';
  $('error').hidden=true;$('notice').hidden=true;$('context').textContent='';$('loading').hidden=true;
  try{const data=await SuprimentosApi.get('projetos',{},controller.signal);if(id!==generation||!active)return;if(data.em_processamento){pending=true;rows=[];chartRows=[];$('projectsCharts').hidden=true;$('projectsTotals').hidden=true;$('projectsState').textContent=data.mensagem;$('projectsTable').innerHTML='<p class="projects-empty">Os dados aparecerão automaticamente quando a coleta terminar.</p>';$('updated').textContent='—';return;}pending=false;rows=data.projetos.map(r=>({...r,situacao:situation(r.situacao),encerramento:iso(r.encerramento)||iso((String(r.situacao).match(/\d{2}\/\d{2}\/\d{4}/)||[])[0])}));period=data.periodo||{};updateOptions();render();if(selectedKey){const selected=rows.find(r=>[r.empresa,r.unidade,r.projeto].join('/')===selectedKey);if(selected)detail(selected,false);else showList();}else route();$('updated').textContent=data.atualizado_em?new Date(data.atualizado_em).toLocaleString('pt-BR',{timeZone:'America/Sao_Paulo'}):'—';}
  catch(e){if(e.name!=='AbortError'&&id===generation){rows=[];chartRows=[];$('projectsCharts').hidden=true;$('projectsTotals').hidden=true;$('projectsTable').replaceChildren();$('projectsState').hidden=false;$('projectsState').textContent=e.message;}}
 }
 function hide(){active=false;generation++;controller?.abort();if($('projectsFilters'))$('projectsFilters').hidden=true;document.querySelector('.executive-filters').classList.remove('projects-active');detailGeneration++;selectedKey='';if($('projectDetail'))$('projectDetail').hidden=true;if(location.hash.startsWith('#projeto='))history.replaceState(null,'',location.pathname+location.search);}
 return{load,hide,clear};
})();
