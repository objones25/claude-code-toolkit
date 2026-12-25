/* formCheck(form, { rules, onSubmit, summaryLabels = true, errorTitle = false }) -> { check(), destroy() }
   form: a <form>, or any container inside one if you call check() yourself.
   A <fieldset class="form-check__group"> of radios or checkboxes is one field: required with data-required
   (or `required` on an input), and its rule gets the chosen value (radios) or array of values (checkboxes).
   summaryLabels: false lists the messages alone. errorTitle: prefix document.title with "Error: " while the summary shows.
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

  /* the message for one radio or checkbox group, '' when it is fine; step-form asks with the same rules */
  function groupMessage(control, rule, form) {
    const inputs = [...control.querySelectorAll('input[type="radio"], input[type="checkbox"]')];
    const chosen = inputs.filter((i) => i.checked).map((i) => i.value);
    if (!chosen.length && (control.hasAttribute('data-required') || inputs.some((i) => i.required))) return control.dataset.msgRequired || 'Choose an option';
    return rule?.(inputs[0].type === 'radio' ? (chosen[0] ?? '') : chosen, form) || '';
  }

  function formCheck(form, { rules = {}, onSubmit, summaryLabels = true, errorTitle = false }) {
    if (typeof onSubmit !== 'function') throw new TypeError('formCheck: onSubmit is required');
    form.noValidate = true;
    form.classList.add('form-check');
    const fields = [...form.querySelectorAll('.form-check__control, .form-check__group')].map((control) => {
      const group = control.classList.contains('form-check__group');
      const inputs = group ? [...control.querySelectorAll('input[type="radio"], input[type="checkbox"]')] : [control];
      const name = inputs[0]?.name;
      const label = (group ? control.querySelector('legend') : control.labels?.[0])?.textContent.trim();
      if (!name || !label) throw new Error('formCheck: every control needs a name and a <label>, every group a <legend> and named inputs');
      inputs[0].id ||= `form-check-${++uid}`;
      const error = el('span', 'form-check__error');
      error.id = `${control.id || inputs[0].id}-error`;
      (group ? control : control.closest('.form-check__field')).append(error);
      const hint = control.getAttribute('aria-describedby');
      control.setAttribute('aria-describedby', hint ? `${hint} ${error.id}` : error.id);
      return { control, group, inputs, name, label, error, hint, edited: false, server: '' };
    });
    for (const name of Object.keys(rules)) {
      if (!fields.some((f) => f.name === name)) throw new Error(`formCheck: rule for unknown field "${name}"`);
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

    function message(field) {
      if (field.group) return groupMessage(field.control, rules[field.name], form) || field.server;
      const { control, name, server } = field;
      control.setCustomValidity('');
      const v = control.validity;
      if (!v.valid) {
        const own = v.valueMissing ? control.dataset.msgRequired : v.typeMismatch ? control.dataset.msgType : v.patternMismatch ? control.dataset.msgPattern : '';
        return own || control.validationMessage;
      }
      const custom = rules[name]?.(control.value, form) || server;
      control.setCustomValidity(custom);
      return custom;
    }
    function show(field, text) {
      field.error.textContent = text;
      for (const input of field.inputs) {
        if (text) input.setAttribute('aria-invalid', 'true');
        else input.removeAttribute('aria-invalid');
      }
      if (field.group) field.control.toggleAttribute('data-invalid', !!text);
    }
    let titled = false;
    function mark(on) {
      if (on && !document.title.startsWith('Error: ')) { document.title = `Error: ${document.title}`; titled = true; }
      else if (!on && titled) { document.title = document.title.replace(/^Error: /, ''); titled = false; }
    }
    function summarise(title, items) {
      summary.hidden = !title;
      if (errorTitle) mark(!!title);
      if (!title) return;
      const list = el('ul');
      for (const [field, text] of items) {
        const li = el('li'), a = el('a', '', summaryLabels ? `${field.label}: ${text}` : text);
        a.href = `#${field.inputs[0].id}`;
        a.addEventListener('click', (e) => { e.preventDefault(); field.inputs[0].focus(); });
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
    const find = (e) => fields.find((f) => f.inputs.includes(e.target));
    const onInput = (e) => {
      const field = find(e);
      if (!field) return;
      field.edited = true;
      field.server = '';
      if (field.inputs[0].hasAttribute('aria-invalid')) show(field, message(field));
    };
    const onLeave = (e) => {
      const field = find(e);
      if (field?.edited && !field.inputs.includes(e.relatedTarget)) show(field, message(field)); // moving within a group is not leaving it
    };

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
            const field = fields.find((f) => f.name === name);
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
        for (const f of fields) {
          show(f, '');
          f.control.setCustomValidity?.('');
          if (f.hint === null) f.control.removeAttribute('aria-describedby');
          else f.control.setAttribute('aria-describedby', f.hint);
          f.error.remove();
        }
        summary.remove();
        mark(false);
      },
    };
  }
  formCheck.groupMessage = groupMessage;
  window.formCheck = formCheck;
})();
