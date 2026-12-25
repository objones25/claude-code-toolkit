/* statusPage(root) sorts the component list worst first, folds healthy ones into "N others: operational",
   and keeps the banner in step. Returns { set(id, state, { updated? }) } for live changes.
   state: outage | degraded | maintenance | ok. Without script every component is listed as written. */
(function () {
  // worst first
  const STATES = { outage: ['Outage', 'in outage'], degraded: ['Degraded', 'degraded'], maintenance: ['Maintenance', 'in maintenance'], ok: ['Operational', 'operational'] };
  const RANK = Object.keys(STATES);

  function statusPage(root) {
    const list = root.querySelector('.status-page__components');
    const banner = root.querySelector('.status-page__banner');
    const items = [...root.querySelectorAll('.status-page__component')];
    if (!list || !banner || !items.length) throw new TypeError('status-page: needs a banner and a component list');
    const state = (li) => li.querySelector('.status-page__state').dataset.state;
    const name = (li) => li.querySelector('.status-page__name').textContent.trim();
    const check = (s) => { if (!STATES[s]) throw new TypeError(`status-page: unknown state "${s}"`); };
    for (const li of items) check(state(li));

    const rest = document.createElement('li');
    rest.className = 'status-page__rest';
    const fold = document.createElement('details');
    fold.className = 'status-page__group';
    const summary = document.createElement('summary');
    const healthy = document.createElement('ul');
    fold.append(summary, healthy);
    rest.append(fold);
    const status = document.createElement('p');
    status.className = 'status-page__announce';
    status.setAttribute('role', 'status');
    root.append(status);

    function arrange() {
      const sorted = [...items].sort((a, b) => RANK.indexOf(state(a)) - RANK.indexOf(state(b)));
      const bad = sorted.filter((li) => state(li) !== 'ok'), ok = sorted.filter((li) => state(li) === 'ok');
      list.append(...bad, rest);
      healthy.append(...ok);
      rest.hidden = !ok.length;
      summary.textContent = bad.length ? `${ok.length} ${ok.length === 1 ? 'other' : 'others'}: operational` : `All ${ok.length} services: operational`;
      const worst = bad.length ? state(bad[0]) : 'ok';
      const count = bad.filter((li) => state(li) === worst).length;
      banner.dataset.state = worst;
      banner.textContent = worst === 'ok' ? 'All services are operational'
        : `${count} ${count === 1 ? 'service is' : 'services are'} ${STATES[worst][1]}${bad.length > count ? `, ${bad.length - count} more affected` : ''}`;
    }
    arrange();

    return {
      set(id, next, { updated } = {}) {
        check(next);
        const li = items.find((item) => item.id === id);
        if (!li) throw new RangeError(`status-page: no component "${id}"`);
        const tag = li.querySelector('.status-page__state');
        if (updated) {
          const time = root.querySelector('.status-page__updated time');
          time.dateTime = updated;
          time.textContent = `${new Date(updated).toISOString().slice(11, 16)} UTC`;
        }
        if (tag.dataset.state === next) return;
        tag.dataset.state = next;
        tag.textContent = STATES[next][0];
        const had = root.contains(document.activeElement) && document.activeElement;
        // the reason and end time described the old state
        if (next === 'ok') for (const old of li.querySelectorAll('.status-page__until, .status-page__reason')) old.remove();
        arrange();
        // moving a node drops its focus; if it is gone or folded away, the fold (or the banner) takes it
        if (had) for (const target of [had, summary, banner]) {
          if (target === banner) banner.tabIndex = -1;
          target.focus();
          if (document.activeElement === target) break;
        }
        status.textContent = `${name(li)}: ${STATES[next][0]}`;
      },
    };
  }
  window.statusPage = statusPage;
})();
