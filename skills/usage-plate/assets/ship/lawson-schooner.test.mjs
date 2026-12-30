import { test } from 'node:test';
import assert from 'node:assert/strict';
await import('./atelier/creature-geom.js');
await import('./atelier/machine-geom.js');
await import('./lawson-schooner.js');
const C = globalThis.atelierCreature, m = C.lawson;
const near = (a, b, eps) => assert.ok(Math.abs(a - b) <= eps, `${a} is not ${b}`);
const ME = 'https://archive.org/details/marineengineerin71902newy p.560-564';
const WIKI = 'https://en.wikipedia.org/wiki/Thomas_W._Lawson_(ship)';

const LABELS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
const week = (shares, { load = { used: 0.4, pace: 0.3 }, holds = [{ label: 'build', main: 12, sub: 7 }], usual = null, today = 3 } = {}) => ({
  days: LABELS.map((label, i) => ({ label, share: shares[i], usual, state: i < today ? 'past' : i === today ? 'today' : 'ahead' })),
  load, holds,
});
const full = (share) => week(Array(7).fill(share), { today: 6 });
const bounds = (meshes) => {
  const out = [0, 1, 2].map(() => [Infinity, -Infinity]);
  for (const mesh of meshes) for (let i = 0; i < mesh.v.length; i += 10) for (let k = 0; k < 3; k++) {
    out[k][0] = Math.min(out[k][0], mesh.v[i + k]); out[k][1] = Math.max(out[k][1], mesh.v[i + k]);
  }
  return out;
};
const all = (s) => [s.hull, s.rig, s.cargo, s.water, ...s.sails];
/* the camera of creature-base's draw(), written out again so the anchors are checked against it */
const projected = (p, w, h) => {
  const { yaw, pitch, at, span } = m.VIEW, y = yaw * Math.PI / 180, x = pitch * Math.PI / 180;
  const toward = [Math.sin(y) * Math.cos(x), Math.sin(x), Math.cos(y) * Math.cos(x)], right = [Math.cos(y), 0, -Math.sin(y)];
  const up = C.v.cross(toward, right), unit = Math.min(w / span[0], h / span[1]), d = C.v.sub(p, at);
  return [w / 2 + C.v.dot(d, right) * unit, h / 2 - C.v.dot(d, up) * unit];
};

test(`403 ft 4 in hull, 50 ft beam, 368 ft waterline (${ME})`, () => {
  assert.equal(m.DIM.beam_ft, 50);
  assert.equal(m.DIM.waterline_ft, 368);
  const [x, , z] = bounds([m.scene(full(0)).plating]);
  near(x[1] - x[0], 403.33, 0.5); near(z[1] - z[0], 50, 0.1);
});

test(`475 ft from bowsprit end to spanker boom end; truck 189.25 ft above the keel, 155 ft above deck (${WIKI}, ${ME})`, () => {
  const s = m.scene(full(0));
  const [x, y] = bounds([s.hull, s.rig, ...s.sails]);
  near(x[1] - x[0], 475, 2);
  near(y[1] + s.draught_ft, 189.25, 0.5);
  near(m.DIM.truck_ft - m.DIM.deck_ft, 155, 0.01);
  near(m.DIM.lower_mast_ft, 135, 0); near(m.DIM.topmast_ft, 58, 0); near(m.DIM.bowsprit_ft, 85, 0);
});

test('seven equal masts, evenly spaced, fore to aft', () => {
  assert.equal(m.MAST_x.length, 7);
  m.MAST_x.slice(1).forEach((x, i) => near(x - m.MAST_x[i], 46, 1e-9));
});

test('the gaff rises linearly with share, the same on every mast', () => {
  const s = m.scene(week([0, 0.25, 0.5, 0.75, 1, 0.5, 0.5], { today: 6 }));
  const rise = s.throats_ft.map((t) => t - s.throats_ft[0]);
  [0, 0.25, 0.5, 0.75, 1, 0.5, 0.5].forEach((share, i) => near(rise[i], share * m.DIM.hoist_ft, 1e-9));
  /* read off the mesh: the highest sail vertex at the luff */
  s.sails.forEach((mesh, i) => {
    let top = -Infinity;
    for (let k = 0; k < mesh.v.length; k += 10) if (mesh.v[k + 9] === 18 && Math.abs(mesh.v[k] - m.MAST_x[i] - m.DIM.luff_ft) < 1e-6) top = Math.max(top, mesh.v[k + 1]);
    if (i) near(top, s.throats_ft[i], 1e-6);
  });
});

test('an ahead day is furled whatever its share', () => {
  const s = m.scene(week(Array(7).fill(0.8), { today: 2 }));
  assert.equal(s.throats_ft[3], s.throats_ft[6]);
  assert.ok(s.throats_ft[1] - s.throats_ft[3] > 50);
});

test('the hull sinks linearly with load.used; a null load floats at the design draught without marks', () => {
  const low = (used) => bounds([m.scene(week(Array(7).fill(0.5), { load: { used, pace: 0.3 } })).plating])[1][0];
  near(low(0), -m.DIM.light_ft, 1e-9);
  near(low(1), -m.DIM.loaded_ft, 1e-9);
  near(low(0.25) - low(0), 0.25 * (low(1) - low(0)), 1e-9);
  const off = m.scene(week(Array(7).fill(0.5), { load: null }));
  near(off.draught_ft, m.DIM.design_ft, 0);
  const accent = (s) => s.hull.v.filter((v, i) => i % 10 === 9 && v === 4).length;
  assert.equal(accent(off), 0);
  assert.ok(accent(m.scene(full(0.5))) > 0);
  for (const s of [off.rig, off.cargo, off.water, ...off.sails]) assert.equal(s.v.filter((v, i) => i % 10 === 9 && v === 4).length, 0, 'one accent: the load line');
});

for (const holds of [
  [],
  [{ label: 'a', main: 0, sub: 0 }],
  [{ label: 'build', main: 12, sub: 7 }, { label: 'fix', main: 3, sub: 0 }, { label: 'read', main: 0, sub: 5 }],
  Array.from({ length: 6 }, (_, i) => ({ label: `k${i}`, main: 6, sub: 4 })),
  [{ label: 'all', main: 60, sub: 0 }, ...Array.from({ length: 5 }, (_, i) => ({ label: `k${i}`, main: 0, sub: 0 }))],
]) {
  test(`crates drawn equal the data: ${holds.map((h) => `${h.main}+${h.sub}`).join(' ') || 'no holds'}`, () => {
    const s = m.scene(week(Array(7).fill(0.5), { holds }));
    assert.equal(s.windows.length, holds.length);
    holds.forEach((h, i) => {
      const own = s.crates.filter((c) => c.hold === i), w = s.windows[i];
      assert.equal(own.filter((c) => !c.sub).length, h.main);
      assert.equal(own.filter((c) => c.sub).length, h.sub);
      for (const c of own) assert.ok(c.x - m.CRATE_ft / 2 >= w.x0 && c.x + m.CRATE_ft / 2 <= w.x1 && c.y - m.CRATE_ft / 2 >= w.y0 && c.y + m.CRATE_ft / 2 <= w.y1, 'outside its compartment');
    });
    assert.equal(new Set(s.crates.map((c) => `${c.x},${c.y}`)).size, s.crates.length, 'two crates in one place');
    const box = C.box(C.createMesh(), { at: [0, 0, 0], size: [1, 1, 1], material: 9 }).v.length;
    assert.equal(s.cargo.v.filter((v, i) => i % 10 === 9 && v === 9).length / (box / 10), s.crates.length);
  });
}

test('anchors agree with projecting the same world points through the view', () => {
  const data = week([0.2, 0.9, 0.5, 0.1, 0, 0, 0], { holds: [{ label: 'a', main: 3, sub: 1 }, { label: 'b', main: 2, sub: 0 }] });
  const s = m.scene(data), a = m.anchors(data, 1440, 1440 * m.VIEW.span[1] / m.VIEW.span[0]), h = 1440 * m.VIEW.span[1] / m.VIEW.span[0];
  const deck = m.DIM.deck_ft - s.draught_ft, boom = deck + m.DIM.boom_ft;
  a.masts.forEach((mast, i) => {
    const [x, y] = projected([m.MAST_x[i], deck, 0], 1440, h), [, top] = projected([m.MAST_x[i], boom + m.DIM.hoist_ft, 0], 1440, h);
    near(mast.x, x, 1e-9); near(mast.deck_y, y, 1e-9); near(mast.full_y, top, 1e-9);
  });
  a.holds.forEach((hold, i) => {
    const w = s.windows[i], left = projected([w.x0, w.y1 - s.draught_ft, 25], 1440, h), right = projected([w.x1, w.y1 - s.draught_ft, 25], 1440, h);
    near(hold.x, (left[0] + right[0]) / 2, 1e-9); near(hold.y, (left[1] + right[1]) / 2, 1e-9); near(hold.width, right[0] - left[0], 1e-9);
  });
  near(a.waterline_y, projected([0, 0, 25], 1440, h)[1], 1e-9);
  near(a.load_line.y, projected([a.load_line_ft, m.DIM.loaded_ft - s.draught_ft, 25], 1440, h)[1], 2);
  assert.equal(m.anchors({ ...data, load: null }, 1440, h).load_line, null);
});

test('equal shares draw equal heights on mast 1 and mast 7 (within 3%)', () => {
  const a = m.anchors(full(0.7), 1440, 660);
  const tall = a.masts.map((x) => x.deck_y - x.full_y);
  near(tall[6] / tall[0], 1, 0.03);
  assert.ok(Math.abs(a.masts[6].deck_y - a.masts[0].deck_y) < 0.04 * tall[0], 'the baseline leans');
});

test('the frame holds the whole ship at the lightest and deepest draught, and it fills the frame', () => {
  const h = 1000 * m.VIEW.span[1] / m.VIEW.span[0];
  let widest = 0, tallest = 0;
  for (const used of [0, 1]) for (const today of [0, 6]) {
    const holds = [{ label: 'a', main: 3, sub: 1 }];
    for (const mesh of all(m.scene(week(Array(7).fill(1), { load: { used, pace: 1 }, holds, today })))) for (let i = 0; i < mesh.v.length; i += 10) {
      const [x, y] = projected([mesh.v[i], mesh.v[i + 1], mesh.v[i + 2]], 1000, h);
      assert.ok(x >= 0 && x <= 1000 && y >= 0 && y <= h, `cropped ${x.toFixed(0)} ${y.toFixed(0)} used ${used}`);
      widest = Math.max(widest, Math.abs(x - 500) / 500); tallest = Math.max(tallest, Math.abs(y - h / 2) / (h / 2));
    }
  }
  assert.ok(widest > 0.9 && tallest > 0.85, `lost in its frame: ${widest} ${tallest}`);
});

test('the mesh is finite, bounded and the same for the same data', () => {
  const data = week([1, 1, 1, 1, 1, 1, 1], { holds: Array.from({ length: 6 }, () => ({ label: 'x', main: 30, sub: 5 })), today: 6 });
  const s = m.scene(data);
  let vertices = 0;
  for (const mesh of all(s)) {
    assert.ok(mesh.v.every(Number.isFinite));
    assert.ok(mesh.i.every((i) => i >= 0 && i < mesh.v.length / 10));
    vertices += mesh.v.length / 10;
  }
  assert.ok(vertices < 60000, `${vertices} vertices`);
  assert.deepEqual(all(m.scene(data)).map((x) => x.v), all(s).map((x) => x.v));
});

test('describe() states each share, the load and the crates per hold', () => {
  const text = m.describe(week([0.62, 0.1, 0.2, 0.3, 0, 0, 0]));
  for (const bit of ['Sun 62%', 'Wed 30% (today)', 'Thu ahead', '40% of the limit', 'pace 30%', 'build 12 + 7']) assert.ok(text.includes(bit), `${bit} not in: ${text}`);
  assert.ok(m.describe(week(Array(7).fill(0), { load: null })).includes('unknown'));
});

for (const [name, bad, says] of [
  ['six days', (d) => d.days.pop(), /7 days/],
  ['share above 1', (d) => { d.days[0].share = 1.2; }, /share/],
  ['share not a number', (d) => { d.days[0].share = '0.5'; }, /share/],
  ['usual below 0', (d) => { d.days[0].usual = -0.1; }, /usual/],
  ['unknown state', (d) => { d.days[0].state = 'soon'; }, /state/],
  ['load above 1', (d) => { d.load.used = 1.01; }, /load.used/],
  ['load without pace', (d) => { delete d.load.pace; }, /load.pace/],
  ['load missing', (d) => { delete d.load; }, /load/],
  ['seven holds', (d) => { d.holds = Array(7).fill(d.holds[0]); }, /6 holds/],
  ['negative crates', (d) => { d.holds[0].main = -1; }, /main/],
  ['part of a crate', (d) => { d.holds[0].sub = 1.5; }, /sub/],
  ['more crates than the hull can show', (d) => { d.holds[0].main = 1000; }, /crates/],
]) {
  test(`malformed data throws: ${name}`, () => {
    const data = structuredClone(week(Array(7).fill(0.5)));
    bad(data);
    assert.throws(() => m.scene(data), says);
  });
}
