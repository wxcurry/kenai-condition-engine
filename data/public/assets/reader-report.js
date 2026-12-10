(() => {
  'use strict';
  const freshness = document.querySelector('#snapshot-freshness[data-expires-at]');
  if (freshness) {
    const status = freshness.querySelector('.freshness-status');
    const expires = Date.parse(freshness.dataset.expiresAt);
    const update = () => {
      if (Number.isFinite(expires) && Date.now() < expires) return;
      const message = Number.isFinite(expires)
        ? 'This report is out of date. Check live conditions and current rules before fishing.'
        : 'Report freshness could not be verified. Check live conditions and current rules before fishing.';
      freshness.classList.add('is-stale');
      if (status) {
        status.hidden = false;
        if (status.textContent !== message) status.textContent = message;
      }
    };
    update();
    if (Number.isFinite(expires) && Date.now() < expires) {
      const timer = window.setInterval(() => {
        update();
        if (Date.now() >= expires) window.clearInterval(timer);
      }, 15000);
      document.addEventListener('visibilitychange', update);
    }
  }

  const picker = document.querySelector('select[data-spot-picker]');
  if (!picker) return;
  const panels = new Map([...document.querySelectorAll('.spot-panel[id]')].map(panel => [panel.id, panel]));
  const ids = new Set([...picker.options].map(option => option.value).filter(id => panels.has(id)));
  if (!ids.size) return;
  const pickerWrap = picker.closest("[data-picker-wrap]");
  if (pickerWrap) pickerWrap.hidden = false;

  const initial = ids.has(picker.value) ? picker.value : ids.values().next().value;
  const show = (id) => {
    picker.value = id;
    panels.forEach((panel, key) => {
      if (ids.has(key)) panel.hidden = key !== id;
    });
  };
  const restore = () => {
    let id = '';
    try { id = decodeURIComponent(location.hash.slice(1)); } catch { /* Invalid URL fragment. */ }
    if (!ids.has(id) && id) {
      const heading = document.getElementById(id);
      const containing = heading && heading.closest('.spot-panel');
      if (containing && ids.has(containing.id)) id = containing.id;
    }
    if (ids.has(id)) show(id);
    else if (!id) show(initial);
    else show(ids.has(picker.value) ? picker.value : initial);
  };

  picker.addEventListener('change', () => {
    const id = picker.value;
    if (!ids.has(id)) return;
    show(id);
    const hash = '#' + encodeURIComponent(id);
    // Keep the picker in view; history still supports sharing and Back.
    if (location.hash !== hash) window.history.pushState(null, '', hash);
  });
  window.addEventListener('hashchange', restore);
  window.addEventListener('popstate', restore);
  restore();
})();
