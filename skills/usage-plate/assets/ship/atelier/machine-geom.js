/* atelier machines: flat-shaded and turned solids for hard subjects, and the motion maths every turning part
   shares. No DOM, so it is tested in node. Classic script; load after creature-geom.js; adds to
   globalThis.atelierCreature.

   Every vertex carries (u, v, w, material): u metres along the strokes, v metres across them, w the half
   width of its face (glass lays its strokes by it). */
(function () {
  const C = (globalThis.atelierCreature ??= {});
  if (!C.v) throw new Error('machine-geom.js loads after creature-geom.js');
  const { add, sub, scale, cross, len, norm } = C.v;

  /* hard-surface materials, drawn by creature-base */
  const METAL = 25, GLASS = 26, RUBBER = 27, VAPOUR = 28, FOIL = 29;
  const DARK = 8, INK = 11, MAX = 512, TAU = Math.PI * 2;

  const whole = (n, low, what) => {
    if (!(Number.isInteger(n) && n >= low && n <= MAX)) throw new RangeError(`${what} is a whole number from ${low} to ${MAX}, not ${n}`);
  };
  const push = (mesh, p, n, u, v, w, material) => mesh.v.push(p[0], p[1], p[2], n[0], n[1], n[2], u, v, w, material) / 10 - 1;
  const quad = (mesh, a, b, c, d) => mesh.i.push(a, b, c, a, c, d); /* corners in order round the face */

  /* (a, b) in the outline's plane and d along the extrusion, as [x, y, z] */
  const AXES = { x: (a, b, d) => [d, b, a], y: (a, b, d) => [a, d, b], z: (a, b, d) => [a, b, d] };

  /* triangles of a simple polygon wound anticlockwise, by clipping ears */
  function triangles(points) {
    const left = points.map((_, i) => i), out = [];
    const turn = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
    for (let tries = points.length; left.length > 2 && tries > 0; tries--) {
      const n = left.length;
      const at = left.findIndex((i, k) => {
        const h = left[(k + n - 1) % n], j = left[(k + 1) % n], [a, b, c] = [points[h], points[i], points[j]];
        const t = turn(a, b, c);
        if (t < -1e-12) return false;
        return t <= 1e-12 || !left.some((m) => m !== h && m !== i && m !== j
          && turn(a, b, points[m]) >= 0 && turn(b, c, points[m]) >= 0 && turn(c, a, points[m]) >= 0);
      });
      if (at < 0) break;
      out.push(left[(at + n - 1) % n], left[at], left[(at + 1) % n]);
      left.splice(at, 1);
    }
    if (left.length > 2) throw new RangeError('an outline must not cross itself');
    return out;
  }

  /* extrudes the outline [[a, b], ...] along `axis`, centred on `at`. Every face has its own vertices, so creases
     stay sharp; walls that turn by less than `smooth_deg` share a normal, so a rounded roof does not band.
     Caps: strokes run along the longer side, u and v from the middle of the face. */
  function prism(mesh, outline, depth, { at = [0, 0, 0], axis = 'z', material = METAL, smooth_deg = 30 } = {}) {
    const to = AXES[axis];
    if (!to) throw new RangeError(`unknown axis "${axis}"`);
    whole(outline.length, 3, 'the number of outline points');
    if (!(depth > 0)) throw new RangeError('a prism needs a depth above 0');
    const area = outline.reduce((s, [a, b], i) => { const [c, d] = outline[(i + 1) % outline.length]; return s + a * d - c * b; }, 0);
    if (!area) throw new RangeError('the outline encloses nothing');
    const pts = area > 0 ? outline : [...outline].reverse();
    const n = pts.length, half = depth / 2, place = (a, b, d) => add(at, to(a, b, d));
    /* foil facets are cut from (u, v), so no two faces may start at the same place */
    const shift = (face) => material === FOIL ? face * 7.31 : 0;

    const span = [0, 1].map((j) => { const x = pts.map((p) => p[j]); return [Math.min(...x), Math.max(...x)]; });
    const mid = span.map(([lo, hi]) => (lo + hi) / 2), wide = span.map(([lo, hi]) => hi - lo);
    const long = wide[0] >= wide[1] ? 0 : 1, tris = triangles(pts);
    [-1, 1].forEach((side, face) => {
      const normal = to(0, 0, side);
      const ids = pts.map((p) => push(mesh, place(p[0], p[1], side * half), normal,
        p[long] - mid[long] + shift(face), p[1 - long] - mid[1 - long], Math.min(...wide) / 2, material));
      for (const k of tris) mesh.i.push(ids[k]);
    });

    const edges = pts.map((p, i) => {
      const q = pts[(i + 1) % n], da = q[0] - p[0], db = q[1] - p[1], long_m = Math.hypot(da, db);
      if (!(long_m > 0)) throw new RangeError('two outline points coincide');
      return { p, q, long_m, out: [db / long_m, -da / long_m] };
    });
    const total = edges.reduce((s, e) => s + e.long_m, 0), along = depth >= Math.max(...edges.map((e) => e.long_m));
    const soft = Math.cos(smooth_deg * Math.PI / 180);
    const shade = (e, other) => {
      const same = e.out[0] * other.out[0] + e.out[1] * other.out[1] > soft;
      return norm(to(e.out[0] + (same ? other.out[0] : 0), e.out[1] + (same ? other.out[1] : 0), 0));
    };
    let s = -total / 2;
    edges.forEach((e, i) => {
      const na = shade(e, edges[(i + n - 1) % n]), nb = shade(e, edges[(i + 1) % n]);
      const corner = (p, normal, run, side) => push(mesh, place(p[0], p[1], side * half), normal,
        (along ? side * half : run) + shift(i + 2), along ? run : side * half, Math.min(depth, e.long_m) / 2, material);
      quad(mesh, corner(e.p, na, s, -1), corner(e.q, nb, s + e.long_m, -1), corner(e.q, nb, s + e.long_m, 1), corner(e.p, na, s, 1));
      s += e.long_m;
    });
    return mesh;
  }

  function box(mesh, { at, size: [x, y, z], material } = {}) {
    if (!(x > 0 && y > 0)) throw new RangeError('a box needs sides above 0');
    return prism(mesh, [[-x / 2, -y / 2], [x / 2, -y / 2], [x / 2, y / 2], [-x / 2, y / 2]], z, { at, material });
  }

  const LATHE_AXES = {
    x: (r, h, c, s) => [h, r * c, r * s],
    y: (r, h, c, s) => [r * c, h, -r * s],
    z: (r, h, c, s) => [r * c, r * s, h],
  };

  /* turns the profile [[radius, height, hard?], ...] about `axis` through `at`. The solid is on the profile's left:
     an outer wall runs upward, a top face runs inward. A point flagged hard keeps a sharp rim. On a wall the
     strokes run along the axis; on a flat face they ring it. */
  function lathe(mesh, profile, { at = [0, 0, 0], axis = 'y', segments = 24, material = METAL } = {}) {
    const to = LATHE_AXES[axis];
    if (!to) throw new RangeError(`unknown axis "${axis}"`);
    whole(segments, 3, 'segments');
    whole(profile.length, 2, 'the number of profile points');
    const sides = profile.slice(1).map(([r, h], i) => {
      const [r0, h0] = profile[i], long_m = Math.hypot(r - r0, h - h0);
      if (!(long_m > 0 && r >= 0 && r0 >= 0)) throw new RangeError('profile points are distinct, with radius 0 or more');
      return { long_m, out: [(h - h0) / long_m, (r0 - r) / long_m], flat: Math.abs(r - r0) > Math.abs(h - h0) };
    });
    const wide = Math.max(...profile.map((p) => p[0]));
    let run = 0;
    sides.forEach((side, i) => {
      const ends = [i, i + 1].map((k, end) => {
        const other = sides[end ? i + 1 : i - 1], n = !profile[k][2] && other ? [side.out[0] + other.out[0], side.out[1] + other.out[1]] : side.out;
        const l = Math.hypot(n[0], n[1]) || 1;
        return { r: profile[k][0], h: profile[k][1], n: [n[0] / l, n[1] / l], run: run + end * side.long_m };
      });
      const mean = (ends[0].r + ends[1].r) / 2, base = mesh.v.length / 10, row = segments + 1;
      for (const e of ends) for (let k = 0; k < row; k++) {
        const t = k / segments * TAU, c = Math.cos(t), s = Math.sin(t);
        const around = t * mean;
        push(mesh, add(at, to(e.r, e.h, c, s)), to(e.n[0], e.n[1], c, s),
          side.flat ? around : e.run, side.flat ? e.r : around, wide, material);
      }
      for (let k = 0; k < segments; k++) quad(mesh, base + k, base + k + 1, base + row + k + 1, base + row + k);
      run += side.long_m;
    });
    return mesh;
  }

  /* a square strut from p to q, `r` half its thickness */
  function bar(mesh, p, q, r, material = METAL) {
    const d = sub(q, p), long_m = len(d);
    if (!(long_m > 0 && r > 0)) throw new RangeError('a bar needs a length and a thickness');
    const t = norm(d), e1 = norm(cross(t, Math.abs(t[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0])), e2 = cross(t, e1);
    const at = (end, a, b) => add(add(end ? q : p, scale(e1, a * r)), scale(e2, b * r));
    for (const [n, a, b] of [[e1, [1, -1], [1, 1]], [e2, [1, 1], [-1, 1]], [scale(e1, -1), [-1, 1], [-1, -1]], [scale(e2, -1), [-1, -1], [1, -1]]]) {
      const corner = (end, c, v) => push(mesh, at(end, c[0], c[1]), n, end * long_m, v, r, material);
      quad(mesh, corner(0, a, -r), corner(1, a, -r), corner(1, b, r), corner(0, b, r));
    }
    for (const end of [0, 1]) {
      const ids = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => push(mesh, at(end, a, b), scale(t, end ? 1 : -1), a * r, b * r, r, material));
      quad(mesh, ...ids);
    }
    return mesh;
  }

  /* radians a wheel of diameter d_m has turned after rolling distance_m */
  function wheelAngle(distance_m, d_m) {
    if (!(d_m > 0)) throw new RangeError('a wheel needs a diameter above 0');
    return 2 * distance_m / d_m;
  }

  /* a wheel in the x-y plane, outer face toward `face` (+1 = +z). `angle` is wheelAngle(): positive is rolled
     toward +x. `tyre` is the depth of a rubber tyre, 0 for a steel wheel; `flange` is how far a rail flange
     stands out from the tread, inboard. A three-bolt end cap and one dark bar show it turning. */
  function wheel(mesh, { at = [0, 0, 0], d, width = d * 0.14, angle = 0, tyre = 0, flange = 0, face = 1, segments = 32, material = METAL } = {}) {
    const R = d / 2, hw = width / 2;
    if (!(R > 0 && hw > 0 && tyre >= 0 && tyre < R && flange >= 0)) throw new RangeError('wheel: d and width above 0, tyre within the radius');
    if (face !== 1 && face !== -1) throw new RangeError('wheel: face is 1 or -1');
    const from = mesh.v.length / 10, turned = (profile, mat = material) => lathe(mesh, profile, { axis: 'z', segments, material: mat });
    const dish = hw * 0.5, cap = hw * 1.15;
    if (tyre) {
      const inner = R - tyre;
      turned([[inner, -hw, 1], [R - tyre * 0.25, -hw], [R, -hw * 0.6], [R, hw * 0.6], [R - tyre * 0.25, hw], [inner, hw, 1]], RUBBER);
      turned([[0, -dish], [inner, -dish, 1], [inner, dish, 1], [0, dish]]);
    } else {
      turned([[0, -hw], [R, -hw, 1], [R, hw, 1], [R * 0.84, hw, 1], [R * 0.8, dish, 1], [0, dish]]);
    }
    if (flange) turned([[0, -hw - flange], [R + flange, -hw - flange, 1], [R + flange, -hw, 1], [R, -hw]]);
    turned([[R * 0.3, dish, 1], [R * 0.27, cap, 1], [0, cap]]);
    /* a point of the face, `out` from the axle at `a` clockwise from the top */
    const on = (a, out, z) => [Math.sin(a) * out, Math.cos(a) * out, z];
    for (let k = 0; k < 3; k++) {
      const a = angle + (k + 0.5) * TAU / 3;
      bar(mesh, on(a, R * 0.16, cap), on(a, R * 0.16, cap + R * 0.04), R * 0.035, INK);
    }
    const reach = R - Math.max(tyre, R * 0.16);
    bar(mesh, on(angle, R * 0.32, dish + R * 0.05), on(angle, reach * 0.97, dish + R * 0.05), R * 0.05, DARK);
    const v = mesh.v;
    for (let i = from * 10; i < v.length; i += 10) {
      v[i] += at[0]; v[i + 1] += at[1]; v[i + 2] = at[2] + v[i + 2] * face; v[i + 5] *= face;
    }
    return mesh;
  }

  /* the rev/s to draw a pattern of n identical parts turning at rps: the true rate while n x rps stays within
     `limit`, else the fastest that does. Near n x rps = 30 a pattern aliases at 60 frames a second. */
  function displayRate(rps, n, { limit = 12 } = {}) {
    whole(n, 1, 'the number of parts');
    return Math.abs(rps) * n <= limit ? rps : Math.sign(rps) * limit / n;
  }

  /* two straight chords [from, to] and the web between them. 'pratt': uprights, and diagonals falling from
     chord B toward the middle; 'warren': diagonals only, turn about. Returns the members as [p, q] pairs. */
  function truss(mesh, chordA, chordB, { panels, pattern = 'pratt', r = 0.03, material = METAL } = {}) {
    whole(panels, 1, 'panels');
    if (pattern !== 'pratt' && pattern !== 'warren') throw new RangeError(`unknown truss pattern "${pattern}"`);
    const node = ([p, q], i) => add(p, scale(sub(q, p), i / panels));
    const A = (i) => node(chordA, i), B = (i) => node(chordB, i), bays = Array.from({ length: panels }, (_, i) => i);
    const members = [[...chordA], [...chordB]];
    if (pattern === 'pratt') for (let i = 0; i <= panels; i++) members.push([A(i), B(i)]);
    for (const i of bays) {
      const falls = pattern === 'pratt' ? i < panels / 2 : i % 2 === 1;
      members.push(falls ? [B(i), A(i + 1)] : [A(i), B(i + 1)]);
    }
    for (const [p, q] of members) bar(mesh, p, q, r, material);
    return members;
  }

  /* n places in 0..1, in order and unevenly spaced, the same for the same seed. `jitter` is how far each may
     stray from even spacing, as a share of it */
  function row(n, { jitter = 0.35, seed = 1 } = {}) {
    whole(n, 1, 'the number of places');
    if (!(jitter > 0 && jitter < 1)) throw new RangeError('jitter is above 0 and below 1: parts are never evenly spaced');
    let a = seed >>> 0;
    const random = () => { /* mulberry32 */
      a = (a + 0x6D2B79F5) >>> 0;
      let t = Math.imul(a ^ (a >>> 15), a | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    return Array.from({ length: n }, (_, i) => (i + 0.5 + (random() - 0.5) * jitter) / n);
  }

  Object.assign(C, { METAL, GLASS, RUBBER, VAPOUR, FOIL });
  Object.assign(C, { prism, box, lathe, bar, wheel, wheelAngle, displayRate, truss, row });
})();
