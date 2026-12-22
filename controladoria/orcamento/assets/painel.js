(() => {
'use strict';
const $=id=>document.getElementById(id),money=v=>v==null?'Sem dados':new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL',maximumFractionDigits:2}).format(v),pct=v=>v==null?'—':new Intl.NumberFormat('pt-BR',{maximumFractionDigits:2,minimumFractionDigits:2}).format(v)+'%',esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const month=s=>s?new Intl.DateTimeFormat('pt-BR',{month:'short',year:'2-digit',timeZone:'UTC'}).format(new Date(s+'T12:00:00Z')).replace('.',''):'—',fullMonth=s=>s?new Intl.DateTimeFormat('pt-BR',{month:'long',year:'numeric',timeZone:'UTC'}).format(new Date(s+'T12:00:00Z')):'—';
const nowParts=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Sao_Paulo',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()),part=n=>nowParts.find(x=>x.type===n).value,today=part('year')+'-'+part('month')+'-'+part('day');
$('reference').value=today.slice(0,7);$('reference').max=today.slice(0,7);
if(window.self!==window.top)document.body.classList.add('embedded');
let view='orcamento',incomeData=null,incomeController,incomeGeneration=0;const incomeCache=new Map(),incomeCompanies=['salome','beira-rio','brasilia','aas','grupo'],incomeNames={'salome':'Granja Salomé','beira-rio':'Beira Rio','brasilia':'Granja Brasília','aas':'AAS','grupo':'Grupo Brasília'},visibleCompanies=new Set(incomeCompanies);
let company='grupo',account='200',selectedMonth=null,data=null,controller,generation=0;const cache=new Map();
const charts=[echarts.init($('revenueChart')),echarts.init($('accountChart'))];
function compact(v){const a=Math.abs(v);return new Intl.NumberFormat('pt-BR',{maximumFractionDigits:1}).format(v/(a>=1e9?1e9:a>=1e6?1e6:a>=1000?1000:1))+(a>=1e9?' bi':a>=1e6?' mi':a>=1000?' mil':'');}
function axisExtent(values){const numbers=values.filter(v=>v!=null&&Number.isFinite(v));if(!numbers.length)return {min:0,max:1};const lo=Math.min(...numbers),hi=Math.max(...numbers),pad=Math.max(Math.abs(lo),Math.abs(hi),hi-lo,1)*.22;return {min:lo<0?lo-pad:0,max:hi>0?hi+pad:lo<0?0:1};}
function dataLabel(format,color,position='top'){return {show:true,position,distance:5,fontSize:9,fontWeight:500,color,backgroundColor:theme().bg,borderRadius:2,padding:[1,2],formatter:p=>p.value==null?'':format(p.value)};}
function theme(){const dark=document.documentElement.dataset.theme==='dark';return {text:dark?'#e8e1e4':'#51484b',grid:dark?'#4e4447':'#e7e0dc',bg:dark?'#292526':'#fff'};}
function baseOption(){const t=theme();return {animation:false,textStyle:{fontFamily:'Geist,Arial,sans-serif',fontSize:11,color:t.text},color:['#7a1726','#c79a31'],grid:{top:40,left:68,right:28,bottom:34},legend:{top:5,textStyle:{color:t.text,fontSize:11}},tooltip:{trigger:'axis',confine:true,backgroundColor:t.bg,textStyle:{color:t.text,fontSize:12}},xAxis:{type:'category',data:data.mensal.map(x=>month(x.mes)),axisLabel:{interval:0,color:t.text,fontSize:10},axisLine:{lineStyle:{color:t.grid}},axisTick:{show:false}},yAxis:{type:'value',splitNumber:3,axisLabel:{formatter:compact,color:t.text,hideOverlap:true},splitLine:{lineStyle:{color:t.grid}}}};}
function drawRevenue(){
const codes=['300','400','7000','7500','7700','8000','8500','9000'], names={'300':'CUSTO PROD/SERV VENDIDO','400':'DESPESAS OPERACIONAIS'},opt=baseOption(),t=theme();
// Inverter a orientação contábil mantém despesas acima de zero e receitas compensatórias abaixo.
const value=(x,c)=>x.valores[c]==null?null:-x.valores[c], totals=data.mensal.map(x=>codes.reduce((n,c)=>n+(value(x,c)||0),0));
const el=$('revenueChart'),scroll=el.parentElement,n=data.mensal.length,availableWidth=scroll.clientWidth||el.clientWidth||1100,narrow=availableWidth/Math.max(n,1)<90;
const fittedHeight=scroll.clientHeight||280,minLabelHeight=15;
el.style.minWidth=Math.max(620,n*78+96)+'px';el.style.height='100%';
scroll.style.overflowX='auto';charts[0].resize();
const width=el.clientWidth||availableWidth;
const namesDre={'200':'RECEITA OPERACIONAL LIQUIDA','300':'CUSTO PROD/SERV VENDIDO','400':'DESPESAS OPERACIONAIS','7000':'DEPRECIACAO','7500':'DESPESAS/RECEITAS FINANCEIRAS','7700':'OUTRAS RECEITAS E DESPESAS','8000':'IMPOSTOS DIVERSOS','8500':'PARTICIPACAO','9000':'INVESTIMENTO'};
const accountLabel=c=>c+' - '+namesDre[c],revenueName=accountLabel('200');
const groups=codes.map(c=>({name:accountLabel(c),codes:[c]}));
const segment=(x,g)=>{const values=g.codes.map(c=>value(x,c));return values.every(v=>v==null)?null:values.reduce((n,v)=>n+(g.sign?(g.sign>0?Math.max(0,v||0):Math.min(0,v||0)):(v||0)),0);};
opt.color=['#168cff','#ac263d','#bc7934','#967a30','#75609e','#327f79','#a6547a','#63758b','#47664e','#888b91'];opt.legend={...opt.legend,type:'scroll',itemWidth:10,itemHeight:8,itemGap:7,textStyle:{color:t.text,fontSize:9},data:[revenueName,...groups.map(g=>g.name)]};opt.grid.top=34;opt.grid.bottom=28;
// Keep the original amounts for labels/tooltip. A minimum visual height is
// allocated to small non-zero segments, preserving each stack's total when possible.
const positives=data.mensal.map(x=>groups.reduce((sum,g)=>sum+Math.max(0,segment(x,g)||0),0));
const revenues=data.mensal.map(x=>x.valores['200']);
const receiptTotals=data.mensal.map((x,i)=>Math.max(0,revenues[i]||0)+groups.reduce((sum,g)=>sum+Math.max(0,-segment(x,g)||0),0));
const top=Math.max(1,...positives,...receiptTotals),bottom=Math.min(0,...revenues.map(v=>v||0));
const span=top-bottom,plotHeight=fittedHeight-opt.grid.top-opt.grid.bottom;
const extent={min:bottom<0?bottom-span*.08:0,max:top+span*.08};
const maxCount=Math.max(1,...data.mensal.flatMap(x=>[groups.filter(g=>segment(x,g)>0).length,1+groups.filter(g=>segment(x,g)<0).length]));
const labelHeight=Math.min(minLabelHeight,Math.max(10,Math.floor((plotHeight-8)/(maxCount+1))));
let minimum=(extent.max-extent.min)*labelHeight/Math.max(plotHeight,1);
let adjusted=false;
function fitSide(values,sign){
 const active=values.map((v,i)=>({i,v:sign*v})).filter(x=>x.v>0);
 const result=values.map(()=>0);
 if(!active.length)return result;
 const total=active.reduce((sum,x)=>sum+x.v,0);
 let remaining=Math.max(total,active.length*minimum),pending=active.slice();
 while(pending.length){
  const mass=pending.reduce((sum,x)=>sum+x.v,0);
  const small=pending.filter(x=>remaining*x.v/mass<minimum);
  if(!small.length){pending.forEach(x=>result[x.i]=sign*remaining*x.v/mass);break;}
  small.forEach(x=>{result[x.i]=sign*minimum;remaining-=minimum;});
  pending=pending.filter(x=>!small.includes(x));
 }
 return result;
}
const buildFitted=()=>data.mensal.map((x,i)=>{
 const actual=groups.map(g=>segment(x,g));
 const costs=fitSide(actual,1);
 const incomeActual=[revenues[i],...actual.map(v=>v==null?null:-v)];
 const income=fitSide(incomeActual,1),negativeIncome=fitSide([revenues[i]],-1);
 const point=(visual,real)=>{if(real!=null&&Math.abs(visual-real)>.01)adjusted=true;return {value:real==null?null:visual,realValue:real};};
 return {revenue:point(income[0]+negativeIncome[0],revenues[i]),credits:actual.map((v,j)=>point(income[j+1],v<0?-v:null)),costs:actual.map((v,j)=>point(costs[j],v>0?-v:null))};
});
let fitted,visualHigh,visualLow;
for(let k=0;k<16;k++){
 fitted=buildFitted();
 visualHigh=Math.max(top,...fitted.flatMap(row=>[Math.max(0,row.revenue.value||0)+row.credits.reduce((sum,p)=>sum+(p.value||0),0),row.costs.reduce((sum,p)=>sum+(p.value||0),0)]));
 visualLow=Math.min(bottom,...fitted.map(row=>row.revenue.value||0));
 const next=(Math.max(extent.max,visualHigh)-Math.min(extent.min,visualLow))*labelHeight/Math.max(plotHeight,1);if(next<=minimum*1.001)break;minimum=next;
}
Object.assign(opt.yAxis,{min:Math.min(extent.min,visualLow),max:Math.max(extent.max,visualHigh)});
const categoryWidth=(width-opt.grid.left-opt.grid.right)/Math.max(n,1),barWidth=Math.max(31,Math.min(54,Math.floor(categoryWidth*.37)));
const insideLabel=sign=>({show:true,position:'inside',color:'#fff',fontSize:Math.min(labelHeight-2,barWidth<32?6.5:barWidth<38?7.5:9),fontWeight:600,formatter:p=>p.data.realValue==null||p.data.realValue===0?'':compact(sign*p.data.realValue)});
const common={type:'bar',barWidth,barGap:'0%',barCategoryGap:'26%',label:insideLabel(1),labelLayout:{hideOverlap:false}};
opt.series=[{...common,name:revenueName,stack:'receitas',data:fitted.map(row=>row.revenue),itemStyle:{color:opt.color[0]}},
 ...groups.flatMap((g,j)=>[
 {...common,name:g.name,stack:'receitas',data:fitted.map(row=>row.credits[j]),itemStyle:{color:opt.color[j+1]}},
 {...common,name:g.name,stack:'custos',data:fitted.map(row=>row.costs[j]),itemStyle:{color:opt.color[j+1]}}
 ])];
const unit=el.closest('.revenue-panel').querySelector('.chart-unit');
unit.textContent=adjusted?'Valores reais · Segmentos pequenos ampliados visualmente':'Valores realizados · R$';
unit.title=adjusted?'A altura de segmentos pequenos é ajustada para acomodar seus rótulos. Os valores financeiros reais estão nos rótulos e no tooltip.':'';
opt.tooltip.formatter=items=>{const i=items[0].dataIndex,x=data.mensal[i];return '<b>'+esc(fullMonth(x.mes))+'</b><br><b>Receita líquida: '+esc(money(x.valores['200']))+'</b><br>'+codes.map(c=>esc(accountLabel(c))+': '+esc(money(x.valores[c]))).join('<br>')+'<br><b>Total de custo / despesas: '+esc(money(-totals[i]))+'</b><br>Valores positivos na barra de receita; negativos na barra de custos.';};
opt.series.forEach(series=>{series.cursor='pointer';series.itemStyle={...series.itemStyle,opacity:1};series.data=series.data.map((p,i)=>({...p,itemStyle:{opacity:!selectedMonth||data.mensal[i].mes===selectedMonth?1:.35}}));});charts[0].setOption(opt,true);
$('revenueLabelDetails')?.remove();

}
function accountColor(code,value){if(value==null)return '#64748b';if(code==='200')return '#168cff';if(['300','400'].includes(code))return '#d62839';return value<0?'#d62839':value>0?'#168cff':'#64748b';}
function drawAccount(){if(!data)return;const available=data.mensal.filter(x=>x.disponivel&&(!selectedMonth||x.mes===selectedMonth)),total=available.length?available.reduce((sum,x)=>sum+x.valores[account],0):null,revenue=available.reduce((sum,x)=>sum+x.valores['200'],0),percent=revenue?(['300','400'].includes(account)?Math.abs(total):total)/Math.abs(revenue)*100:null;
$('accountName').textContent=account+' · '+data.contas[account];$('accountTotal').textContent=money(total);$('accountTotal').style.color=accountColor(account,total);$('accountPercent').style.color=accountColor(account,percent);$('accountPercent').textContent=pct(percent);$('accountPeriod').textContent=selectedMonth?fullMonth(selectedMonth)+' · Mês selecionado no gráfico':(data.mensal.length?month(data.mensal[0].mes)+' a '+month(data.mensal.at(-1).mes):'Sem dados no período')+' · '+available.length+' de '+data.mensal.length+' meses com dados';$('clearMonth').hidden=!selectedMonth;$('accountHeading').textContent=data.contas[account]+' (R$)';
document.querySelectorAll('[data-account]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.account===account)));
const option=baseOption(),t=theme();option.grid.right=78;Object.assign(option.yAxis,axisExtent(data.mensal.map(x=>x.valores[account])));option.legend.data=['Realizado','Participação na receita líquida'];option.yAxis=[option.yAxis,{type:'value',...axisExtent(data.mensal.map(x=>x.percentuais[account])),splitNumber:3,axisLabel:{formatter:v=>compact(v)+'%',color:t.text,hideOverlap:true},splitLine:{show:false}}];// Escalas independentes na mesma área, ajustadas aos valores reais de cada série.
option.grid={top:48,left:68,right:78,bottom:30};
option.yAxis[1].position='right';option.yAxis[1].axisLabel.showMinLabel=false;option.yAxis[1].axisLabel.showMaxLabel=false;
option.color=[accountColor(account,total),'#25836a'];option.series=[{name:'Realizado',type:'bar',barMaxWidth:42,label:dataLabel(compact,document.documentElement.dataset.theme==='dark'?'#f3b3c0':'#7a1726'),labelLayout:{hideOverlap:true},data:data.mensal.map(x=>x.valores[account])},{name:'Participação na receita líquida',type:'line',yAxisIndex:1,symbolSize:6,connectNulls:false,label:dataLabel(v=>new Intl.NumberFormat('pt-BR',{maximumFractionDigits:1}).format(v)+'%',document.documentElement.dataset.theme==='dark'?'#8ad3bd':'#20745c','bottom'),labelLayout:{hideOverlap:true},data:data.mensal.map(x=>x.percentuais[account])}];option.series.forEach(series=>{series.label.fontSize=10;series.label.distance=7;series.labelLayout={hideOverlap:false};});const realizedLabelRects=new Map();
option.series[0].labelLayout=p=>{realizedLabelRects.set(p.dataIndex,{...p.labelRect});return {hideOverlap:false};};
option.series[1].labelLayout=p=>{const value=realizedLabelRects.get(p.dataIndex),r=p.labelRect;if(!value)return {hideOverlap:false};const gap=8,overlaps=r.x<value.x+value.width+gap&&r.x+r.width>value.x-gap&&r.y<value.y+value.height+gap&&r.y+r.height>value.y-gap;if(!overlaps)return {hideOverlap:false};let y=value.y-r.height-gap;if(y<option.grid.top)y=value.y+value.height+gap;y=Math.max(option.grid.top,Math.min(y,charts[1].getHeight()-option.grid.bottom-r.height));return {x:r.x,y,align:'left',verticalAlign:'top',hideOverlap:false};};
option.series[0].label.position='inside';option.series[0].label.color='#fff';option.series[0].label.backgroundColor=accountColor(account,total);option.series[0].data=data.mensal.map(x=>({value:x.valores[account],itemStyle:{color:accountColor(account,x.valores[account])},label:{backgroundColor:accountColor(account,x.valores[account])}}));option.series[0].label.fontWeight=600;option.series[1].label.position='top';option.series[1].z=5;option.axisPointer={link:[{xAxisIndex:'all'}]};option.tooltip.formatter=items=>items.map((p,i)=>(i===0?'<b>'+esc(fullMonth(data.mensal[p.dataIndex].mes))+'</b><br>':'')+esc(p.seriesName)+': '+esc(p.seriesIndex===0?money(p.value):pct(p.value))).join('<br>');if(selectedMonth){const index=data.mensal.findIndex(x=>x.mes===selectedMonth);option.series.forEach(series=>{series.symbolSize=(_,p)=>p.dataIndex===index?10:5;});option.series[0].markLine={silent:true,symbol:'none',label:{show:false},lineStyle:{color:t.text,type:'dashed',opacity:.35},data:[{xAxis:index}]};}charts[1].setOption(option,true);
// A linha pode cruzar a barra, mas nunca deve ser desenhada sobre seus números.
charts[1].getModel().getSeriesByIndex(0).getData().eachItemGraphicEl(el=>{const label=el.getTextContent();if(label)label.attr({zlevel:1,z:20,z2:20});});
$('monthly').innerHTML=data.mensal.map(x=>'<tr><td>'+esc(fullMonth(x.mes))+'</td><td>'+esc(money(x.valores['200']))+'</td><td>'+esc(money(x.valores[account]))+'</td><td>'+esc(pct(x.percentuais[account]))+'</td></tr>').join('');}
function render(value){if(data&&(data.empresa!==value.empresa||data.referencia!==value.referencia))selectedMonth=null;data={...value,mensal:value.mensal.filter(x=>x.disponivel&&Object.values(x.valores).some(v=>v!=null))};if(selectedMonth&&!data.mensal.some(x=>x.mes===selectedMonth))selectedMonth=null;$('content').hidden=false;const a={...data.acumulados,mes_anterior_ano_anterior:data.acumulados.mes_atual_ano_anterior||data.acumulados.mes_anterior_ano_anterior};$('annual').textContent=money(a.ano.valores['200']);$('annualCost').textContent=money(a.ano.valores['300']==null?null:Math.abs(a.ano.valores['300']));$('annualPeriod').textContent='Janeiro a '+fullMonth(a.mes_atual.mes)+' · '+a.ano.meses_disponiveis+' de '+a.ano.meses_esperados+' meses com dados';
for(const [id,key] of [['current','mes_atual'],['previous','mes_anterior'],['lastYear','mes_anterior_ano_anterior']]){$(id).textContent=money(a[key].valores['200']);$(id+'Cost').textContent=money(a[key].valores['300']==null?null:Math.abs(a[key].valores['300']));$(id+'Title').textContent=fullMonth(a[key].mes);$(id).closest('.kpi').hidden=!a[key].disponivel;}
$('context').textContent=data.empresa_nome+' · '+data.quantidade_areas+' áreas com dados · Referência: '+fullMonth(data.referencia.slice(0,7)+'-01')+(data.dados_ate?' · Dados do mês até '+data.dados_ate.split('-').reverse().join('/'):'');$('updated').textContent=data.atualizado_em?new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',dateStyle:'short',timeStyle:'medium'}).format(new Date(data.atualizado_em)):'—';
$('chartPeriod').textContent=(data.mensal.length?month(data.mensal[0].mes)+' a '+month(data.mensal.at(-1).mes):'Sem dados no período')+' · Clique em uma barra para analisar o mês';
const warnings=[];if(data.aviso)warnings.push(data.aviso);if(data.meses_ausentes_ano.length)warnings.push('Acumulado anual indisponível: faltam '+data.meses_ausentes_ano.map(fullMonth).join(', ')+'.');$('notice').hidden=!warnings.length;$('notice').textContent=warnings.join(' ');
$('mapping').innerHTML=Object.entries(data.vinculos||{}).map(([key,areas])=>'<div class="map-item"><b>'+esc(data.empresas[key])+':</b> '+areas.map(esc).join(', ')+'</div>').join('');
requestAnimationFrame(()=>{charts.forEach(c=>c.resize());drawRevenue();drawAccount();});}
async function load(force=false){if(view==='roce')return RoceFinanceiro.load();if(view==='endividamento')return DebtFinanceiro.load();if(view==='ncg')return NcgFinanceiro.load();if(view==='projetos'){return ProjetosFinanceiro.load();}if(['fluxo','endividamento','projetos','giro','ncg','roce'].includes(view)){$(view==='fluxo'?'cashFlowContent':view==='projetos'?'projectsContent':view==='giro'?'stockTurnoverContent':view==='ncg'?'ncgContent':view==='roce'?'roceContent':'debtContent').hidden=false;$('error').hidden=true;$('notice').hidden=true;$('context').textContent='';$('loading').hidden=true;return;}if(view==='rendimento')return loadIncome(force);
const id=++generation;controller?.abort();controller=new AbortController();const signal=controller.signal;$('error').hidden=true;$('loading').hidden=false;
try{await DreFilters.ready();if(id!==generation||view!=='orcamento')return;const params={empresa:company,...DreFilters.params()};let token='';try{token=sessionStorage.getItem(SUPRIMENTOS_CONFIG.sessionKey)||'';}catch(_){}const key=token+'|'+JSON.stringify(params);let result=cache.get(key);if(force||!result||Date.now()-result.at>60000){const payload=await SuprimentosApi.get('painel',params,signal);result={at:Date.now(),payload};cache.set(key,result);}if(id!==generation||view!=='orcamento')return;if(result.payload.configuracao_pendente)throw new Error(result.payload.aviso);render(result.payload);}
catch(e){if(e.name==='AbortError'||id!==generation)return;$('error').hidden=false;$('error').textContent=e.message;if(e.status===401||e.status===403){data=null;cache.clear();$('content').hidden=true;$('context').textContent='Acesso exclusivo aos administradores e diretores.';charts.forEach(c=>c.clear());}else if(data)$('error').textContent+=' A última consulta confirmada permanece visível.';}
finally{if(id===generation)$('loading').hidden=true;}}
function drawIncome(){if(!incomeData)return;
const annual=incomeData.agrupamento==='anual',periodLabel=p=>annual?String(p.ano||p.referencia.slice(0,4)):fullMonth(p.referencia);$('incomeContent').querySelector('h2').textContent=annual?'DRE Gerencial · Acumulado anual':'DRE Gerencial';
const keys=incomeCompanies.filter(k=>visibleCompanies.has(k)),periods=(incomeData.periodos||[incomeData]).filter(p=>annual||p.contas.some(r=>keys.some(k=>r.empresas[k]?.valor!=null&&r.empresas[k].valor!==0))),num=v=>v==null?'—':new Intl.NumberFormat('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2}).format(v),dateLabel=v=>v?v.split('-').reverse().join('/'):'Sem dados';
$('context').textContent='DRE Gerencial · '+(annual?'Acumulado anual · ':'')+(periods.length?periods.map(periodLabel).join(' · '):'Sem dados para a seleção.');
$('incomePeriod').textContent=periods.map(periodLabel).join(' · ')+' · '+incomeData.quantidade_areas+' áreas com dados';
$('incomeTable').style.minWidth=Math.max(700,280+keys.length*190*periods.length)+'px';
$('incomeColumns').innerHTML='<col style="width:280px">'+periods.map(()=>keys.map(()=>'<col style="width:112px"><col style="width:78px">').join('')).join('');
const block=n=>n%2?'month-beige':'month-white';
$('incomeHead').innerHTML='<tr><th rowspan="3" class="account-cell">Conta / Descrição</th>'+periods.map((p,n)=>'<th colspan="'+Math.max(1,keys.length*2)+'" class="dre-reference month-start '+block(n)+'"><span class="dre-month-title">'+esc(periodLabel(p))+'</span><span class="dre-month-date">'+(annual?esc(p.quantidade_meses+' de '+p.meses_esperados+' meses')+' · ':'')+'Referência: '+esc(dateLabel(p.dados_ate))+'</span></th>').join('')+'</tr><tr>'+periods.map((p,n)=>keys.map((k,i)=>'<th colspan="2" class="company-start '+block(n)+' '+(i===0?'month-start':'')+'">'+esc(incomeNames[k])+'</th>').join('')).join('')+'</tr><tr>'+periods.map((p,n)=>keys.map((k,i)=>'<th class="company-start '+block(n)+' '+(i===0?'month-start':'')+'">Realizado (R$)</th><th class="'+block(n)+'">%</th>').join('')).join('')+'</tr>';
const accounts=new Map();periods.forEach(p=>p.contas.forEach(r=>{if(!accounts.has(r.conta))accounts.set(r.conta,r);}));
const levels=DreFilters.levels(),order=incomeData.ordem_contas||[...accounts.keys()];
const display=[...accounts.values()].filter(r=>(!levels.length||levels.includes(r.grau))&&periods.some(p=>p.contas.some(x=>x.conta===r.conta&&keys.some(k=>x.empresas[k]?.valor!=null&&x.empresas[k].valor!==0)))).sort((a,b)=>order.indexOf(a.conta)-order.indexOf(b.conta));
$('incomeRows').innerHTML=keys.length?display.map(r=>'<tr data-grau="'+r.grau+'" class="'+(r.totalizador?'dre-total':'')+'"><td class="account-cell"><span class="dre-code">'+esc(r.conta)+'</span> '+esc(r.descricao)+'</td>'+periods.map((p,n)=>{const record=p.contas.find(x=>x.conta===r.conta);return keys.map((k,i)=>{const c=record?.empresas[k]||{};return '<td class="company-start '+block(n)+' '+(i===0?'month-start ':'')+(c.valor<0?'negative':'')+'">'+esc(num(c.valor))+'</td><td class="'+block(n)+' '+(c.percentual<0?'negative':'')+'">'+esc(pct(c.percentual))+'</td>';}).join('');}).join('')+'</tr>').join('')||'<tr><td colspan="'+(1+keys.length*2*periods.length)+'">Sem dados para a seleção.</td></tr>':'<tr><td>Selecione ao menos uma empresa no filtro acima.</td></tr>';
$('companySelection').textContent=keys.length===incomeCompanies.length?'Todas':keys.length+' selecionada(s)';$('allCompanies').checked=keys.length===incomeCompanies.length;$('allCompanies').indeterminate=keys.length>0&&keys.length<incomeCompanies.length;
}
DreFilters.init({today,companies:incomeCompanies.map(value=>({value,label:incomeNames[value]})),onPeriodChange:()=>load(),onLevelsChange:()=>drawIncome(),onCompaniesChange:keys=>{if(view==='orcamento'){company='grupo';document.querySelectorAll('[data-company]').forEach(x=>x.setAttribute('aria-pressed',String(x.dataset.company==='grupo')));}visibleCompanies.clear();keys.forEach(k=>visibleCompanies.add(k));drawIncome();}});
async function loadIncome(force=false){const id=++incomeGeneration;incomeController?.abort();incomeController=new AbortController();$('error').hidden=true;$('loading').hidden=false;const reference=$('reference').value;try{if(!/^\d{4}-\d{2}$/.test(reference)||reference>today.slice(0,7))throw new Error('Selecione um mês válido, até o mês atual.');let token='';try{token=sessionStorage.getItem(SUPRIMENTOS_CONFIG.sessionKey)||'';}catch(_){}await DreFilters.ready();const params=DreFilters.params();const key=token+'|'+JSON.stringify(params);let result=incomeCache.get(key);if(force||!result||Date.now()-result.at>60000){result={at:Date.now(),payload:await SuprimentosApi.get('rendimento',params,incomeController.signal)};incomeCache.set(key,result);}if(id!==incomeGeneration||view!=='rendimento')return;incomeData=result.payload;drawIncome();$('incomeContent').hidden=false;$('notice').hidden=true;$('updated').textContent=incomeData.atualizado_em?new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',dateStyle:'short',timeStyle:'medium'}).format(new Date(incomeData.atualizado_em)):'—';}catch(e){if(e.name==='AbortError'||id!==incomeGeneration)return;$('error').textContent=e.message;$('error').hidden=false;if(e.status===401||e.status===403){incomeData=null;incomeCache.clear();$('incomeContent').hidden=true;}}finally{if(id===incomeGeneration&&view==='rendimento')$('loading').hidden=true;}}
$('companyChecks').innerHTML=incomeCompanies.map(k=>'<label><input type="checkbox" data-income-company="'+k+'" checked>'+esc(incomeNames[k])+'</label>').join('');
$('companyChecks').onchange=e=>{const k=e.target.dataset.incomeCompany;if(!k)return;e.target.checked?visibleCompanies.add(k):visibleCompanies.delete(k);drawIncome();};$('allCompanies').onchange=e=>{visibleCompanies.clear();if(e.target.checked)incomeCompanies.forEach(k=>visibleCompanies.add(k));document.querySelectorAll('[data-income-company]').forEach(el=>el.checked=e.target.checked);drawIncome();};
$('views').onclick=e=>{const b=e.target.closest('[data-view]');if(!b||view===b.dataset.view)return;view=b.dataset.view;NcgFinanceiro.hide();RoceFinanceiro.hide();DebtFinanceiro.hide();ProjetosFinanceiro.hide();controller?.abort();generation++;incomeController?.abort();incomeGeneration++;document.querySelectorAll('[data-view]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));$('content').hidden=true;$('incomeContent').hidden=true;$('cashFlowContent').hidden=true;$('debtContent').hidden=true;$('projectsContent').hidden=true;$('stockTurnoverContent').hidden=true;$('ncgContent').hidden=true;$('roceContent').hidden=true;$('companyButtons').hidden=view!=='orcamento';$('companyFilter').hidden=true;if(!['fluxo','endividamento','projetos','giro','ncg','roce'].includes(view))DreFilters.setView(view);$('dreFilters').hidden=['fluxo','endividamento','projetos','giro','ncg','roce'].includes(view);$('executiveReference').hidden=true;$('refresh').hidden=['fluxo','giro','roce'].includes(view);$('dreClear').hidden=['fluxo','giro','roce'].includes(view);$('companyFilter').open=false;load();};
document.addEventListener('click',e=>{if(!$('companyFilter').contains(e.target))$('companyFilter').open=false;});
$('companies').onclick=e=>{const b=e.target.closest('[data-company]');if(!b)return;company=b.dataset.company;document.querySelectorAll('[data-company]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));load();};$('accounts').onclick=e=>{const b=e.target.closest('[data-account]');if(!b)return;account=b.dataset.account;drawAccount();drawRevenue();};$('reference').onchange=()=>load();$('refresh').onclick=()=>load(true);
charts[0].on('click',p=>{if(p.componentType!=='series'||!data)return;const point=data.mensal[p.dataIndex];if(!point?.disponivel)return;selectedMonth=point.mes;account=charts[0].getOption().series[p.seriesIndex]?.stack==='receitas'?'200':'300';drawRevenue();drawAccount();});$('clearMonth').onclick=()=>{selectedMonth=null;drawRevenue();drawAccount();};
function menu(open){$('navigation').hidden=!open;$('menuOverlay').hidden=!open;document.body.classList.toggle('navigation-open',open);$('openMenu').setAttribute('aria-expanded',String(open));$(open?'closeMenu':'openMenu').focus();}$('openMenu').onclick=()=>menu(true);$('closeMenu').onclick=()=>menu(false);$('menuOverlay').onclick=()=>menu(false);$('menuHelp').onclick=e=>{e.preventDefault();menu(false);$('help').showModal();};$('openHelp').onclick=()=>$('help').showModal();$('openMonthly').onclick=()=>$('monthlyDialog').showModal();document.querySelectorAll('[data-close]').forEach(b=>b.onclick=()=>$(b.dataset.close).close());document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('navigation').hidden)menu(false);});new ResizeObserver(()=>{charts.forEach(c=>c.resize());if(data){drawRevenue();drawAccount();}}).observe($('content'));document.addEventListener('dashboard:theme-changed',()=>{if(data){drawRevenue();drawAccount();}});load();
})();
