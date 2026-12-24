"use strict";
window.IndicatorChat=(()=>{
 let root,getUser,preview,transport,log,field,toggle,panel,notice,subtitle,busy=false,turns=[],controller,session=0,contextLimit=24000;
 const allowed=()=>{const u=getUser?.();return u?.role==='admin'&&!preview?.();};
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
  if([...doc.querySelectorAll('[role="status"],#estadoConsulta')].some(el=>visible(el)&&/aplicando filtros|carregando relatorio/.test(clean(el.textContent))))return {error:'O relatório ainda está aplicando os filtros. Aguarde terminar para analisar os dados atualizados.'};
  const title=scope.querySelector('h1,h2')?.textContent?.trim()||doc.title;
  const filters=[...scope.querySelectorAll('select')].filter(s=>visible(s)||!!s.pcpMulti&&visible(s.closest('label')||s.parentElement)).slice(0,16).map(s=>{
   const values=s.pcpMulti?[...s.options].filter(o=>String(s.value).split(',').includes(o.value)).map(o=>o.textContent):[...s.selectedOptions].map(o=>o.textContent);
   return (s.closest('label')?.childNodes[0]?.textContent?.trim()||s.id||'Filtro')+': '+(values.join(', ')||'Todos');
  });
  const tables=[...scope.querySelectorAll('table')].filter(visible).slice(0,4).map(t=>({
   title:t.closest('article,section')?.querySelector('h2,h3')?.textContent||title,
   heads:headers(t),
   truncated:t.querySelectorAll('tbody tr').length>80,
   rows:[...t.querySelectorAll('tbody tr')].slice(0,80).map(tr=>[...tr.cells].map(x=>x.textContent.trim()))
  })).filter(t=>t.heads.length&&t.rows.length);
  return {title,filters:[...new Set(filters)],tables,source:'Tabelas HTML visíveis no relatório e filtros selecionados. Valores arredondados; não representam consulta direta ao banco.'};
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
 function setBusy(state){busy=state;root?.querySelectorAll('form button,.ic-suggestions button').forEach(b=>b.disabled=state);panel?.setAttribute('aria-busy',String(state));}
 async function checkStatus(){
  const id=session;
  if(!transport){notice.textContent='Integração com a API não disponível. Atualize o portal.';return;}
  try{
   const r=await transport('/api/assistant/status',{cache:'no-store'});
   if(id!==session||!root||!allowed())return;
   contextLimit=Math.min(24000,Number(r.maxContextChars)||24000);
   subtitle.textContent=r.configured?(r.provider||'IA')+' · Em desenvolvimento':window.IndicatorChatLocalConfig?'IA local aguardando':'IA ainda não conectada';
   notice.textContent=r.configured?'Ao perguntar, os dados visíveis e a conversa são enviados a '+(r.provider||'IA')+'. '+(r.dataNotice||'Confira os números antes de decidir.'):r.message;
  }catch(error){if(id===session&&root){subtitle.textContent='IA indisponível';notice.textContent=error.status===404?'A API ainda está recebendo a integração de IA. Aguarde a publicação.':error.message||'Não consegui verificar a conexão com a IA.';}}
 }
 async function send(event){
  event.preventDefault();if(!allowed()){destroy();return;}if(busy)return;
  const question=field.value.trim();if(!question)return;
  const data=context();if(data.error){message(data.error);return;}
  if(!data.tables.length){message('Não encontrei tabelas para enviar à IA. Abra um quadro ou detalhamento HTML do indicador. Gráficos externos ainda não estão conectados.');return;}
  if(JSON.stringify(data).length>contextLimit){message('Este recorte é grande para o teste. Selecione menos dias ou abra o acumulado mensal/detalhamento do indicador.');return;}
  if(!transport){message('A integração com a API ainda não está disponível. Atualize o portal.');return;}
  field.value='';message(question,'user');setBusy(true);const id=session;controller=new AbortController();
  const pending=document.createElement('div');pending.className='ic-message ic-assistant';pending.textContent='Analisando os dados e a sua pergunta…';log.append(pending);log.scrollTop=log.scrollHeight;
  try{
   const r=await transport('/api/assistant/chat',{method:'POST',body:JSON.stringify({question,context:data,history:turns.slice(-8)}),signal:controller.signal});
   if(id!==session||!root||!allowed())return;
   if(!r.ok||typeof r.answer!=='string'||!r.answer.trim())throw Error('O modelo não retornou uma resposta.');
   pending.remove();message(r.answer);turns.push({role:'user',content:question},{role:'assistant',content:r.answer});turns=turns.slice(-8);subtitle.textContent=(r.provider||'IA')+' · conectado';
  }catch(error){
   if(id!==session||!root||!allowed())return;
   pending.remove();message(error.status===404?'A API ainda não recebeu a integração de IA. Aguarde a publicação e tente novamente.':error.message||'Não foi possível consultar a IA. Tente novamente.');
  }finally{if(id===session&&root){setBusy(false);field.focus();}}
 }
 function setOpen(open){panel.hidden=!open;toggle.hidden=open;toggle.setAttribute('aria-expanded',String(open));if(open){field.focus();checkStatus();}else toggle.focus();}
 function place(){if(root)(document.fullscreenElement||document.body).append(root);}
 document.addEventListener('fullscreenchange',place);
 function destroy(){session++;controller?.abort();root?.remove();root=null;turns=[];busy=false;}
 function mount(userProvider,previewProvider,api){getUser=userProvider;preview=previewProvider;transport=api;if(!allowed()){destroy();return;}if(root)return;
  session++;root=document.createElement('aside');root.className='indicator-chat';root.innerHTML='<button class="ic-toggle" aria-expanded="false" aria-controls="ic-panel"><svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M12 3v3m-7 5H3m18 0h-2M5 7h14v12H5z" stroke-linecap="round" stroke-linejoin="round"/><circle cx="9" cy="12" r="1"/><circle cx="15" cy="12" r="1"/><path d="M9 16h6" stroke-linecap="round"/></svg> Assistente BI <span>IA</span></button><section id="ic-panel" class="ic-panel" aria-label="Assistente BI" hidden><header><div><strong>Assistente BI</strong><div class="ic-dev">Em desenvolvimento</div><small>IA · Em desenvolvimento</small></div><button class="ic-minimize" aria-label="Minimizar conversa">−</button></header><p class="ic-notice">Verificando a conexão com a IA…</p><div class="ic-log" role="log" aria-live="polite" aria-label="Conversa"></div><div class="ic-suggestions"><button>Como está a condenação deste mês?</button><button>O que merece atenção?</button><button>Compare com a meta</button></div><form><label class="ic-sr" for="ic-question">Sua pergunta</label><input id="ic-question" maxlength="1000" placeholder="Pergunte sobre o indicador…" autocomplete="off"><button type="submit">Enviar</button></form></section>';
  place();panel=root.querySelector('.ic-panel');toggle=root.querySelector('.ic-toggle');log=root.querySelector('.ic-log');field=root.querySelector('input');notice=root.querySelector('.ic-notice');subtitle=root.querySelector('small');
  toggle.onclick=()=>{if(!allowed()){destroy();return;}setOpen(true);};root.querySelector('.ic-minimize').onclick=()=>setOpen(false);
  root.querySelector('form').onsubmit=send;
  root.querySelectorAll('.ic-suggestions button').forEach(b=>b.onclick=()=>{field.value=b.textContent;root.querySelector('form').requestSubmit();});
  message('Faça uma pergunta sobre o indicador aberto. Quando a IA estiver conectada, analisará os dados enviados da tela e manterá o contexto desta conversa. Se faltar informação, ela deverá indicar o que precisa ser consultado.');
 }
 return {mount,destroy};
})();
