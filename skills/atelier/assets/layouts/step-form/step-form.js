/* stepForm(form, { rules }) -> { destroy() }. One .step-form__step shows at a time; the last has data-review and
   holds an answer-review list; .step-form__send holds the real submit button. Needs form-check.js and
   answer-review.js. Answers stay in the form's own fields and the step is in the URL hash; nothing is stored.
   Listen for "submit" after calling this: event.defaultPrevented is false only when everything is answered. */
(function () {
  function stepForm(form, { rules = {} } = {}) {
    if (!window.formCheck || !window.answerReview) throw new Error('stepForm: load form-check.js and answer-review.js first');
    const steps = [...form.querySelectorAll('.step-form__step')];
    const review = steps.length - 1;
    const send = form.querySelector('.step-form__send');
    if (steps.some((s) => !s.id) || !('review' in (steps[review]?.dataset ?? {})) || !send) throw new Error('stepForm: every step needs an id, the last one data-review, and the form a .step-form__send');
    const controls = (i) => [...steps[i].querySelectorAll('.form-check__control, .form-check__group')];
    const isGroup = (c) => c.classList.contains('form-check__group');
    const nameOf = (c) => (isGroup(c) ? c.querySelector('input[type="radio"], input[type="checkbox"]')?.name : c.name);
    const names = steps.flatMap((s, i) => controls(i).map(nameOf));
    for (const name of Object.keys(rules)) if (!names.includes(name)) throw new Error(`stepForm: rule for unknown field "${name}"`);

    // A GET form puts its answers in the URL, so read them back from there.
    if (form.method === 'get') {
      const query = new URLSearchParams(location.search);
      for (const field of form.elements) {
        if (!query.has(field.name) || field.type === 'file') continue;
        // a box's value is what it sends, not whether it is ticked
        if (field.type === 'checkbox' || field.type === 'radio') field.checked = query.getAll(field.name).includes(field.value);
        else field.value = query.get(field.name);
      }
    }

    const base = document.title;
    const top = document.createElement('div');
    top.className = 'step-form__top';
    top.innerHTML = '<a class="step-form__back">Back</a><p class="step-form__count"></p>';
    form.prepend(top);
    const [back, count] = top.children;
    const added = [top];
    const checkers = steps.slice(0, review).map((section, i) => {
      const next = document.createElement('button');
      next.type = 'submit';
      next.className = 'step-form__continue form-check__submit';
      next.textContent = 'Continue';
      section.append(next);
      added.push(next);
      const own = controls(i).map(nameOf).filter((name) => rules[name]).map((name) => [name, (value) => rules[name](value, form)]);
      // each message stands alone in the summary, and the tab title says there is something to fix
      return formCheck(section, { rules: Object.fromEntries(own), onSubmit() {}, summaryLabels: false, errorTitle: true });
    });
    const answers = answerReview(steps[review].querySelector('.answer-review'));
    const wasNoValidate = form.noValidate;
    form.noValidate = true;

    let current = 0;
    let returning = false; // came from a Change link: go back to the review, not to the next step
    let changed = null;

    const valid = (i) => controls(i).every((c) => {
      if (isGroup(c)) return !formCheck.groupMessage(c, rules[nameOf(c)], form);
      c.setCustomValidity(rules[c.name]?.(c.value, form) || '');
      return c.validity.valid;
    });
    const firstUnanswered = () => steps.findIndex((s, i) => i !== review && !valid(i));
    const indexOfHash = () => steps.findIndex((s) => `#${s.id}` === location.hash);

    function show(i, focus) {
      current = i;
      steps.forEach((s, j) => { s.hidden = j !== i; });
      send.hidden = i !== review;
      const summary = steps[i].querySelector('.form-check__summary');
      if (summary) summary.hidden = true;
      if (i === review) answers.refresh();
      back.hidden = i === 0;
      if (i) back.href = `#${steps[returning ? review : i - 1].id}`;
      count.textContent = `Step ${i + 1} of ${steps.length}`;
      const heading = steps[i].querySelector('.step-form__question');
      document.title = `${count.textContent}: ${heading.textContent.trim()} · ${base}`;
      heading.tabIndex = -1;
      if (focus) heading.focus();
    }
    function go(i, fromChange = false) {
      returning = fromChange;
      history.pushState({ stepForm: { returning } }, '', `#${steps[i].id}`);
      show(i, true);
    }
    function onward(i) {
      const wasReturning = returning;
      go(i);
      if (wasReturning && i === review) changed?.focus();
    }
    const check = (i) => checkers[i].check();

    const onSubmit = (e) => {
      if (current !== review) {
        e.preventDefault();
        if (check(current)) onward(returning ? review : current + 1);
        return;
      }
      const bad = firstUnanswered();
      if (bad < 0) return;
      e.preventDefault();
      go(bad);
      check(bad);
    };
    const onBack = (e) => { e.preventDefault(); onward(returning ? review : current - 1); };
    const onChange = (e) => {
      e.preventDefault();
      const i = steps.findIndex((s) => s.contains(e.detail.field));
      if (i < 0) throw new Error(`stepForm: "${e.detail.field.id}" is not in any step`);
      changed = e.detail.link;
      go(i, true);
      const { field } = e.detail;
      (field.matches('fieldset') ? field.querySelector('input:checked') || field.querySelector('input') : field).focus();
    };
    const onPop = (e) => {
      const at = location.hash ? indexOfHash() : 0;
      if (at < 0) return;
      returning = Boolean(e.state?.stepForm?.returning);
      const first = firstUnanswered();
      show(!returning && first >= 0 && at > first ? first : at, true);
    };
    form.addEventListener('submit', onSubmit);
    back.addEventListener('click', onBack);
    form.addEventListener('answer-review:change', onChange);
    addEventListener('popstate', onPop);

    const asked = indexOfHash();
    const first = firstUnanswered();
    const start = first >= 0 && asked > first ? first : Math.max(0, asked);
    if (asked >= 0) history.replaceState(null, '', `#${steps[start].id}`);
    show(start, false);

    return {
      destroy() {
        form.removeEventListener('submit', onSubmit);
        form.removeEventListener('answer-review:change', onChange);
        removeEventListener('popstate', onPop);
        checkers.forEach((c) => c.destroy());
        answers.destroy();
        added.forEach((n) => n.remove());
        steps.forEach((s, i) => { s.hidden = i === review; });
        send.hidden = false;
        form.noValidate = wasNoValidate;
        document.title = base;
      },
    };
  }
  window.stepForm = stepForm;
})();
