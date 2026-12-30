// Records one shot of a web app, one frame at a time, on a clock of its own.
//
//   node record.mjs shots.mjs <shot> --url <address> --out <folder> [--quick] [--size 1600x900] [--scale 1.2] [--fps 30] [--dark]
//
// Writes <out>/<shot>/00000.jpg ... and <out>/<shot>.json: { frames, fps, track: [[x, y, pressed 0-1]], marks: { name: frame } }.
//
// shots.mjs:   export default { search: async h => { await h.open("", "#q"); await h.move("#q", .8); await h.click(); await h.type("newton"); await h.sec(2); } }
// optional:    export const patch = `...`   page code that runs before the app's own, for example a fetch that answers from saved replies.
//              In it, __after(ms, value) is a promise that resolves after ms of film time.
//
// h.open(path, selector)   load url + path and wait until selector exists       h.sec(s)            film for s seconds
// h.move(selector|[x, y], s)   move the pointer                                 h.click()           press and release
// h.type(text, frames)     type, with this many frames for each letter          h.key("Enter")      press Enter
// h.scroll(selector, top, s)   scroll an element smoothly                       h.warm(s)           let s seconds pass, not filmed
// h.until(js)              film until js is true                                h.still(js)         wait until js is true, not filmed
// h.js(code)               run code in the page                                 h.mark(name)        note this frame in the json
//
// Faked: performance.now, requestAnimationFrame, CSS animations and transitions, smooth scrollTo. Not faked: Date and setTimeout.
// Intervals of a second or more are turned off, because they are usually polls.
import { spawn } from "node:child_process";
import { mkdirSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { parseArgs } from "node:util";

const { values: opt, positionals: [file, name] } = parseArgs({ allowPositionals: true, options: {
  url: { type: "string" }, out: { type: "string" }, quick: { type: "boolean" }, dark: { type: "boolean" },
  size: { type: "string", default: "1600x900" }, scale: { type: "string", default: "1.2" }, fps: { type: "string", default: "30" } } });
if (!file || !name || !opt.url || !opt.out) { console.error("usage: node record.mjs shots.mjs <shot> --url <address> --out <folder> [--quick]"); process.exit(2); }
const { default: shots, patch = "" } = await import(pathToFileURL(resolve(file)));
if (!shots[name]) { console.error(`No shot called ${name}. There are: ${Object.keys(shots).join(", ")}`); process.exit(2); }
const [width, height] = opt.size.split("x").map(Number), fps = +opt.fps, step = 1000 / fps, WAIT_MS = 30000;
const out = join(opt.out, name), profile = mkdtempSync(join(tmpdir(), "record-"));
const real = ms => new Promise(r => setTimeout(r, ms));

const clock = `(() => {
  let film = 0; const base = 1e6, live = new Map(), begun = new Map(), later = []; let last = 0, glide = null;
  performance.now = () => base + film;
  window.requestAnimationFrame = f => { live.set(++last, f); return last; };
  window.cancelAnimationFrame = k => live.delete(k);
  const interval = window.setInterval; window.setInterval = (f, ms, ...a) => ms >= 1000 ? 0 : interval(f, ms, ...a);
  window.__after = (ms, value) => new Promise(r => later.push({ at: film + ms, go: () => r(value) }));
  window.__glide = (el, to, ms) => { glide = { el, from: el.scrollTop, to, at: film, ms }; };
  const scroll = Element.prototype.scrollTo;
  Element.prototype.scrollTo = function (o, ...r) { o?.behavior === "smooth" ? __glide(this, o.top ?? this.scrollTop, 900) : scroll.call(this, o, ...r); };
  const ease = k => k < .5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2;
  window.__step = ms => {
    film += ms;
    for (const l of [...later]) if (film >= l.at) { later.splice(later.indexOf(l), 1); l.go(); }
    for (const a of document.getAnimations()) {
      if (!begun.has(a)) { begun.set(a, film - ms); a.pause(); }
      const at = film - begun.get(a); at >= a.effect.getComputedTiming().endTime ? a.finish() : a.currentTime = at;
    }
    if (glide) { const k = Math.min(1, (film - glide.at) / glide.ms); glide.el.scrollTop = glide.from + (glide.to - glide.from) * ease(k); if (k === 1) glide = null; }
    const now = [...live.values()]; live.clear(); for (const f of now) f(base + film);
  };
})();`;

const chrome = spawn(process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--hide-scrollbars", "--force-color-profile=srgb", "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
const browser = await new Promise((yes, no) => {
  let said = ""; chrome.on("error", no); setTimeout(() => no(new Error("Chrome didn't start.")), WAIT_MS).unref();
  chrome.stderr.on("data", d => { said += d; const at = said.match(/ws:\/\/([^/]+)\//); if (at) yes(at[1]); });
});
const page = (await (await fetch(`http://${browser}/json`)).json()).find(t => t.type === "page");
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const waiting = new Map(), errors = [];
ws.onmessage = m => {
  const d = JSON.parse(m.data);
  if (d.id) { const [yes, no] = waiting.get(d.id); waiting.delete(d.id); d.error ? no(new Error(d.error.message)) : yes(d.result); }
  else if (d.method === "Runtime.exceptionThrown") errors.push(d.params.exceptionDetails.exception?.description);
};
const send = (method, params = {}) => new Promise((yes, no) => { waiting.set(++id, [yes, no]); ws.send(JSON.stringify({ id, method, params })); });
const js = async expression => {
  const r = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result.value;
};

let frame = 0, x = width * .6, y = height * .9, pressed = 0; const track = [], marks = {};
const mouse = (type, more = {}) => send("Input.dispatchMouseEvent", { type, x, y, ...more });
const ease = k => k < .5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2;
const film = async count => { for (let k = 0; k < count; k++) {
  await js(`__step(${step})`);
  if (!opt.quick || frame % fps === 0) {
    const { data } = await send("Page.captureScreenshot", { format: "jpeg", quality: 93, optimizeForSpeed: true });
    writeFileSync(join(out, `${String(frame).padStart(5, "0")}.jpg`), Buffer.from(data, "base64"));
  }
  track.push([+x.toFixed(1), +y.toFixed(1), +pressed.toFixed(2)]); pressed = Math.max(0, pressed - .12); frame++;
} };
const place = async selector => {
  const at = await js(`(() => { const r = document.querySelector(${JSON.stringify(selector)})?.getBoundingClientRect(); return r && [r.left + r.width / 2, r.top + r.height / 2]; })()`);
  if (!at) throw new Error(`nothing matches ${selector}`);
  if (at[0] < 0 || at[1] < 0 || at[0] > width || at[1] > height) throw new Error(`${selector} is outside the picture: scroll to it first`);
  return at;
};
const wait = async (code, between) => { for (const end = Date.now() + WAIT_MS; !await js(`!!(${code})`);) { if (Date.now() > end) throw new Error(`never became true: ${code}`); await between(); } };
const h = {
  js, sec: s => film(Math.round(s * fps)), mark: k => { marks[k] = frame; },
  open: async (path, selector) => {
    await send("Page.navigate", { url: opt.url + path });
    await wait(`document.querySelector(${JSON.stringify(selector)})`, () => real(100)); await js("document.fonts.ready.then(() => 1)");
  },
  warm: async s => { for (let k = 0; k < s * fps; k++) await js(`__step(${step})`); },
  move: async (to, s) => {
    const [a, b] = Array.isArray(to) ? to : await place(to), x0 = x, y0 = y, n = Math.max(1, Math.round(s * fps));
    for (let k = 1; k <= n; k++) { x = x0 + (a - x0) * ease(k / n); y = y0 + (b - y0) * ease(k / n); await mouse("mouseMoved"); await film(1); }
  },
  click: async () => {
    pressed = 1; marks[`click${frame}`] = frame;
    await mouse("mousePressed", { button: "left", clickCount: 1 }); await mouse("mouseReleased", { button: "left", clickCount: 1 }); await real(100); await film(1);
  },
  type: async (text, frames = 2) => { for (const c of text) { await send("Input.insertText", { text: c }); await real(30); await film(frames); } },
  key: async key => {
    if (key !== "Enter") throw new Error("only Enter is supported");
    const k = { key, code: key, windowsVirtualKeyCode: 13 };  // without text, forms ignore it
    await send("Input.dispatchKeyEvent", { type: "keyDown", text: "\r", ...k }); await send("Input.dispatchKeyEvent", { type: "keyUp", ...k }); await real(100);
  },
  scroll: async (selector, top, s) => { await js(`__glide(document.querySelector(${JSON.stringify(selector)}), ${top}, ${s * 1000})`); await film(Math.round(s * fps)); },
  until: code => wait(code, async () => { await real(30); await film(1); }), still: code => wait(code, () => real(60)),
};

let failed = null;
try {
  mkdirSync(out, { recursive: true });
  for (const f of readdirSync(out)) if (/^\d{5}\.jpg$/.test(f)) rmSync(join(out, f));  // only frames of an earlier run
  await send("Runtime.enable"); await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: +opt.scale, mobile: false });
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: opt.dark ? "dark" : "light" }] });
  await send("Page.addScriptToEvaluateOnNewDocument", { source: clock + patch });
  await shots[name](h);
  writeFileSync(`${out}.json`, JSON.stringify({ frames: frame, fps, track, marks }));
} catch (e) { failed = e; }
console.log(`${name}: ${frame} frames`); if (errors.length) console.log("Errors in the page:", errors.slice(0, 3));
if (failed) console.error(`FAILED at frame ${frame}: ${failed.message}`);
chrome.once("exit", () => { rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); process.exit(failed ? 1 : 0); });
chrome.kill();
