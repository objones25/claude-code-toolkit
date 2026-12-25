// From the brain-map skill. A brain drawn in ink: every neuron is a piece, every star a layout built from pieces and every
// fibre a dependency found in the code. The folds are decoration.
// Changed here: a star is a piece too, so it is named like one; repaint() redraws after a theme or font change.
// Coordinates: x runs back to front, y up, z out through one side of the head.
const REST_MS = 25000; // it stops turning when nobody has touched it for this long, to save power
const FIBRES_AT_REST = 1200;
const IMPULSES = 12, IMPULSE_MS = 2400;
const GROW_MS = 1500;
const ZOOM_MIN = .8, ZOOM_MAX = 10; // by hand: any closer and there is little left to see. A small topic may bring you closer
const TOPICS_NAMED = 40, IDEAS_NAMED = 110; // with this many or fewer in view, they are named instead of what holds them, as far as there is room
const NAMED_MAX = 40;
const HAND = .78, CAMERA = .92; // how much of the way is left after each step: quick under the hand, slower when it flies somewhere
const still = matchMedia("(prefers-reduced-motion: reduce)");

function surface(x, y, z) {
  const k = 1 / Math.hypot(x / 1.32, y, z / .98);
  const temporal = 1 + .17 * Math.exp(-((x - .3) ** 2 + (y + .5) ** 2 + (Math.abs(z) - .78) ** 2) / .13);
  const fissure = y > -.25 ? 1 - .26 * Math.exp(-((z / .09) ** 2)) : 1;
  const r = k * temporal * fissure;
  return [x * r, y * r * (y < 0 ? .68 : .96) * (1 - .1 * Math.max(0, x) ** 2), z * r];
}

function onSphere(i, n) { // evenly spread directions
  const y = 1 - 2 * (i + .5) / n, r = Math.sqrt(1 - y * y), a = i * 2.399963;
  return [Math.cos(a) * r, y, Math.sin(a) * r];
}

const folds = (() => { // [x, y, z, normal x, normal y, normal z] for each dot
  const dots = [], n = 90000;
  for (let i = 0; i < n; i++) {
    const d = onSphere(i, n), p = surface(...d), [a, b, c] = p.map(v => v * 8.5);
    const wave = Math.sin(a + 1.8 * Math.sin(b * 1.1 + .5)) + Math.sin(b * 1.3 + 1.7 * Math.sin(c * 1.2 + 1)) + Math.sin(c * 1.2 + 1.6 * Math.sin(a * .9 + 2));
    if ([-1.25, 0, 1.25].some(level => Math.abs(wave - level) < .13)) dots.push([...p, ...d]);
  }
  for (let i = 0; i < 9000; i++) { // cerebellum, with its fine level stripes
    const d = onSphere(i, 9000);
    if (Math.abs(Math.sin(d[1] * 17 + d[0] * 2)) < .22) dots.push([-.8 + d[0] * .42, -.66 + d[1] * .29, d[2] * .6, ...d]);
  }
  for (let i = 0; i < 700; i++) { // brain stem
    const t = (i % 50) / 50, a = Math.floor(i / 50) / 14 * 2 * Math.PI, r = .16 - .05 * t;
    dots.push([-.26 - .2 * t + Math.cos(a) * r, -.6 - .62 * t, Math.sin(a) * r, Math.cos(a), 0, Math.sin(a)]);
  }
  return dots;
})();

const noise = n => { const s = Math.sin(n * 127.1) * 43758.5453; return s - Math.floor(s) - .5; };

const add = (a, b, k) => a.map((v, i) => v + k * b[i]);
const onto = (dir, depth) => { const s = Math.hypot(...dir) || 1; return surface(...dir.map(v => v / s)).map(v => v * depth); };

// The brain from the side in a 36 by 28 box, for the small one beside the controls.
export const small = ([x, y]) => [17 + x * 11.5, 13 - y * 11.5];
export const outline = () => "M" + Array.from({ length: 48 }, (_, i) => small(surface(Math.cos(i * Math.PI / 24), Math.sin(i * Math.PI / 24), .35)).map(v => v.toFixed(1))).join("L") + "Z";

// Every area has its own part of the surface, every topic a spot in it, and insights gather around their topic.
function place(nodes, links) {
  const born = nodes.filter(n => n.basis), rest = nodes.filter(n => !n.basis);
  const areas = [...new Set(rest.map(n => n.area))], spots = Math.ceil(areas.length * 1.35); // skips the underside
  const spread = Math.min(.9, 1.75 / Math.sqrt(areas.length));
  const at = new Map();
  areas.forEach((a, i) => {
    const centre = onSphere(i, spots), topics = [...new Set(rest.filter(n => n.area === a).map(n => n.topic))];
    const side = Math.abs(centre[1]) > .9 ? [1, 0, 0] : [0, 1, 0]; // two directions along the surface here
    const u = [centre[1] * side[2] - centre[2] * side[1], centre[2] * side[0] - centre[0] * side[2], centre[0] * side[1] - centre[1] * side[0]];
    const v = [centre[1] * u[2] - centre[2] * u[1], centre[2] * u[0] - centre[0] * u[2], centre[0] * u[1] - centre[1] * u[0]];
    at.set("area" + a, onto(centre, 1));
    topics.forEach((t, k) => {
      const r = topics.length > 1 ? spread * Math.sqrt((k + .5) / topics.length) : 0, turn = k * 2.399963;
      const dir = add(add(centre, u, r * Math.cos(turn)), v, r * Math.sin(turn));
      at.set("topic" + t, onto(dir, 1));
      const mine = rest.filter(n => n.topic === t), wide = .62 * spread / Math.sqrt(topics.length);
      mine.forEach((n, m) => {
        const q = wide * Math.sqrt((m + .5) / mine.length) * 1.3, w = m * 2.399963 + k;
        n.p = onto(add(add(dir, u, q * Math.cos(w)), v, q * Math.sin(w)), .97 + .1 * noise(m * 7.7 + k));
      });
    });
  });
  // A new thought sits deeper in, between the ideas it came from.
  const byId = new Map(nodes.map(n => [n.id, n]));
  born.forEach((n, i) => { n.p = [0, 1, 2].map(k => .74 * n.basis.reduce((t, b) => t + byId.get(b).p[k], 0) / n.basis.length + .12 * noise(i * 5 + k)); });
  return at;
}

export function makeBrain(canvas, board, nodes, links, { pick, hover, name, moved, controls }) {
  const ctx = canvas.getContext("2d"), byId = new Map(nodes.map(n => [n.id, n]));
  links = links.map(l => ({ a: byId.get(l.src), b: byId.get(l.dst) }));
  nodes.forEach(n => { n.size = 2.4; });
  links.forEach(l => { l.a.size = Math.min(7, l.a.size + .5); l.b.size = Math.min(7, l.b.size + .5); });
  const at = place(nodes, links), REST = { pitch: .16, zoom: 1, dx: 0, dy: 0 };
  let yaw = -.45, { pitch, zoom, dx, dy } = REST, aim = null, focus = null, lit = new Set(), part = null, names = [], over = null, leaders = [];
  let exploring = false, homeZoom = 1, spin = null, given = [], level = "area", relabelled = 0, told = "", corner = [0, 0, 0, 0];
  let W = 0, H = 0, ink = "#000", paper = "#fff", raf = 0, touched = performance.now(), drag = null, before = 0, born = 0;

  const sizes = new Map(); // insights in each area and topic
  nodes.forEach(n => { if (!n.basis) for (const k of ["area" + n.area, "topic" + n.topic]) sizes.set(k, (sizes.get(k) || 0) + 1); });
  const bySize = kind => [...new Set(nodes.filter(n => !n.basis).map(n => n[kind]))].sort((a, b) => sizes.get(kind + b) - sizes.get(kind + a)).map(id => ({ [kind]: id, p: at.get(kind + id) }));
  const areas = bySize("area"), topics = bySize("topic"), biggest = [...nodes].sort((a, b) => b.size - a.size);

  const scale = (z = zoom) => Math.min(W * .34, H * .44) * z;
  const project = ([x, y, z], v = { yaw, pitch, zoom, dx, dy }) => {
    const cx = x * Math.cos(v.yaw) + z * Math.sin(v.yaw), cz = z * Math.cos(v.yaw) - x * Math.sin(v.yaw);
    const s = scale(v.zoom), k = 1 + .12 * (y * Math.sin(v.pitch) + cz * Math.cos(v.pitch));
    return [W / 2 + cx * s * k - v.dx * s, H * .47 - (y * Math.cos(v.pitch) - cz * Math.sin(v.pitch)) * s * k - v.dy * s, y * Math.sin(v.pitch) + cz * Math.cos(v.pitch)];
  };
  const facing = p => {
    const turn = Math.atan2(-p[0], p[2]), near = yaw + Math.atan2(Math.sin(turn - yaw), Math.cos(turn - yaw));
    return { yaw: near, pitch: Math.max(-.35, Math.min(.6, .7 * Math.atan2(p[1], Math.hypot(p[0], p[2])))), zoom: 1, dx: 0, dy: 0 };
  };
  const closeUp = (p, zoom) => { // facing it, and moved so that it is in the middle
    const v = { ...facing(p), zoom }, q = project(p, v), s = scale(zoom);
    return { ...v, dx: (q[0] - W / 2) / s, dy: (q[1] - H * .47) / s };
  };

  /* Moving by hand. The surface stays under the pointer, and any of this counts as exploring once it leaves the view of the page. */
  function explore(to) {
    exploring = Math.abs(Math.log(to.zoom / homeZoom)) > .1 || !!part?.close;
  }
  const turned = (v, x, y) => { // by this many pixels
    const s = scale(v.zoom), want = v.pitch + .9 * y / s, pitch = Math.max(-1, Math.min(1.2, want));
    const rest = v.zoom > 1.3 ? (want - pitch) / .9 : 0; // where it can't tilt further, it slides
    return { ...v, yaw: v.yaw + .9 * x / s, pitch, dy: Math.max(-1, Math.min(1, v.dy - rest)) };
  };
  const zoomed = (v, by, x = W / 2, y = H * .47) => { // keeps what is at x, y where it is, and comes back to the middle on the way out
    const zoom = Math.max(ZOOM_MIN, Math.min(Math.max(ZOOM_MAX, v.zoom), v.zoom * by)), move = 1 / scale(v.zoom) - 1 / scale(zoom);
    if (zoom >= v.zoom) return { ...v, zoom, dx: v.dx + (x - W / 2) * move, dy: v.dy + (y - H * .47) * move };
    const left = Math.max(0, zoom - 1) / Math.max(.001, v.zoom - 1);
    return { ...v, zoom, dx: v.dx * Math.min(1, left), dy: v.dy * Math.min(1, left) };
  };
  function steer(change, ...by) {
    spin = null;
    aim = { ...change(aim || { yaw, pitch, zoom, dx, dy }, ...by), pace: HAND };
    explore(aim);
    wake();
  }

  /* Names. A page gives its own; while exploring, they follow from how much is in view. */
  const tags = new Map();
  function tag(l) {
    const known = tags.get(l.href);
    if (known) { known.gone = 0; return known; }
    const el = document.createElement("a");
    el.href = l.href; el.tabIndex = -1; el.draggable = false; el.innerHTML = l.text;
    board.append(el);
    const t = { el, w: el.offsetWidth, h: el.offsetHeight, drop: l.idea ? 12 : -el.offsetHeight / 2, gone: 0, // an insight's name goes under its neuron
      p: l.idea ? byId.get(l.idea).p : at.get(l.topic !== undefined ? "topic" + l.topic : "area" + l.area) };
    tags.set(l.href, t);
    return t;
  }
  function inView() {
    const seen = q => q[2] > .12 && q[0] > 0 && q[0] < W && q[1] > 0 && q[1] < H, slack = l => l === level ? 1.3 : 1; // so names don't flicker at the edge
    const ideas = biggest.filter(n => n.at && seen(n.at));
    if (ideas.length <= IDEAS_NAMED * slack("idea")) { level = "idea"; return ideas.map(n => ({ idea: n.id })); }
    const near = topics.filter(t => seen(project(t.p)));
    level = near.length <= TOPICS_NAMED * slack("topic") ? "topic" : "area";
    return level === "topic" ? near : areas;
  }
  function relabel(now) {
    relabelled = now;
    const r = canvas.getBoundingClientRect(), c = controls.getBoundingClientRect();
    corner = [c.left - r.left, c.top - r.top, c.width, c.height]; // grows with the name beside the buttons
    names = (exploring && !focus ? inView().slice(0, NAMED_MAX).map(l => ({ ...l, ...name(l) })) : given).map(tag);
    const kept = new Set(names);
    for (const [k, t] of tags) if (!kept.has(t)) {
      t.el.classList.remove("on");
      t.gone ||= now;
      if (now - t.gone > 300) { t.el.remove(); tags.delete(k); } // once it has faded
    }
  }
  // Says where the view is, when that changes.
  function tell() {
    const v = aim || { zoom }, away = exploring || !!focus || !!part?.close;
    let here = null, reach = Infinity;
    if (away) for (const n of biggest) if (n.at && n.at[2] > 0) { const d = Math.hypot(n.at[0] - W / 2, n.at[1] - H * .47); if (d < reach) { here = n; reach = d; } }
    const spot = here && small(here.p).map(x => Math.round(x)), says = { exploring, area: exploring && !focus && level !== "area" ? here?.area : undefined, spot, nearest: v.zoom >= ZOOM_MAX - .01, farthest: v.zoom <= ZOOM_MIN + .01 };
    if (JSON.stringify(says) !== told) { told = JSON.stringify(says); moved(says); }
  }

  // Names stand at their place on the near side. The most important come first, and one that would cover another is left out.
  function writeNames() {
    const taken = [corner];
    for (const n of names) {
      const q = project(n.p), x = q[0] - n.w / 2, y = q[1] + n.drop;
      const fits = q[2] > .12 && x > 4 && y > 4 && x + n.w < W - 4 && y + n.h < H - 4
        && !taken.some(t => x < t[0] + t[2] + 6 && t[0] < x + n.w + 6 && y < t[1] + t[3] + 2 && t[1] < y + n.h + 2);
      if (fits) taken.push([x, y, n.w, n.h]);
      n.el.style.transform = `translate(${x}px,${y}px)`;
      n.el.classList.toggle("on", fits && !lit.size);
    }
  }

  const within = n => part && (part.topic !== undefined ? n.topic === part.topic : n.area === part.area);
  const bend = l => [l.a.p, l.a.p.map((v, k) => (v + l.b.p[k]) * .33), l.b.p].map(p => project(p)); // through the middle, like white matter
  function fibre(l) {
    const [a, c, b] = bend(l);
    ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.quadraticCurveTo(c[0], c[1], b[0], b[1]); ctx.stroke();
  }
  function impulse(l, time, size) {
    const [a, c, b] = bend(l), t = time % 1, u = 1 - t;
    ctx.beginPath(); ctx.arc(u * u * a[0] + 2 * u * t * c[0] + t * t * b[0], u * u * a[1] + 2 * u * t * c[1] + t * t * b[1], size, 0, 7); ctx.fill();
  }
  function star(x, y, reach) {
    ctx.beginPath();
    for (let k = 0; k < 4; k++) { const a = k * Math.PI / 4, m = k % 2 ? .55 : 1; ctx.moveTo(x - Math.cos(a) * reach * m, y - Math.sin(a) * reach * m); ctx.lineTo(x + Math.cos(a) * reach * m, y + Math.sin(a) * reach * m); }
    ctx.stroke();
  }

  function frame(now) {
    raf = 0;
    if (!canvas.isConnected) return;
    const step = Math.min(50, now - before) / 16; before = now;
    born ||= now;
    const grown = still.matches ? 1 : Math.min(1, (now - born) / GROW_MS); // drawn from back to front when it first appears
    if (aim) {
      const ease = still.matches ? 1 : 1 - (aim.pace || CAMERA) ** step;
      yaw += (aim.yaw - yaw) * ease; pitch += (aim.pitch - pitch) * ease; zoom += (aim.zoom - zoom) * ease; dx += (aim.dx - dx) * ease; dy += (aim.dy - dy) * ease;
      if (Math.abs(aim.yaw - yaw) + Math.abs(aim.pitch - pitch) + Math.abs(aim.zoom - zoom) + Math.abs(aim.dx - dx) + Math.abs(aim.dy - dy) < .002) aim = null;
    } else if (spin) { // it runs on a little after a throw
      ({ yaw, pitch, dy } = turned({ yaw, pitch, zoom, dx, dy }, spin.x * step, spin.y * step));
      spin.x *= .94 ** step; spin.y *= .94 ** step;
      if (Math.hypot(spin.x, spin.y) < .15) spin = null;
    } else if (!focus && !part && !exploring && !drag && !still.matches && !board.matches(":hover") && !canvas.matches(":hover")) yaw += .0011 * step;

    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = ctx.strokeStyle = ink;
    const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch), shades = [[], [], []];
    for (const d of folds) {
      const face = d[4] * sp + (d[5] * cy - d[3] * sy) * cp;
      if (face > .04 && d[0] < 3 * grown - 1.5) shades[face > .55 ? 2 : face > .25 ? 1 : 0].push(d);
    }
    shades.forEach((dots, i) => {
      ctx.globalAlpha = [.5, .34, .22][i] * (focus ? .55 : 1);
      for (const d of dots) { const q = project(d); ctx.fillRect(q[0], q[1], 1.3, 1.3); }
    });

    ctx.lineWidth = .8; ctx.globalAlpha = (focus || part?.close ? .05 : .16) * grown;
    for (let i = 0; i < Math.min(links.length, FIBRES_AT_REST); i++) fibre(links[i]);
    if (!focus && !part?.close && !still.matches && grown === 1 && links.length) for (let k = 0; k < IMPULSES; k++) {
      const time = now / IMPULSE_MS + k * .37, pick = Math.floor((noise(Math.floor(time) * 13 + k) + .5) * Math.min(links.length, FIBRES_AT_REST));
      ctx.globalAlpha = .75 * Math.sin(Math.PI * (time % 1)); impulse(links[pick], time, 2);
    }
    const live = over || focus;
    if (live) {
      ctx.lineWidth = 1.6; ctx.globalAlpha = .9;
      links.forEach((l, i) => { if (l.a === live || l.b === live) { fibre(l); if (!still.matches) impulse(l, now / 1900 + i * .37, 3); } });
    }
    const near = new Set(live ? links.flatMap(l => l.a === live ? [l.b] : l.b === live ? [l.a] : []) : []);
    for (const n of nodes) {
      const q = n.at = project(n.p), front = q[2] > -.1, strong = n === live || near.has(n) || lit.has(n) || (!focus && !lit.size && within(n));
      ctx.globalAlpha = (strong ? 1 : focus || lit.size || part ? .16 : front ? .62 : .2) * grown;
      if (n.basis) { ctx.lineWidth = strong ? 2 : 1.4; star(q[0], q[1], (n === live ? 15 : 8) * (front ? 1 : .7)); if (n !== live) continue; }
      ctx.beginPath(); ctx.arc(q[0], q[1], n === live ? 9 : n.size * (strong ? 1.35 : 1) * (front ? 1 : .7), 0, 7);
      ctx.fillStyle = strong || !front ? ink : paper; ctx.fill();
      if (front && !strong) { ctx.lineWidth = 1.2; ctx.stroke(); }
      ctx.fillStyle = ink;
    }
    ctx.lineWidth = 1; ctx.globalAlpha = .75;
    const frameAt = canvas.getBoundingClientRect();
    for (const { node, el, left } of leaders) {
      const r = el.getBoundingClientRect();
      if (!r.width || getComputedStyle(el).visibility === "hidden") continue; // a narrow window or an open search hides them
      const x = (left ? r.right + 6 : r.left - 6) - frameAt.left, y = r.top + 10 - frameAt.top;
      ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + (left ? 16 : -16), y); ctx.lineTo(node.at[0], node.at[1]); ctx.stroke();
    }
    if (now - relabelled > 120 && (exploring || tags.size > names.length)) relabel(now);
    writeNames();
    tell();
    ctx.globalAlpha = 1;
    if (aim || drag || spin || tags.size > names.length || (!still.matches && now - touched < REST_MS && !document.hidden)) wake(false);
  }
  function wake(touch = true) {
    if (touch) touched = performance.now();
    if (!raf) raf = requestAnimationFrame(frame);
  }
  const fit = () => {
    const r = canvas.getBoundingClientRect(), dpr = devicePixelRatio || 1, css = getComputedStyle(canvas);
    W = r.width; H = r.height; canvas.width = W * dpr; canvas.height = H * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ink = css.color; paper = css.backgroundColor;
    wake();
  };
  new ResizeObserver(fit).observe(canvas);
  fit();

  const under = e => {
    let best = null, reach = 14;
    for (const n of nodes) if (n.at && n.at[2] > -.1) { const d = Math.hypot(n.at[0] - e.offsetX, n.at[1] - e.offsetY); if (d < reach) { best = n; reach = d; } }
    return best;
  };
  canvas.onpointerdown = e => { drag = { x: e.clientX, y: e.clientY, moved: 0, at: e.timeStamp, vx: 0, vy: 0 }; aim = spin = null; canvas.setPointerCapture(e.pointerId); wake(); };
  canvas.onpointermove = e => {
    if (drag) {
      const x = e.clientX - drag.x, y = e.clientY - drag.y, ms = Math.max(1, e.timeStamp - drag.at), k = Math.min(1, ms / 40);
      ({ yaw, pitch, dy } = turned({ yaw, pitch, zoom, dx, dy }, x, y));
      drag = { x: e.clientX, y: e.clientY, moved: drag.moved + Math.abs(x) + Math.abs(y), at: e.timeStamp,
        vx: drag.vx + k * (x * 16 / ms - drag.vx), vy: drag.vy + k * (y * 16 / ms - drag.vy) };
      if (drag.moved >= 5) explore({ zoom });
    } else {
      const n = under(e);
      if (n !== over) { over = n; canvas.style.cursor = n ? "pointer" : "grab"; hover(n && n.id, n && n.at); }
    }
    wake();
  };
  canvas.onpointerup = e => { const click = drag && drag.moved < 5;
    if (drag && !click && !still.matches && e.timeStamp - drag.at < 60) spin = { x: drag.vx, y: drag.vy };
    drag = null; if (click) { const n = under(e); pick(n ? n.id : null); } wake(); };
  canvas.onpointercancel = () => { drag = null; };
  // Scrolling and pinching zoom to the pointer, scrolling sideways turns.
  const stage = canvas.parentElement, from = e => { const r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  let swipe = { at: -Infinity }; // one swipe on a trackpad does one thing, even if it isn't quite straight
  stage.addEventListener("wheel", e => {
    e.preventDefault();
    const lines = e.deltaMode ? 16 : 1, x = e.deltaX * lines, y = Math.max(-120, Math.min(120, e.deltaY * lines));
    if (e.timeStamp - swipe.at > 150) swipe = { sideways: Math.abs(x) > Math.abs(y) };
    swipe.at = e.timeStamp;
    if (swipe.sideways && !e.ctrlKey) steer(turned, -x, 0);
    else if (y) steer(zoomed, Math.exp(-y * (e.ctrlKey ? .012 : .003)), ...from(e));
  }, { passive: false });
  let pinch = 1; // Safari, and so the app's own window, reports a pinch this way
  stage.addEventListener("gesturestart", e => { e.preventDefault(); pinch = 1; });
  stage.addEventListener("gesturechange", e => { e.preventDefault(); steer(zoomed, e.scale / pinch, ...from(e)); pinch = e.scale; });
  stage.addEventListener("gestureend", e => e.preventDefault());
  canvas.onpointerleave = () => { over = null; hover(null); wake(); };

  return {
    // Turn to a thought. Returns where each connected thought will stand, so notes can go on the nearer side.
    focus(id, others = []) {
      focus = byId.get(id) || null; over = null; leaders = [];
      aim = { ...facing(focus.p), zoom: .84 }; spin = null; exploring = false; homeZoom = .84; relabel(performance.now());
      wake();
      return others.map(o => { const q = project(byId.get(o).p, aim); return { id: o, x: q[0], y: q[1] }; });
    },
    lead(notes) { leaders = notes.map(n => ({ ...n, node: byId.get(n.id) })); wake(false); },
    // Light up what a search found, and turn to the best match.
    light(ids) {
      lit = new Set(ids.map(id => byId.get(id)).filter(Boolean));
      const [first] = lit;
      if (first && !focus) { aim = facing(first.p); spin = null; }
      wake();
    },
    // Turn to an area or topic, closer if asked, or back to the whole.
    look(to) {
      const near = to && at.get(to.topic !== undefined ? "topic" + to.topic : "area" + to.area);
      if (to && !to.close && (exploring || part && part.area === to.area)) return; // pointing at the text doesn't take the view away
      focus = null; leaders = []; part = to;
      // Close enough for its insights to fill most of the view.
      const reach = to?.close ? Math.max(.01, ...nodes.filter(within).map(n => Math.hypot(...n.p.map((v, k) => v - near[k])))) : 0;
      aim = !near ? { yaw, ...REST } : to.close ? closeUp(near, Math.max(1.2, Math.min(16, .33 * Math.min(W, H) / (reach * scale(1))))) : facing(near);
      spin = null; exploring = false; homeZoom = aim.zoom; relabel(performance.now());
      wake();
    },
    labels(list) {
      given = list;
      relabel(performance.now());
      wake();
    },
    point(id) { over = byId.get(id) || null; wake(); },
    // Colours are read from CSS and names were measured in the old face, so both are taken again.
    repaint() { tags.forEach(t => t.el.remove()); tags.clear(); relabel(performance.now()); fit(); },
    middle: () => W / 2,
    // Where someone has moved to by hand, and going there again.
    place() { const { pace, ...v } = aim || { yaw, pitch, zoom, dx, dy }; return exploring ? v : null; },
    revisit(v) { aim = { ...v }; spin = null; explore(v); wake(); },
    zoom(by) { steer(zoomed, by); },
    turn(x, y) { steer(turned, x, y); },
  };
}
