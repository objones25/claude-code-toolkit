/* answerReview(dl) -> { refresh(), destroy() }
   Each .answer-review__row with data-for="<id of a field or fieldset>" shows that field's current answer.
   Its Change link goes to the field, with a way back to the same link. Rows without data-for stay as written.
   Cancelable event "answer-review:change" on the list, detail { field, link }: a host that handles the journey
   itself (step-form) calls preventDefault(). */
(function () {
  function read(field) {
    if (field.matches('fieldset')) return [...field.querySelectorAll('input:checked')].map((i) => i.labels[0]?.textContent.trim() || i.value).join(', ');
    if (field.type === 'checkbox') return field.checked ? 'Yes' : 'No';
    if (field.type === 'file') return [...field.files].map((f) => f.name).join(', ');
    if (field.type === 'password') return field.value ? 'Entered' : '';
    if (field.tagName === 'SELECT') return field.value ? [...field.selectedOptions].map((o) => o.textContent.trim()).join(', ') : '';
    if (field.type === 'date' && field.value) return new Date(`${field.value}T00:00`).toLocaleDateString(document.documentElement.lang || undefined, { day: 'numeric', month: 'long', year: 'numeric' });
    return field.value.trim();
  }
  function find(row) {
    const field = document.getElementById(row.dataset.for);
    if (!field) throw new Error(`answerReview: no field with id "${row.dataset.for}"`);
    return field;
  }

  function answerReview(list) {
    let leave = null; // removes the way back that is currently showing
    const refresh = () => {
      for (const row of list.querySelectorAll('.answer-review__row[data-for]')) row.querySelector('.answer-review__value').textContent = read(find(row)) || 'Not provided';
    };
    const onClick = (e) => {
      const link = e.target.closest('.answer-review__change');
      const row = link?.closest('.answer-review__row[data-for]');
      if (!row) return;
      e.preventDefault();
      const field = find(row);
      if (!list.dispatchEvent(new CustomEvent('answer-review:change', { bubbles: true, cancelable: true, detail: { field, link } }))) return;
      leave?.();
      const back = document.createElement('button');
      back.type = 'button';
      back.className = 'answer-review__return';
      back.textContent = 'Back to your answers';
      const done = () => { leave(); refresh(); link.focus(); };
      const enter = (ev) => { if (ev.key === 'Enter' && !ev.isComposing && !ev.target.matches('textarea, button, a')) { ev.preventDefault(); done(); } };
      leave = () => { back.remove(); field.removeEventListener('keydown', enter); leave = null; };
      back.addEventListener('click', done);
      field.addEventListener('keydown', enter);
      field.after(back);
      (field.matches('fieldset') ? field.querySelector('input:checked') || field.querySelector('input, select, textarea') : field).focus();
    };
    list.addEventListener('click', onClick);
    refresh();
    return { refresh, destroy() { list.removeEventListener('click', onClick); leave?.(); } };
  }
  window.answerReview = answerReview;
})();
