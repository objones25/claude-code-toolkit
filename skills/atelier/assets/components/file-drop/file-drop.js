/* fileDrop(el, { label, upload, accept, max_bytes, parallel }) -> { add(files), destroy() }
   upload(file, { signal, progress(fraction) }) returns a promise: resolve when stored, reject with why not.
   accept: the input syntax (".csv,image/png,image/*"). The server must check type and size again. */
(function () {
  const FILES_MAX = 100;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const size = (b) => (b >= 1e9 ? `${(b / 1e9).toFixed(1)} GB` : b >= 1e6 ? `${(b / 1e6).toFixed(1)} MB` : b >= 1e3 ? `${Math.round(b / 1e3)} KB` : `${b} B`);
  const tokens = (accept) => accept.split(',').map((t) => t.trim().toLowerCase()).filter(Boolean);
  const named = (t) => (t.startsWith('.') ? t.slice(1).toUpperCase() : t.endsWith('/*') ? `${t.slice(0, -2)} files` : t.split('/')[1].toUpperCase());
  const allows = (file, list) => !list.length || list.some((t) => (t.startsWith('.') ? file.name.toLowerCase().endsWith(t)
    : t.endsWith('/*') ? file.type.startsWith(t.slice(0, -1)) : file.type === t));

  function refusal(file, list, max_bytes) {
    if (!allows(file, list)) {
      const ext = file.name.includes('.') ? `a .${file.name.split('.').pop()} file` : 'a file with no extension';
      return `It is ${ext}. This takes ${list.map(named).join(' or ')}.`;
    }
    if (file.size > max_bytes) return `It is ${size(file.size)}. The limit is ${size(max_bytes)}.`;
    if (!file.size) return 'It is empty (0 B).';
    return '';
  }

  let uid = 0;
  function fileDrop(root, { label = 'Add files', upload, accept = '', max_bytes = Infinity, parallel = 3 }) {
    if (typeof upload !== 'function') throw new TypeError('fileDrop: upload is required');
    const list = tokens(accept);
    root.classList.add('file-drop');
    const zone = el('label', 'file-drop__zone');
    const input = el('input', 'file-drop__input');
    Object.assign(input, { type: 'file', multiple: true, accept, id: `file-drop-${++uid}` });
    const rules = el('span', 'file-drop__rules', [list.length ? list.map(named).join(' or ') : 'Any type', Number.isFinite(max_bytes) ? `up to ${size(max_bytes)} each` : ''].filter(Boolean).join(', '));
    rules.id = `${input.id}-rules`;
    input.setAttribute('aria-describedby', rules.id);
    input.setAttribute('aria-label', label);
    zone.append(el('span', 'file-drop__title', label), el('span', 'file-drop__rules', 'Drop them here, or press to choose'), rules, input);
    const files = el('ul', 'file-drop__list');
    const status = el('div', 'file-drop__sr');
    status.setAttribute('role', 'status');
    root.replaceChildren(zone, files, status);

    const jobs = new Set();
    let running = 0, dead = false;

    function set(job, state, text) {
      job.state = state;
      job.row.dataset.state = state;
      job.note.textContent = `${size(job.file.size)}. ${text}`;
      const busy = state === 'waiting' || state === 'sending';
      job.bar.hidden = !busy;
      job.button.textContent = busy ? 'Cancel' : state === 'failed' || state === 'cancelled' ? 'Retry' : 'Remove';
      job.button.setAttribute('aria-label', `${job.button.textContent} ${job.file.name}`);
    }
    function pump() {
      for (const job of jobs) {
        if (dead || running >= parallel) return;
        if (job.state === 'waiting') send(job);
      }
    }
    async function send(job) {
      running++;
      const control = new AbortController();
      job.control = control;
      job.bar.value = 0;
      set(job, 'sending', 'Uploading, 0%');
      try {
        await upload(job.file, {
          signal: control.signal,
          progress: (f) => {
            if (job.control !== control || control.signal.aborted) return;
            job.bar.value = Math.max(0, Math.min(1, f));
            set(job, 'sending', `Uploading, ${Math.round(job.bar.value * 100)}%`);
          },
        });
        if (!control.signal.aborted) { set(job, 'done', 'Uploaded'); status.textContent = `${job.file.name} uploaded`; }
      } catch (error) {
        // A cancel rejects too, and has already been shown.
        if (!control.signal.aborted) {
          set(job, 'failed', `Failed: ${error.message}`);
          status.textContent = `${job.file.name} failed: ${error.message}`;
        }
      } finally {
        running--;
        pump();
      }
    }
    function drop(job) {
      const next = job.row.nextElementSibling || job.row.previousElementSibling;
      job.row.remove();
      jobs.delete(job);
      (next?.querySelector('button') || input).focus();
    }
    function press(job) {
      if (job.state === 'waiting' || job.state === 'sending') {
        job.control?.abort();
        set(job, 'cancelled', 'Cancelled');
        status.textContent = `${job.file.name} cancelled`;
      } else if (job.state === 'failed' || job.state === 'cancelled') {
        set(job, 'waiting', 'Waiting');
        pump();
      } else drop(job);
    }

    function add(incoming) {
      const said = [];
      const taken = [...incoming].slice(0, FILES_MAX - jobs.size);
      for (const file of taken) {
        const row = el('li', 'file-drop__file');
        const job = { file, row, note: el('span', 'file-drop__state'), bar: el('progress'), button: el('button', 'file-drop__button') };
        job.button.type = 'button';
        job.button.addEventListener('click', () => press(job));
        job.bar.max = 1;
        job.bar.setAttribute('aria-label', `${file.name} upload`);
        row.append(el('span', 'file-drop__name', file.name), job.button, job.note, job.bar);
        files.append(row);
        jobs.add(job);
        const why = refusal(file, list, max_bytes);
        if (why) { set(job, 'rejected', `Not uploaded. ${why}`); said.push(`${file.name} not uploaded. ${why}`); }
        else set(job, 'waiting', 'Waiting');
      }
      const left = incoming.length - taken.length;
      if (left) said.push(`${left} ${left === 1 ? 'file' : 'files'} not added. The list holds ${FILES_MAX}; remove some first.`);
      status.textContent = said.join(' ') || `${taken.length} ${taken.length === 1 ? 'file' : 'files'} added`;
      pump();
    }

    const over = (on) => zone.toggleAttribute('data-over', on);
    const onChange = () => { add(input.files); input.value = ''; };
    const onDrag = (e) => { if (e.dataTransfer.types.includes('Files')) { e.preventDefault(); over(true); } };
    const onLeave = (e) => { if (!zone.contains(e.relatedTarget)) over(false); };
    const onDrop = (e) => { e.preventDefault(); over(false); add(e.dataTransfer.files); };
    input.addEventListener('change', onChange);
    zone.addEventListener('dragenter', onDrag);
    zone.addEventListener('dragover', onDrag);
    zone.addEventListener('dragleave', onLeave);
    zone.addEventListener('drop', onDrop);
    return {
      add,
      destroy() { dead = true; jobs.forEach((j) => j.control?.abort()); root.replaceChildren(); },
    };
  }
  window.fileDrop = fileDrop;
})();
