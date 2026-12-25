/* ghostTile(tile) -> { set('loading'|'ready'|'empty'|'failed'), destroy() }
   Keeps ghosted example content away from screen readers and the keyboard, announces the state,
   and holds a visible skeleton long enough not to flicker. */
(function () {
  const SAY = { loading: 'Loading', ready: 'Loaded', empty: 'No data yet', failed: 'Could not load' };
  const SHOW_ms = 200; // keep in step with --ghost-tile-delay
  const HOLD_ms = 400;

  function ghostTile(tile) {
    const content = tile.querySelector('.ghost-tile__content');
    if (!content) throw new Error('ghostTile: missing .ghost-tile__content');
    const status = document.createElement('span');
    status.className = 'ghost-tile__status';
    status.setAttribute('role', 'status');
    tile.append(status);
    let since = 0, timer;

    function apply(state, announce) {
      tile.dataset.state = state;
      const ghost = state !== 'ready';
      content.inert = ghost;
      content.setAttribute('aria-hidden', String(ghost));
      // Name the tile, or a row of tiles all say the same thing.
      const name = content.querySelector('h1, h2, h3, h4')?.textContent.trim();
      if (announce) status.textContent = name ? `${name}: ${SAY[state]}` : SAY[state];
      since = state === 'loading' ? performance.now() : 0;
    }
    function set(state) {
      if (!SAY[state]) throw new RangeError(`ghostTile: unknown state "${state}"`);
      clearTimeout(timer);
      if (state === 'loading' && since) return;
      const shown_ms = since ? performance.now() - since - SHOW_ms : -1;
      if (shown_ms > 0 && shown_ms < HOLD_ms) timer = setTimeout(apply, HOLD_ms - shown_ms, state, true);
      else apply(state, true);
    }
    apply(tile.dataset.state || 'ready', false);
    return { set, destroy() { clearTimeout(timer); status.remove(); } };
  }
  window.ghostTile = ghostTile;
})();
