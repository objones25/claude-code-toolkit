/* keyHint(root = document) renders every .key-hint[data-keys] under root and lights keys while held.
   data-keys: "+"-joined KeyboardEvent.key names, plus "Mod" (Command on Apple, Ctrl elsewhere).
   Returns { destroy() }. keyHint.label('Mod+k') gives the same keys as text. */
(function () {
  const apple = /Mac|iP(hone|ad|od)/.test(navigator.platform);
  const LABEL = {
    Mod: apple ? '⌘' : 'Ctrl', Meta: apple ? '⌘' : 'Win', Control: apple ? '⌃' : 'Ctrl', Alt: apple ? '⌥' : 'Alt',
    Shift: '⇧', Enter: '↵', Escape: 'Esc', ArrowUp: '↑', ArrowDown: '↓', ArrowLeft: '←', ArrowRight: '→', ' ': 'Space', Space: 'Space',
  };
  const SPOKEN = {
    Mod: apple ? 'Command' : 'Control', Meta: apple ? 'Command' : 'Windows', Alt: apple ? 'Option' : 'Alt',
    ArrowUp: 'Up arrow', ArrowDown: 'Down arrow', ArrowLeft: 'Left arrow', ArrowRight: 'Right arrow', ' ': 'Space',
  };
  const norm = (k) => (k === 'Mod' ? (apple ? 'meta' : 'control') : k === 'Space' ? ' ' : k.toLowerCase());

  const text = (name) => LABEL[name] || (name.length === 1 ? name.toUpperCase() : name);

  function keyHint(root = document) {
    for (const el of root.querySelectorAll('.key-hint[data-keys]')) {
      const names = el.dataset.keys.split('+').filter(Boolean);
      el.replaceChildren(...names.map((name) => {
        const key = document.createElement('kbd');
        key.className = 'key-hint__key';
        key.dataset.key = norm(name);
        key.textContent = text(name);
        key.title = SPOKEN[name] || name;
        return key;
      }));
    }
    const set = (name, down) => root.querySelectorAll('.key-hint__key').forEach((k) => {
      if (k.dataset.key === name) k.toggleAttribute('data-down', down);
    });
    const clear = () => root.querySelectorAll('.key-hint__key[data-down]').forEach((k) => k.removeAttribute('data-down'));
    const onDown = (e) => set(e.key.toLowerCase(), true);
    // macOS swallows keyup for letters while Command is held, so releasing a modifier clears everything.
    const onUp = (e) => (['Meta', 'Control'].includes(e.key) ? clear() : set(e.key.toLowerCase(), false));
    addEventListener('keydown', onDown, true);
    addEventListener('keyup', onUp, true);
    addEventListener('blur', clear);
    return {
      destroy() {
        removeEventListener('keydown', onDown, true);
        removeEventListener('keyup', onUp, true);
        removeEventListener('blur', clear);
      },
    };
  }
  keyHint.label = (keys) => keys.split('+').filter(Boolean).map(text).join(' ');
  window.keyHint = keyHint;
})();
