// The controls in the corner of the brain: the whole brain, back, forward, out and in, with a small brain that shows where you are.
// Pages are addresses after #, and an empty one is the start. Going back to a page also goes back to where you had moved to on it.
import { outline } from "./brain.js";

const STEP = 1.6, HELD_STEP = 1.06, HELD_MS = 30, HOLD_AFTER_MS = 350, KEY_TURN_PX = 70;
const MOVES = [["back", "Back", "\u2318[", "M16 10H4m5-5-5 5 5 5"], ["forward", "Forward", "\u2318]", "M4 10h12m-5-5 5 5-5 5"], ["out", "Zoom out", "\u2212", "M4 10h12"], ["in", "Zoom in", "+", "M4 10h12M10 4v12"]];

export function makeMoves(box, name) {
  box.innerHTML = `<button type="button" data-move="whole" title="Back to the whole brain (0)" aria-label="Back to the whole brain"><svg viewBox="0 0 36 28" aria-hidden="true"><path d="${outline()}"/><circle r="3.5"/></svg></button>`
    + MOVES.map(([k, t, keys, d]) => `<button type="button" data-move="${k}" title="${t} (${keys})" aria-label="${t}"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="${d}"/></svg></button>`).join("") + "<a hidden></a>";
  const dot = box.querySelector("circle"), here = box.querySelector("a"), button = k => box.querySelector(`[data-move=${k}]`);
  const step = history.state?.step ?? 0, trail = { at: step, end: step, places: [] };
  let brain = null, route = null, looking = { exploring: false };
  const atStart = () => location.hash.length < 2;

  function show() {
    const off = { whole: atStart() && !looking.exploring, back: trail.at === 0, forward: trail.at === trail.end, out: looking.farthest, in: looking.nearest };
    // Not disabled, which would take the keyboard's place away from under it.
    for (const [k, v] of Object.entries(off)) button(k).setAttribute("aria-disabled", !!v);
    dot.style.opacity = looking.spot ? 1 : 0;
    if (looking.spot) dot.style.transform = `translate(${looking.spot[0]}px,${looking.spot[1]}px)`;
    here.hidden = looking.area === undefined;
    if (!here.hidden) { const l = name({ area: looking.area }); here.innerHTML = l.text; here.href = l.href; }
  }
  function move(kind) {
    if (button(kind).getAttribute("aria-disabled") === "true") return;
    if (kind === "back") history.back();
    if (kind === "forward") history.forward();
    if (kind === "in" || kind === "out") brain.zoom(kind === "in" ? STEP : 1 / STEP);
    if (kind === "whole") atStart() ? route() : location.hash = "";
  }

  // Zooming goes on for as long as its button is held.
  let timer = 0;
  box.onpointerdown = e => {
    const b = e.target.closest("[data-move=in], [data-move=out]");
    if (!b || e.button) return;
    b.setPointerCapture(e.pointerId);
    move(b.dataset.move);
    const more = () => { brain.zoom(b.dataset.move === "in" ? HELD_STEP : 1 / HELD_STEP); timer = setTimeout(more, HELD_MS); };
    timer = setTimeout(more, HOLD_AFTER_MS);
  };
  box.onpointerup = box.onpointercancel = box.onlostpointercapture = () => clearTimeout(timer);
  box.onclick = e => {
    const b = e.target.closest("[data-move]");
    if (b && (e.detail === 0 || !/^(in|out)$/.test(b.dataset.move))) move(b.dataset.move); // a press on those has already moved it
  };
  addEventListener("keydown", e => {
    if (e.target.closest?.("input, textarea, select, [contenteditable]") || document.querySelector("dialog[open]") || e.shiftKey && e.metaKey) return;
    if (e.metaKey && !e.altKey && (e.key === "[" || e.key === "]")) { e.preventDefault(); return move(e.key === "[" ? "back" : "forward"); }
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    const kind = { "+": "in", "=": "in", "-": "out", "0": "whole" }[e.key], way = { ArrowLeft: [1, 0], ArrowRight: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[e.key];
    if (kind) { e.preventDefault(); move(kind); }
    if (way && e.target === box.parentElement) { e.preventDefault(); brain.turn(...way.map(v => v * KEY_TURN_PX)); } // elsewhere the arrows scroll the text
  });

  return {
    box,
    moved(v) { looking = v; show(); },
    // draw() shows the page of the present address, and may return a promise.
    start(b, draw) {
      brain = b; route = draw;
      history.replaceState({ step: trail.at }, "");
      addEventListener("hashchange", async () => {
        trail.places[trail.at] = brain.place();
        if (history.state) trail.at = history.state.step;
        else { trail.end = ++trail.at; trail.places.length = trail.at; history.replaceState({ step: trail.at }, ""); } // a new page has no step yet, and ends any way forward
        show();
        const step = trail.at, place = trail.places[step];
        await route();
        if (place && step === trail.at) brain.revisit(place);
      });
      show(); route();
    },
  };
}
