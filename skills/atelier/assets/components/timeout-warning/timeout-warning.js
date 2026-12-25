/* <timeout-warning warn-s="120" left-s="1800" note="Your answers are saved."></timeout-warning>
   Opens a modal when warn-s seconds of the session remain. "Stay signed in" or Escape restarts the countdown and
   fires "extend"; reaching zero fires "expire" once. The app owns the server: call restart(seconds_left) with what
   it answers. el.clock = () => ms replaces Date.now (tests). */
(function () {
  const RESPOND_MIN_S = 20; // WCAG 2.2.1: at least 20 seconds to ask for more time
  let serial = 0;
  // What is shown and announced: whole minutes, then 20 second steps in the last minute (Home Office research).
  const step = (left_s) => (left_s > 60 ? Math.ceil(left_s / 60) * 60 : Math.ceil(left_s / 20) * 20);
  const unit = (n, name) => (n ? `${n} ${name}${n === 1 ? '' : 's'}` : '');
  const words = (s) => [unit(Math.floor(s / 60), 'minute'), unit(s % 60, 'second')].filter(Boolean).join(' ');

  class TimeoutWarning extends HTMLElement {
    clock = () => Date.now();

    connectedCallback() {
      if (!this.dialog) this.build();
      this.look = () => this.tick();
      // a tab shown again may be part way through a step: read the time afresh
      this.seen = () => { if (document.visibilityState === 'visible') this.shown_s = 0; this.tick(); };
      document.addEventListener('visibilitychange', this.seen);
      // moved in the page: keep the deadline it had
      if (this.deadline_ms === undefined) this.restart();
      else this.tick();
      this.timer = setInterval(this.look, 1000);
    }

    disconnectedCallback() {
      clearInterval(this.timer);
      document.removeEventListener('visibilitychange', this.seen);
    }

    build() {
      const id = `timeout-warning-${++serial}`;
      this.innerHTML = `<dialog class="timeout-warning__dialog" aria-labelledby="${id}-title" aria-describedby="${id}-body">
        <h2 class="timeout-warning__title" id="${id}-title"></h2>
        <div id="${id}-body"><p class="timeout-warning__time"></p><p class="timeout-warning__note"></p></div>
        <button type="button" class="timeout-warning__stay"></button>
        <p class="timeout-warning__live" aria-live="polite"></p>
      </dialog>`;
      const part = (name) => this.querySelector(`.timeout-warning__${name}`);
      [this.dialog, this.heading, this.time, this.note, this.button, this.live] = ['dialog', 'title', 'time', 'note', 'stay', 'live'].map(part);
      this.button.addEventListener('click', () => (this.expired ? this.dialog.close() : this.stay()));
      this.dialog.addEventListener('cancel', (e) => { if (!this.expired) { e.preventDefault(); this.stay(); } });
      // browsers may close on a repeated Escape without "cancel"; that still means stay
      this.dialog.addEventListener('close', () => { if (this.warning && !this.dialog.open) this.stay(); });
    }

    restart(left_s = Number(this.getAttribute('left-s'))) {
      const warn_s = Number(this.getAttribute('warn-s') ?? 120);
      if (!(warn_s >= RESPOND_MIN_S)) throw new RangeError(`timeout-warning: warn-s must be at least ${RESPOND_MIN_S}`);
      if (!(left_s > 0)) throw new RangeError('timeout-warning: needs a positive left-s');
      this.warn_s = warn_s;
      this.deadline_ms = this.clock() + left_s * 1000;
      this.warning = this.expired = false;
      this.shown_s = 0;
      if (this.dialog.open) this.dialog.close();
      this.tick();
    }

    stay() {
      this.restart();
      this.dispatchEvent(new CustomEvent('extend', { bubbles: true }));
    }

    tick() {
      if (this.expired || this.deadline_ms === undefined) return;
      const left_s = Math.ceil((this.deadline_ms - this.clock()) / 1000);
      if (left_s <= 0) return this.expire();
      if (left_s > this.warn_s) return;
      const shown_s = step(left_s);
      if (shown_s === this.shown_s) return;
      this.shown_s = shown_s;
      // on a mark this is the mark; between marks it is the exact time, so it is never overstated
      const phrase = words(left_s);
      const strong = document.createElement('strong');
      strong.className = 'timeout-warning__left';
      strong.textContent = phrase;
      this.time.replaceChildren('You will be signed out in ', strong, '.');
      if (this.warning) { this.live.textContent = `Signed out in ${phrase}.`; return; }
      // opening: the dialog's own description is read, so the live region stays empty
      this.warning = true;
      this.heading.textContent = 'You are about to be signed out';
      this.note.textContent = this.getAttribute('note') || 'Anything you have not saved will be lost.';
      this.button.textContent = 'Stay signed in';
      this.live.textContent = '';
      this.dialog.showModal();
    }

    expire() {
      this.expired = true;
      this.warning = false;
      this.heading.textContent = 'You have been signed out';
      this.time.textContent = 'Your session ended because there was no activity.';
      this.note.textContent = this.getAttribute('expired-note') || 'Sign in again to carry on.';
      this.button.textContent = 'Close';
      if (!this.dialog.open) this.dialog.showModal();
      this.live.textContent = 'You have been signed out.';
      this.dispatchEvent(new CustomEvent('expire', { bubbles: true }));
    }
  }
  customElements.define('timeout-warning', TimeoutWarning);
})();
