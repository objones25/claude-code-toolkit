// Fills the plate from the week that plate.py wrote into the page. Every number shown comes from that JSON.
(function () {
  const week = JSON.parse(document.getElementById('plate-data').textContent);
  const $ = (id) => document.getElementById(id);
  const usd = (n) => '$' + Math.round(n).toLocaleString('en-US');
  const el = (tag, text, cls) => { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; };
  const row = (table, cells) => { const tr = el('tr'); for (const c of cells) tr.append(c instanceof Node ? c : el('td', c)); $(table).tBodies[0].append(tr); };
  const longDate = (iso) => new Date(iso + 'T12:00').toLocaleDateString('en-US', { day: 'numeric', month: 'long', year: 'numeric' });

  // Light by day, the night sheet when the system is dark. The ship redraws itself on the change.
  const dark = matchMedia('(prefers-color-scheme: dark)');
  const theme = () => { document.documentElement.dataset.theme = dark.matches ? 'lawson-night' : 'lawson'; };
  dark.addEventListener('change', theme);
  theme();

  $('kicker').textContent = `Week of ${longDate(week.week_start)}, drawn on the schooner Thomas W. Lawson`;
  $('headline').textContent = week.headline;

  for (const d of week.days) {
    const ahead = d.state === 'ahead';
    const against = ahead || d.usual_usd == null ? '' : d.usual_usd ? (d.usd / d.usual_usd).toFixed(1) + '×' : 'no usual';
    row('days', [el('td', `${d.label}${d.state === 'today' ? ' (today)' : ''}`), ahead ? '' : usd(d.usd), d.usual_usd == null ? '' : usd(d.usual_usd), against]);
  }
  for (const h of week.holds) row('holds', [h.label, usd(h.main_usd), usd(h.sub_usd), String(h.main + h.sub)]);
  const labelled = week.main_usd ? Math.round(100 * week.labelled_usd / week.main_usd) : 0;
  $('holds-note').textContent = `Subagents are sorted by their job description. Your own turns are sorted by Claude Haiku from what each turn did (${labelled}% of them by cost so far; the rest by rules, which are often wrong). "review" includes testing.`;

  const home = (path) => path.replace(/^\/Users\/[^/]+/, '~');
  const named = (text) => { const td = el('td'); const m = document.createElement('mid-truncate'); m.textContent = text; td.append(m); return td; };
  for (const p of week.projects) row('projects', [named(home(p.key)), usd(p.usd)]);
  for (const m of week.models) row('models', [m.key.replace(/^claude-/, ''), usd(m.usd)]);
  for (const a of week.agents) row('agents', [el('td', a.description || a.type || 'unnamed'), usd(a.usd)]);
  for (const s of week.sessions) row('sessions', [el('td', s.title || 'untitled ' + s.session.slice(0, 8)), usd(s.usd)]);
  for (const t of document.querySelectorAll('[data-align-decimals]')) globalThis.dataNumerals?.align(t);

  const stamp = (ts) => new Date(ts * 1000).toLocaleString('en-US', { weekday: 'short', hour: 'numeric', minute: '2-digit' });
  const history = week.weeks_of_history;
  $('key').textContent = [
    `Each mast is a day, Sunday at the bow, and the pennant flies from today's. A sail hoisted as far as the crosstrees is ${usd(week.scale_usd)}, your heaviest day in the ${history + 1} weeks on record; a bare mast is a day still to come.`,
    week.usual_by_now_usd == null ? `The usual marks appear after ${3 - history > 0 ? 3 - history : 0} more whole weeks.` : 'The mark on each mast is your usual for that weekday.',
    `One crate in the hold is ${usd(week.crate_usd)}; a banded crate was spent by subagents. The dashed line through the hold is the waterline.`,
    week.load
      ? `The red line is your plan's weekly limit: the hull is laden to ${Math.round(100 * week.load.used)}% of it, read ${stamp(week.load.read_at)}, with ${Math.round(100 * week.load.pace)}% of the limit's own week gone (the mark beside it). It resets ${stamp(week.load.resets_at)}.`
      : 'The load line is not drawn: no reading of your weekly limit covers this week yet. The status line records one after a session\'s first reply.',
  ].join(' ');
  const when = new Date(week.generated_at * 1000).toLocaleString('en-US', { weekday: 'long', hour: 'numeric', minute: '2-digit' });
  $('foot').textContent = `Drawn ${when} from this Mac's Claude Code transcripts. Dollars are list prices as of ${week.prices_as_of}, an estimate and not a bill; on a plan the price is fixed.`
    + (week.note ? ` ${week.note}.` : '') + (week.unpriced ? ` ${week.unpriced} replies came from a model with no price here and are missing from every total.` : '');

  // The ship draws the numbers; the page sets their names over it at the places the ship reports.
  const ship = $('ship');
  ship.data = {
    days: week.days.map((d) => ({ label: d.label, share: Math.min(d.share, 1), usual: d.usual == null ? null : Math.min(d.usual, 1), state: d.state })),
    load: week.load ? { used: week.load.used, pace: week.load.pace } : null,
    holds: week.holds.map((h) => ({ label: h.label, main: h.main, sub: h.sub })),
  };
  function place() {
    const a = ship.anchors?.();
    if (!a) return;
    $('marks').replaceChildren(...a.masts.map((m, i) => {
      const d = week.days[i], mark = el('div', null, 'plate__mark');
      mark.dataset.state = d.state;
      mark.style.left = m.x + 'px';
      mark.append(el('i', d.label), el('span', d.state === 'ahead' ? '' : usd(d.usd)));
      return mark;
    }));
    $('hold-marks').replaceChildren(...a.holds.map((h, i) => {
      const mark = el('div', null, 'plate__mark');
      mark.style.left = h.x + 'px';
      mark.append(el('i', week.holds[i].label), el('span', usd(week.holds[i].main_usd + week.holds[i].sub_usd)));
      return mark;
    }));
  }
  ship.addEventListener('anchors', place);
  place();
})();
