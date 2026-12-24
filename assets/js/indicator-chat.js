"use strict";
window.IndicatorChat=(()=>{
 let root,getUser,preview,log,field,toggle,panel;
 const allowed=()=>{const u=getUser?.();return u?.role==='admin'&&String(u.email||'').trim().toLowerCase()==='admin@granjabrasilia.com.br'&&!preview?.();};
 const clean=s=>String(s||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
 const visible=el=>!!(el.getClientRects().length)&&getComputedStyle(el).visibility!=='hidden';
 function message(text,who='assistant'){
  const item=document.createElement('div');item.className='ic-message ic-'+who;item.textContent=text;log.append(item);
  while(log.children.length>40)log.firstElementChild.remove();log.scrollTop=log.scrollHeight;
 }
 function context(){
  const frame=document.getElementById('reportIframe');let doc=document;
  if(frame&&visible(frame)){
   try{doc=frame.contentDocument;if(!doc?.body)return {error:'Este relatório não permite consultar os dados pela janela do portal. Abra um relatório HTML do portal para testar.'};}
   catch{return {error:'Não consigo ler este relatório externo. O teste funciona com os relatórios HTML do portal.'};}
  }else return {error:'Abra um relatório no portal primeiro. Depois pergunte sobre os números que estiverem visíveis.'};
  const dialogs=[...doc.querySelectorAll('dialog[open]')].filter(visible),scope=dialogs.at(-1)||doc.body;
  const title=scope.querySelector('h1,h2')?.textContent?.trim()||doc.title;
  const filters=[...scope.querySelectorAll('select')].filter(s=>visible(s)||!!s.pcpMulti&&visible(s.closest('label')||s.parentElement)).slice(0,16).map(s=>{
   const values=s.pcpMulti?[...s.options].filter(o=>String(s.value).split(',').includes(o.value)).map(o=>o.textContent):[...s.selectedOptions].map(o=>o.textContent);
   return (s.closest('label')?.childNodes[0]?.textContent?.trim()||s.id||'Filtro')+': '+(values.join(', ')||'Todos');
  });
  const tables=[...scope.querySelectorAll('table')].filter(visible).slice(0,4).map(t=>({
   title:t.closest('article,section')?.querySelector('h2,h3')?.textContent||title,
   heads:headers(t),
   rows:[...t.querySelectorAll('tbody tr')].slice(0,80).map(tr=>[...tr.cells].map(x=>x.textContent.trim()))
  })).filter(t=>t.heads.length&&t.rows.length);
  return {title,filters:[...new Set(filters)],tables};
 }
 function headers(table){
  const grid=[];
  [...table.querySelectorAll('thead tr')].forEach((tr,y)=>{
   grid[y]??=[];let x=0;
   for(const cell of tr.cells){while(grid[y][x]!==undefined)x++;const text=cell.textContent.trim();
    for(let dy=0;dy<cell.rowSpan;dy++){grid[y+dy]??=[];for(let dx=0;dx<cell.colSpan;dx++)grid[y+dy][x+dx]=text;}
    x+=cell.colSpan;
   }
  });
  const width=Math.max(0,...grid.map(r=>r.length));
  return Array.from({length:width},(_,i)=>[...new Set(grid.map(r=>r[i]).filter(Boolean))].join(' · '));
 }
 function indicatorAnswer(c,q){
  const patterns=[[/\bcond\b|condena/,/cond.*quilos|condena/],[/rendimento/,/rendimento/],[/parada/,/paradas/],[/bloqueio/,/bloqueio/],[/aderencia/,/aderencia/],[/devolu/,/devolu/],[/carregamento/,/tempo de carregamento/]];
  const match=patterns.find(([question])=>question.test(q));if(!match)return null;
  const candidates=c.tables.filter(t=>t.rows.some(r=>match[1].test(clean(r[0]))));
  if(!candidates.length)return null;
  const monthly=!/\bdia\b|diario|ontem/.test(q),t=(monthly?candidates.find(t=>/acumulado mensal/.test(clean(t.title))):candidates.find(t=>/por dia/.test(clean(t.title))))||candidates[0];
  const rows=t.rows.filter(r=>match[1].test(clean(r[0])));
  let text=t.title+' — '+(monthly?'período selecionado':'dias exibidos')+'\n';
  for(const row of rows.slice(0,3)){
   const targetIndex=t.heads.findIndex(h=>/meta|cirurgico/.test(clean(h))),target=targetIndex>=0?value(row[targetIndex]):null;
   let entries=row.map((v,i)=>({v,i,h:t.heads[i]||'',number:value(v)})).filter(x=>x.i!==0&&x.i!==targetIndex&&x.number!=null);
   if(/real|\bra\b/.test(q))entries=entries.filter(x=>/real|\bra\b/.test(clean(x.h)));
   else if(/ave nova|\ban\b/.test(q))entries=entries.filter(x=>/ave nova|\ban\b/.test(clean(x.h)));
   if(/1.*turno/.test(q))entries=entries.filter(x=>/1.*turno|1.*an/.test(clean(x.h)));
   if(/2.*turno/.test(q))entries=entries.filter(x=>/2.*turno|2.*an/.test(clean(x.h)));
   text+='\n'+row[0]+'\n';
   if(targetIndex>=0)text+='Meta / referência: '+row[targetIndex]+'\n';
   if(!entries.length){text+='Sem valor disponível para a unidade ou turno solicitado neste recorte.\n';continue;}
   text+=entries.slice(-16).map(x=>{
    let comparison='';
    if(match===patterns[0]&&target!=null&&String(x.v).includes('%')){const diff=x.number-target;comparison=' — '+(diff>0?'acima':diff<0?'abaixo':'na meta')+(diff!==0?' da meta em '+Math.abs(diff).toLocaleString('pt-BR',{maximumFractionDigits:2})+' p.p.':'');}
    return x.h+': '+x.v+comparison;
   }).join('\n')+'\n';
  }
  text+='\nFonte: '+c.title+' · '+t.title+'. Valores arredondados da tabela e filtros atuais.';
  if(/por que|porque|motivo|causa/.test(q))text+='\nA tabela mostra o resultado, mas não comprova a causa operacional. Abra o detalhamento de condenações para avaliar grupos e tipos.';
  return text;
 }
 function value(s){const text=String(s||'').replace(/R\$|kg|%|\s/g,'');if(!/^\(?-?[\d.,]+\)?$/.test(text))return null;const v=Number(text.replace(/\./g,'').replace(',','.').replace(/[()]/g,''));return Number.isFinite(v)?(text.startsWith('(')?-v:v):null;}
 function answer(question){
  const c=context();if(c.error)return c.error;
  const q=clean(question),tables=c.tables;
  if(/aplicando filtros|carregando relatorio/.test(clean(document.getElementById('reportIframe')?.contentDocument?.body?.innerText?.slice(0,1800))))return 'O relatório ainda está aplicando os filtros. Aguarde o carregamento terminar e envie a pergunta novamente para eu analisar os valores atualizados.';
  if(!tables.length)return 'Não encontrei uma tabela visível para analisar nesta tela. Abra o detalhamento de um indicador. Gráficos e relatórios Power BI ainda não estão conectados a este teste.';
  const indicator=indicatorAnswer(c,q);if(indicator&&!/calculo|formula|como calcula/.test(q))return indicator;
  let t=tables.find(t=>/composicao/.test(clean(t.title))&&/parcial|total|composicao/.test(q))||tables[0];
  const total=t.rows.find(r=>/^total$/.test(clean(r[0]))),periods=t.heads.map((h,i)=>({h,i})).filter(x=>/^\d{2}\/\d{4}$/.test(x.h));
  let text='Tela: '+c.title+'\n'+(c.filters.length?'Filtros: '+c.filters.join(' · ')+'\n':'');
  if(/filtro|periodo selecionado/.test(q))return text+'\nUso somente os números visíveis desse recorte.';
  if(/calculo|formula|como calcula/.test(q))return text+'\nNas tabelas de condenações: percentual = peso condenado ÷ peso vivo × 100. Acumulado = soma do peso condenado ÷ soma do peso vivo × 100; não é a média simples dos percentuais. Participação = peso condenado do grupo ou tipo ÷ peso condenado total × 100. Em outros indicadores, preciso da regra de cálculo cadastrada para confirmar.';
  const lines=[];
  if(total)lines.push('Resultado geral: '+total.slice(1).map((v,i)=>t.heads[i+1]+': '+v).join(' · '));
  if(/parcial|composicao/.test(q)){for(const row of t.rows.filter(r=>!/total/i.test(r[0])||r[0]==='Total'))lines.push(row[0]+': '+row.slice(1).map((v,i)=>t.heads[i+1]+': '+v).join(' · '));}
  else {
   const acc=t.heads.findIndex(h=>/acumulado/i.test(h)),metric=acc>=0?acc:periods.at(-1)?.i;
   if(metric!=null&&metric>=0){const ranked=t.rows.filter(r=>!/^total$/i.test(r[0])).map(r=>({r,v:value(r[metric])})).filter(x=>x.v!=null).sort((a,b)=>b.v-a.v);const items=/menor/.test(q)?ranked.slice(-3).reverse():ranked.slice(0,3);if(items.length)lines.push((/menor/.test(q)?'Menores':'Maiores')+' resultados em '+t.heads[metric]+':\n'+items.map(x=>x.r[0]+': '+x.r[metric]).join('\n'));}
   if(periods.length>1&&total){const first=periods[0],last=periods.at(-1),a=value(total[first.i]),b=value(total[last.i]);if(a!=null&&b!=null)lines.push('Comparação do total: '+first.h+' = '+total[first.i]+'; '+last.h+' = '+total[last.i]+'. Variação: '+(b-a).toLocaleString('pt-BR',{maximumFractionDigits:2})+(String(total[last.i]).includes('%')?' pontos percentuais.':' na unidade exibida.'));}
  }
  if(/por que|porque|causa|acontecendo|motivo/.test(q))lines.push('Esses números mostram onde o resultado se concentra, mas não comprovam a causa operacional. Para explicar o motivo, precisamos conferir os registros e o contexto da operação.');
  if(!/como|esta|mes|resum|analis|maior|menor|compar|vari|aument|cai|parcial|total|composicao|por que|porque|causa|acontecendo|motivo|resultado/.test(q))return text+'\nNeste teste posso resumir a tabela, comparar os meses visíveis, apontar maiores e menores resultados e explicar as fórmulas de condenações. Experimente uma das perguntas sugeridas.';
  return text+'\n'+(lines.join('\n\n')||'Não há valores numéricos suficientes neste recorte.')+'\n\nFonte: tabela visível, com valores arredondados. Análise automática de teste; sem IA externa.';
 }
 function setOpen(open){panel.hidden=!open;toggle.hidden=open;toggle.setAttribute('aria-expanded',String(open));if(open)field.focus();else toggle.focus();}
 function place(){if(root)(document.fullscreenElement||document.body).append(root);}
 document.addEventListener('fullscreenchange',place);
 function destroy(){root?.remove();root=null;}
 function mount(userProvider,previewProvider){getUser=userProvider;preview=previewProvider;if(!allowed()){destroy();return;}if(root)return;
  root=document.createElement('aside');root.className='indicator-chat';root.innerHTML='<button class="ic-toggle" aria-expanded="false" aria-controls="ic-panel">◉ Assistente BI <span>Teste</span></button><section id="ic-panel" class="ic-panel" aria-label="Assistente BI" hidden><header><div><strong>Assistente BI</strong><small>Análise automática · teste privado</small></div><button class="ic-minimize" aria-label="Minimizar conversa">−</button></header><p class="ic-notice">Analiso tabelas visíveis. Sem IA externa. A conversa fica apenas nesta sessão.</p><div class="ic-log" role="log" aria-live="polite" aria-label="Conversa"></div><div class="ic-suggestions"><button>Resuma os resultados</button><button>Compare os meses</button><button>Qual o maior resultado?</button></div><form><label class="ic-sr" for="ic-question">Sua pergunta</label><input id="ic-question" maxlength="600" placeholder="Pergunte sobre o indicador…" autocomplete="off"><button type="submit">Enviar</button></form></section>';
  place();panel=root.querySelector('.ic-panel');toggle=root.querySelector('.ic-toggle');log=root.querySelector('.ic-log');field=root.querySelector('input');
  toggle.onclick=()=>{if(!allowed()){destroy();return;}setOpen(true);};root.querySelector('.ic-minimize').onclick=()=>setOpen(false);
  root.querySelector('form').onsubmit=e=>{e.preventDefault();if(!allowed()){destroy();return;}const q=field.value.trim();if(!q)return;field.value='';message(q,'user');try{message(answer(q));}catch{message('Não consegui ler os dados desta tela. Abra o detalhamento de uma tabela e tente novamente.');}};
  root.querySelectorAll('.ic-suggestions button').forEach(b=>b.onclick=()=>{field.value=b.textContent;root.querySelector('form').requestSubmit();});
  message('Olá! Abra um relatório e pergunte sobre a tabela visível. Posso resumir os resultados, comparar meses e destacar os maiores valores. Este é um teste de análise automática, sem IA externa.');
 }
 return {mount,destroy};
})();
