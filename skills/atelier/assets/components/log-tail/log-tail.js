/* logTail(el, { name, max_lines, announce_ms }) -> { append(line | line[]), following, destroy() }
   line: { time: string, level: 'info'|'warn'|'error', text: string }
   Follows the newest line until the reader scrolls up, then counts what they have not seen. */
(function () {
  const LEVELS = ['info', 'warn', 'error'];
  const NEAR_px = 8;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  function logTail(root, { name = 'Log', max_lines = 500, announce_ms = 5000 } = {}) {
    root.classList.add('log-tail');
    const bar = el('div', 'log-tail__bar');
    const state = el('span', 'log-tail__state', 'following');
    bar.append(el('span', 'log-tail__name', name));
    const hidden = new Set();
    for (const level of LEVELS) {
      const label = el('label', 'log-tail__filter');
      const box = el('input');
      box.type = 'checkbox';
      box.checked = true;
      box.addEventListener('change', () => {
        hidden[box.checked ? 'delete' : 'add'](level);
        root.dataset.hide = [...hidden].join(' ');
        if (following) toEnd();
      });
      label.append(box, level);
      bar.append(label);
    }
    const pause = el('button', 'log-tail__pause', 'Pause');
    pause.type = 'button';
    bar.append(state, pause);
    const lines = el('div', 'log-tail__lines'); // role=log goes on this wrapper so the list inside stays a list
    lines.setAttribute('role', 'log');
    lines.setAttribute('aria-label', name);
    lines.setAttribute('aria-live', 'off'); // a fast stream would never stop talking; summaries go to `status`
    lines.tabIndex = 0;
    const list = el('ol', 'log-tail__list');
    lines.append(list);
    const jump = el('button', 'log-tail__jump');
    jump.type = 'button';
    jump.hidden = true;
    const status = el('div', 'log-tail__sr');
    status.setAttribute('role', 'status');
    root.replaceChildren(bar, lines, jump, status);

    let following = true, unseen = 0, quiet = { n: 0, errors: 0 };
    let held = null; // lines waiting while paused; newest max_lines of them
    const toEnd = () => { lines.scrollTop = lines.scrollHeight; };
    const show = () => {
      jump.hidden = following || !unseen;
      jump.textContent = `${unseen} new ${unseen === 1 ? 'line' : 'lines'} ↓`;
      state.textContent = held ? 'paused' : following ? 'following' : 'scrolled up';
      pause.textContent = held ? `Resume (${held.length} held)` : 'Pause';
    };
    lines.addEventListener('scroll', () => {
      following = lines.scrollHeight - lines.scrollTop - lines.clientHeight <= NEAR_px;
      if (following) unseen = 0;
      show();
    }, { passive: true });
    jump.addEventListener('click', () => { following = true; unseen = 0; toEnd(); show(); lines.focus(); });

    const timer = setInterval(() => {
      if (!quiet.errors) return;
      status.textContent = `${name}: ${quiet.errors} new ${quiet.errors === 1 ? 'error' : 'errors'} in ${quiet.n} lines.`;
      quiet = { n: 0, errors: 0 };
    }, announce_ms);

    function append(input) {
      const batch = [input].flat().slice(-max_lines);
      for (const { level } of batch) if (!LEVELS.includes(level)) throw new RangeError(`logTail.append: unknown level "${level}"`);
      if (held) { held = held.concat(batch).slice(-max_lines); show(); return; }
      const nodes = batch.map(({ time, level, text }) => {
        const row = el('li', 'log-tail__line');
        row.dataset.level = level;
        row.append(el('span', 'log-tail__time', time), el('span', 'log-tail__level', level), el('span', 'log-tail__text', text));
        quiet.n++;
        if (level === 'error') quiet.errors++;
        if (!following && !hidden.has(level)) unseen++;
        return row;
      });
      list.append(...nodes);
      // Keep the reader's place when old lines fall off the top.
      const before_px = lines.scrollHeight;
      while (list.children.length > max_lines) list.firstElementChild.remove();
      if (following) toEnd();
      else lines.scrollTop -= before_px - lines.scrollHeight;
      show();
    }
    pause.addEventListener('click', () => {
      if (!held) held = [];
      else { const waiting = held; held = null; if (waiting.length) append(waiting); }
      show();
    });
    return {
      append,
      get following() { return following; },
      destroy() { clearInterval(timer); root.replaceChildren(); },
    };
  }
  window.logTail = logTail;
})();
