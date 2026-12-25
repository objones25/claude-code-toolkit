/* <tally-counter label="Builds shipped" digits="5" value="128" button="Count one" sound>
   el.value = 130, el.increment(n). Wheels roll with a carry. 'change' event detail = {value} (button presses only).
   Needs ../../assets/instrument.js and tally-counter.css. */
(function () {
  const add = (tag, cls, parent) => { const n = document.createElement(tag); n.className = cls; parent.append(n); return n; };
  let audio;

  // a short burst of decaying noise; browsers only allow sound after the user has interacted
  function click() {
    if (!navigator.userActivation?.hasBeenActive) return;
    audio ??= new AudioContext();
    const buffer = audio.createBuffer(1, Math.round(audio.sampleRate * 0.015), audio.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < data.length; i++) data[i] = (Math.random() * 2 - 1) * (1 - i / data.length) ** 4 * 0.2;
    const source = audio.createBufferSource();
    source.buffer = buffer;
    source.connect(audio.destination);
    source.start();
  }

  class TallyCounter extends HTMLElement {
    connectedCallback() {
      if (this.wheels) return;
      this.classList.add('tally-counter');
      this.n = Number(this.getAttribute('digits')) || 4;
      const label = this.getAttribute('label') || 'Count';
      this.setAttribute('role', 'group');
      this.setAttribute('aria-label', label);
      add('span', 'tally-counter__label', this).textContent = label;
      this.housing = add('span', 'tally-counter__housing', this);
      this.housing.setAttribute('aria-hidden', 'true');
      this.wheels = Array.from({ length: this.n }, () => {
        const strip = add('span', 'tally-counter__strip', add('span', 'tally-counter__wheel', this.housing));
        for (let i = 0; i < 20; i++) add('span', 'tally-counter__digit', strip).textContent = i % 10;
        return { strip, digit: 0 };
      });
      this.real = add('span', 'tally-counter__text', this);
      const press = this.getAttribute('button');
      if (press !== null) {
        const button = add('button', 'tally-counter__button', this);
        button.type = 'button';
        button.textContent = press || 'Count';
        button.onclick = () => { this.increment(); this.dispatchEvent(new CustomEvent('change', { bubbles: true, detail: { value: this.value } })); };
      }
      this.twin = instrument.twin(this, 3000);
      instrument.upgrade(this, 'value');
      if (this.count === undefined) this.count = this.check(this.getAttribute('value') ?? 0);
      this.roll(this.count, true);
    }
    check(v) {
      const n = Number(v), digits = this.n ?? (Number(this.getAttribute('digits')) || 4);
      if (!Number.isInteger(n) || n < 0 || n >= 10 ** digits) throw new RangeError(`tally-counter: ${v} does not fit ${digits} wheels`);
      return n;
    }
    get value() { return this.count; }
    set value(v) {
      const next = this.check(v), before = this.count;
      this.count = next;
      if (!this.wheels || next === before) return;
      this.roll(next, false, next > before);
      this.twin.say(this.real.textContent);
    }
    increment(by = 1) {
      const before = this.count;
      this.value = before + by;
      if (this.count === before || instrument.still(this)) return;
      this.housing.animate([{ translate: '0 0' }, { translate: '0 2px' }, { translate: '0 0' }], { duration: 90 });
      if (this.hasAttribute('sound')) click();
    }
    roll(value, jump, up = true) {
      this.real.textContent = `${this.getAttribute('label') || 'Count'}: ${value}`;
      const css = getComputedStyle(this);
      const duration = parseFloat(css.getPropertyValue('--dur-3')) || 0, easing = css.getPropertyValue('--ease-out').trim() || 'ease-out';
      const still = jump || instrument.still(this);
      const text = String(value).padStart(this.n, '0');
      this.wheels.forEach((wheel, i) => {
        const digit = Number(text[i]), from = wheel.digit;
        if (digit === from && !still) return;
        wheel.digit = digit;
        const at = (k) => ({ translate: `0 ${-k * 5}%` }); // 20 faces on the strip
        wheel.strip.getAnimations().forEach((a) => a.cancel());
        wheel.strip.style.translate = at(digit).translate;
        if (still) return;
        // up rolls 9 -> 0 onward into the second set of faces; down rolls back the same way
        const start = up || from >= digit ? from : from + 10, end = up && digit < from ? digit + 10 : digit;
        wheel.strip.animate([at(start), at(end)], { duration, easing, delay: (this.n - 1 - i) * 60, fill: 'backwards' });
      });
    }
  }
  customElements.define('tally-counter', TallyCounter);
})();
