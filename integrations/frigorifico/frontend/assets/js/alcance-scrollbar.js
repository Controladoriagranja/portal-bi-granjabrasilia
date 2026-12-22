/* Alcance: one native scrollbar, inside a table fitted to the viewport. */
(() => {
  const table = document.getElementById('alcanceTabela');
  if (!table || table.dataset.viewportFitted) return;
  table.dataset.viewportFitted = 'true';
  let frame = 0;
  function update() {
    frame = 0;
    const viewport = window.visualViewport;
    const bottom = viewport ? viewport.offsetTop + viewport.height : window.innerHeight;
    const top = table.getBoundingClientRect().top;
    const card = table.closest('.diario-table-card');
    const shell = table.closest('.app-shell');
    const pixels = (el, name) => el ? parseFloat(getComputedStyle(el)[name]) || 0 : 0;
    const trailing = pixels(card, 'paddingBottom') + pixels(card, 'borderBottomWidth') +
      pixels(shell, 'paddingBottom') + pixels(shell, 'marginBottom') + 2;
    // On very short screens allow page scrolling rather than hiding filters.
    const height = Math.max(80, Math.floor(bottom - top - trailing));
    table.style.maxHeight = `${height}px`;
    table.style.overflow = 'auto';
    table.style.boxSizing = 'border-box';
  }
  function schedule() {
    if (!frame) frame = requestAnimationFrame(update);
  }
  const resize = new ResizeObserver(schedule);
  resize.observe(table);
  for (const selector of ['.page-header', '.filter-card', '.diario-table-heading']) {
    const el = document.querySelector(selector);
    if (el) resize.observe(el);
  }
  window.addEventListener('resize', schedule, {passive:true});
  window.addEventListener('load', schedule, {once:true});
  window.visualViewport?.addEventListener('resize', schedule, {passive:true});
  schedule();
})();
