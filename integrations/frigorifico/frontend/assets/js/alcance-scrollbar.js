/* Alcance de Estoque: keep horizontal scrolling reachable within the viewport. */
(() => {
  const table = document.getElementById('alcanceTabela');
  if (!table || document.getElementById('alcanceBottomScroll')) return;
  const style = document.createElement('style');
  style.textContent = `
    #alcanceBottomScroll { position:fixed; bottom:0; box-sizing:border-box;
      z-index:40; height:24px; padding-bottom:env(safe-area-inset-bottom,0px);
      height:calc(24px + env(safe-area-inset-bottom,0px));
      overflow-x:scroll; overflow-y:hidden; background:var(--card,#fff);
      border-top:1px solid var(--border,#ddd); color:var(--foreground,#222);
      overscroll-behavior-x:contain; }
    #alcanceBottomScroll[hidden] { display:none; }
    #alcanceBottomScroll:focus-visible { outline:2px solid var(--primary,#800020); outline-offset:-2px; }
    #alcanceBottomScroll > div { height:1px; pointer-events:none; }
  `;
  document.head.append(style);
  const bar = document.createElement('div');
  bar.id = 'alcanceBottomScroll'; bar.hidden = true; bar.tabIndex = 0;
  bar.setAttribute('role', 'region');
  bar.setAttribute('aria-label', 'Rolagem horizontal da tabela de estoque');
  bar.setAttribute('aria-controls', 'alcanceTabela');
  const track = document.createElement('div');
  track.setAttribute('aria-hidden', 'true');
  bar.append(track); document.body.append(bar);
  let frame = 0;
  function update() {
    frame = 0;
    const rect = table.getBoundingClientRect();
    const viewport = window.visualViewport;
    const viewportBottom = viewport ? viewport.offsetTop + viewport.height : window.innerHeight;
    const viewportTop = viewport ? viewport.offsetTop : 0;
    // Leave the native scrollbar in charge when it is already visible.
    const visible = table.clientWidth > 0 && table.scrollWidth > table.clientWidth + 1 &&
      rect.top < viewportBottom - 24 && rect.bottom > viewportBottom + 1 && rect.bottom > viewportTop;
    bar.hidden = !visible;
    if (!visible) return;
    const left = Math.max(0, rect.left + table.clientLeft);
    const right = Math.min(document.documentElement.clientWidth, rect.left + table.clientLeft + table.clientWidth);
    bar.style.left = `${left}px`;
    bar.style.width = `${Math.max(0, right - left)}px`;
    bar.style.bottom = `${Math.max(0, window.innerHeight - viewportBottom)}px`;
    // Equal scroll ranges, including any clipping at the viewport edges.
    track.style.width = `${table.scrollWidth - table.clientWidth + bar.clientWidth}px`;
    bar.scrollLeft = table.scrollLeft;
  }
  function schedule() {
    if (!frame) frame = requestAnimationFrame(update);
  }
  table.addEventListener('scroll', () => {
    if (!bar.hidden && Math.abs(bar.scrollLeft - table.scrollLeft) > 1) bar.scrollLeft = table.scrollLeft;
  }, {passive:true});
  bar.addEventListener('scroll', () => {
    if (!bar.hidden && Math.abs(table.scrollLeft - bar.scrollLeft) > 1) table.scrollLeft = bar.scrollLeft;
  }, {passive:true});
  window.addEventListener('scroll', schedule, {capture:true, passive:true});
  window.addEventListener('resize', schedule, {passive:true});
  window.visualViewport?.addEventListener('resize', schedule, {passive:true});
  window.visualViewport?.addEventListener('scroll', schedule, {passive:true});
  const resize = new ResizeObserver(schedule);
  resize.observe(table);
  function observeContents() {
    resize.disconnect(); resize.observe(table);
    if (table.firstElementChild) resize.observe(table.firstElementChild);
    schedule();
  }
  new MutationObserver(observeContents).observe(table, {childList:true});
  observeContents();
})();
