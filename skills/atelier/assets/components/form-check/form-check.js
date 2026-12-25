/* formCheck(form, { rules, onSubmit }) -> { check(), destroy() }
   Native constraints (required, type, pattern, min...) plus rules: { fieldName: (value, form) => message or '' }.
   Friendlier wording per field: data-msg-required, data-msg-type, data-msg-pattern (else the browser's message).
   onSubmit(FormData) may be async and may resolve to { fieldName: message } for errors only the server knows. */
(function () {
  let uid = 0;
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  function formCheck(form, { rules = {}, onSubmit }) {
    if (typeof onSubmit !== 'function') throw new TypeError('formCheck: onSubmit is required');
    form.noValidate = true;
    form.classList.add('form-check');
    const fields = [...form.querySelectorAll('.form-check__control')].map((control) => {
      if (!control.name || !control.labels?.length) throw new Error('formCheck: every control needs a name and a <label>');
      control.id ||= `form-check-${++uid}`;
      const error = el('span', 'form-check__error');
      error.id = `${control.id}-error`;
      control.closest('.form-check__field').append(error);
      const hint = control.getAttribute('aria-describedby');
      control.setAttribute('aria-describedby', hint ? `${hint} ${error.id}` : error.id);
      return { control, error, edited: false, server: '' };
    });
    for (const name of Object.keys(rules)) {
      if (!fields.some((f) => f.control.name === name)) throw new Error(`formCheck: rule for unknown field "${name}"`);
    }
    const summary = el('div', 'form-check__summary');
    summary.tabIndex = -1;
    summary.hidden = true;
    form.prepend(summary);
    const button = form.querySelector('[type="submit"]');
    let busy = false;
    // Keep focus in the field while the button is pressed: a blur error would shift the button and lose the click.
    const holdFocus = (e) => e.preventDefault();
    button?.addEventListener('mousedown', holdFocus);

    function message({ control, server }) {
      control.setCustomValidity('');
      const v = control.validity;
      if (!v.valid) {
        const own = v.valueMissing ? control.dataset.msgRequired : v.typeMismatch ? control.dataset.msgType : v.patternMismatch ? control.dataset.msgPattern : '';
        return own || control.validationMessage;
      }
      const custom = rules[control.name]?.(control.value, form) || server;
      control.setCustomValidity(custom);
      return custom;
    }
    function show(field, text) {
      field.error.textContent = text;
      if (text) field.control.setAttribute('aria-invalid', 'true');
      else field.control.removeAttribute('aria-invalid');
    }
    function summarise(title, items) {
      summary.hidden = !title;
      if (!title) return;
      const list = el('ul');
      for (const [field, text] of items) {
        const li = el('li'), a = el('a', '', `${field.control.labels[0].textContent.trim()}: ${text}`);
        a.href = `#${field.control.id}`;
        a.addEventListener('click', (e) => { e.preventDefault(); field.control.focus(); });
        li.append(a);
        list.append(li);
      }
      summary.replaceChildren(el('p', 'form-check__summary-title', title), list);
    }
    function check() {
      const bad = [];
      for (const field of fields) {
        const text = message(field);
        show(field, text);
        if (text) bad.push([field, text]);
      }
      summarise(bad.length ? `${bad.length} ${bad.length === 1 ? 'thing' : 'things'} to fix` : '', bad);
      if (bad.length) summary.focus();
      return !bad.length;
    }

    // Complain only after the reader leaves a field they changed; once complaining, clear as soon as it is fixed.
    const find = (e) => fields.find((f) => f.control === e.target);
    const onInput = (e) => {
      const field = find(e);
      if (!field) return;
      field.edited = true;
      field.server = '';
      if (field.control.hasAttribute('aria-invalid')) show(field, message(field));
    };
    const onLeave = (e) => { const field = find(e); if (field?.edited) show(field, message(field)); };

    async function submit(e) {
      e.preventDefault();
      if (busy || !check()) return;
      busy = true;
      const label = button?.textContent;
      // aria-disabled, not disabled: a disabled button would drop keyboard focus.
      button?.setAttribute('aria-busy', 'true');
      button?.setAttribute('aria-disabled', 'true');
      if (button) button.textContent = 'Saving';
      try {
        const errors = await onSubmit(new FormData(form));
        if (errors && Object.keys(errors).length) {
          for (const [name, text] of Object.entries(errors)) {
            const field = fields.find((f) => f.control.name === name);
            if (!field) throw new Error(`formCheck: server error for unknown field "${name}"`);
            field.server = text;
          }
          check();
        }
      } catch (error) {
        summarise(`Not saved: ${error.message}. Your entries are still here.`, []);
        summary.focus();
        reportError(error);
      } finally {
        busy = false;
        button?.removeAttribute('aria-busy');
        button?.removeAttribute('aria-disabled');
        if (button) button.textContent = label;
      }
    }
    form.addEventListener('input', onInput);
    form.addEventListener('focusout', onLeave);
    form.addEventListener('submit', submit);
    return {
      check,
      destroy() {
        form.removeEventListener('input', onInput);
        form.removeEventListener('focusout', onLeave);
        form.removeEventListener('submit', submit);
        button?.removeEventListener('mousedown', holdFocus);
        fields.forEach((f) => f.error.remove());
        summary.remove();
      },
    };
  }
  window.formCheck = formCheck;
})();
