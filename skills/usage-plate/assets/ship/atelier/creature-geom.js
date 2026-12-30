/* atelier creatures: the pure geometry every creature is built from. No DOM, so it is tested in node.
   Classic script; adds to globalThis.atelierCreature.
   A point is [x, y, z, ...extras]; extras (radii) are interpolated with the position. y is up. */
(function () {
  const C = (globalThis.atelierCreature ??= {});
  const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const scale = (a, s) => [a[0] * s, a[1] * s, a[2] * s];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  /* not Math.hypot, which is several times slower and is asked for tens of thousands of times a frame */
  const size = (x, y, z) => Math.sqrt(x * x + y * y + z * z);
  const len = (a) => size(a[0], a[1], a[2]);
  const norm = (a) => scale(a, 1 / (len(a) || 1));

  /* Catmull-Rom through the control points, resampled to n points equally spaced along the curve */
  function resample(points, n) {
    if (points.length < 2) throw new RangeError('resample needs at least two points');
    if (!(n >= 2)) throw new RangeError('resample needs n of at least 2');
    const SUB = 16, dense = [], at = [0];
    for (let s = 0; s < points.length - 1; s++) {
      const [a, b, c, d] = [s - 1, s, s + 1, s + 2].map((i) => points[Math.min(points.length - 1, Math.max(0, i))]);
      const dim = b.length;
      for (let k = s ? 1 : 0; k <= SUB; k++) {
        const t = k / SUB, t2 = t * t, t3 = t2 * t, p = new Array(dim);
        for (let j = 0; j < dim; j++) {
          // the ends are extrapolated, so a straight run of points stays straight and evenly spaced
          const a_j = s ? a[j] : 2 * b[j] - c[j], d_j = s + 2 < points.length ? d[j] : 2 * c[j] - b[j];
          p[j] = 0.5 * (2 * b[j] + (c[j] - a_j) * t + (2 * a_j - 5 * b[j] + 4 * c[j] - d_j) * t2 + (3 * b[j] - a_j - 3 * c[j] + d_j) * t3);
        }
        if (dense.length) {
          const q = dense[dense.length - 1];
          at.push(at[at.length - 1] + size(p[0] - q[0], p[1] - q[1], p[2] - q[2]));
        }
        dense.push(p);
      }
    }
    const total = at.at(-1), out = [];
    for (let i = 0, j = 1; i < n; i++) {
      const want = total * i / (n - 1);
      while (j < dense.length - 1 && at[j] < want) j++;
      const f = Math.min(1, Math.max(0, (want - at[j - 1]) / (at[j] - at[j - 1] || 1)));
      out.push(dense[j - 1].map((v, k) => v + (dense[j][k] - v) * f));
    }
    return out;
  }

  /* tangent, up (dorsal) and side at every point. `up` is one vector, carried along by parallel transport
     from the first point, or one vector per point when the animal twists on the way */
  function frames(path, up = [0, 1, 0]) {
    const each = Array.isArray(up[0]);
    let u = each ? up[0] : up;
    const out = new Array(path.length);
    for (let i = 0; i < path.length; i++) {
      const p = path[i], ahead = path[i + 1 < path.length ? i + 1 : i], behind = path[i > 0 ? i - 1 : 0];
      let tx = ahead[0] - behind[0], ty = ahead[1] - behind[1], tz = ahead[2] - behind[2];
      let k = 1 / (size(tx, ty, tz) || 1);
      tx *= k; ty *= k; tz *= k;
      const near = each ? up[i] : u, lean = near[0] * tx + near[1] * ty + near[2] * tz;
      let x = near[0] - tx * lean, y = near[1] - ty * lean, z = near[2] - tz * lean;
      if (size(x, y, z) < 1e-4) [x, y, z] = cross([tx, ty, tz], Math.abs(tx) < 0.9 ? [1, 0, 0] : [0, 0, 1]);
      k = 1 / (size(x, y, z) || 1);
      x *= k; y *= k; z *= k;
      u = [x, y, z];
      out[i] = { p, t: [tx, ty, tz], up: u, side: [ty * z - tz * y, tz * x - tx * z, tx * y - ty * x] };
    }
    return out;
  }

  /* two-bone IK: where the middle joint and the end go, bending toward `pole` */
  function twoBone(root, target, a, b, pole) {
    const to = sub(target, root), dir = norm(to);
    const d = Math.min(a + b - 1e-4, Math.max(Math.abs(a - b) + 1e-4, len(to)));
    const along = (a * a - b * b + d * d) / (2 * d);
    const out = norm(sub(pole, scale(dir, dot(pole, dir))));
    const joint = add(root, add(scale(dir, along), scale(out, Math.sqrt(Math.max(0, a * a - along * along)))));
    return { joint, end: add(root, scale(dir, d)) };
  }

  /* vertex: position 3, normal 3, u (world units along), v (0..1 around, 0 = dorsal), circumference, material */
  const createMesh = () => ({ v: [], i: [] });

  /* cos and sin round a ring, one table per segment count: this is asked for hundreds of times a frame */
  const CIRCLES = new Map();
  const circleOf = (segments) => CIRCLES.get(segments) ?? CIRCLES.set(segments,
    Array.from({ length: segments + 1 }, (_, k) => [Math.cos(k / segments * Math.PI * 2), Math.sin(k / segments * Math.PI * 2)])).get(segments);

  /* elliptical rings along `path`, whose points carry [x, y, z, ry (dorsoventral), rx (sideways)] */
  function loft(mesh, path, { segments = 16, material = 0, up, u0 = 0 } = {}) {
    const f = frames(path, up), rings = path.length, row = segments + 1, base = mesh.v.length / 10;
    // plain numbers from here: this runs for every limb on every frame, and short-lived arrays cost more than the maths
    const circle = circleOf(segments);
    const pos = new Float64Array(rings * row * 3);
    f.forEach(({ p, up: n, side }, r) => {
      for (let k = 0; k < row; k++) {
        const c = circle[k][0] * p[3], d = circle[k][1] * p[4];
        for (let j = 0; j < 3; j++) pos[(r * row + k) * 3 + j] = p[j] + n[j] * c + side[j] * d;
      }
    });
    let u = u0;
    for (let r = 0; r < rings; r++) {
      if (r) u += size(path[r][0] - path[r - 1][0], path[r][1] - path[r - 1][1], path[r][2] - path[r - 1][2]);
      const p = path[r], t = f[r].t, circ = Math.PI * (p[3] + p[4]);
      const behind = Math.max(r - 1, 0) * row, ahead = Math.min(r + 1, rings - 1) * row;
      for (let k = 0; k < row; k++) {
        const here = (r * row + k) * 3;
        const next = (r * row + (k + 1) % segments) * 3, last = (r * row + (k - 1 + segments) % segments) * 3;
        const i = (ahead + k) * 3, h = (behind + k) * 3;
        const ax = pos[next] - pos[last], ay = pos[next + 1] - pos[last + 1], az = pos[next + 2] - pos[last + 2];
        const bx = pos[i] - pos[h], by = pos[i + 1] - pos[h + 1], bz = pos[i + 2] - pos[h + 2];
        let nx = ay * bz - az * by, ny = az * bx - ax * bz, nz = ax * by - ay * bx;
        let long = size(nx, ny, nz);
        // a ring closed to a point has no surface of its own: it faces along the spine
        if (long < 1e-9) { const way = r ? 1 : -1; nx = t[0] * way; ny = t[1] * way; nz = t[2] * way; long = 1; }
        const out = nx * (pos[here] - p[0]) + ny * (pos[here + 1] - p[1]) + nz * (pos[here + 2] - p[2]);
        if (out < 0) long = -long;
        mesh.v.push(pos[here], pos[here + 1], pos[here + 2], nx / long, ny / long, nz / long, u, k / segments, circ, material);
      }
    }
    for (let r = 0; r < rings - 1; r++) {
      for (let k = 0; k < segments; k++) {
        const a = base + r * row + k, b = a + row;
        mesh.i.push(a, b, a + 1, a + 1, b, b + 1);
      }
    }
    return mesh;
  }

  /* slides every vertex from `from` sideways by offset(x): the animal is built straight, then bent. Normals follow. */
  function shear(mesh, offset, from = 0) {
    const v = mesh.v, E = 1e-3;
    for (let i = from * 10; i < v.length; i += 10) {
      const x = v[i], slope = (offset(x + E) - offset(x - E)) / (2 * E);
      v[i + 2] += offset(x);
      const nx = v[i + 3] - slope * v[i + 5], long = size(nx, v[i + 4], v[i + 5]) || 1;
      v[i + 3] = nx / long; v[i + 4] /= long; v[i + 5] /= long;
    }
    return mesh;
  }

  /* shared mesh shapes: a tube through [x,y,z,ry,rx] control points, and an egg at a point */
  const tube = (mesh, points, rings, options) => C.loft(mesh, C.resample(points, rings), options);
  function blob(mesh, at, axis, half, ry, rx, material, segments = 10) {
    const a = norm(axis), up = Math.abs(a[1]) > 0.9 ? [1, 0, 0] : [0, 1, 0];
    const path = Array.from({ length: 7 }, (_, i) => {
      const t = i / 6 * Math.PI, along = -Math.cos(t) * half, round = Math.sin(t);
      return [...add(at, scale(a, along)), ry * round, rx * round];
    });
    return C.loft(mesh, path, { segments, material, up });
  }

  /* materials the runtime draws differently: hair-stroked skin, one guard hair, a taut wing sheet, a raised bone */
  const FUR = 15, HAIR = 11, MEMBRANE = 16, BONE = 17;

  /* screen right and up for a view turned `yaw` and tipped `pitch` degrees */
  function screen(yaw, pitch) {
    const y = yaw * Math.PI / 180, p = pitch * Math.PI / 180;
    const right = [Math.cos(y), 0, -Math.sin(y)];
    return { right, up: cross([Math.sin(y) * Math.cos(p), Math.sin(p), Math.cos(y) * Math.cos(p)], right) };
  }
  /* which way hair lies on the drawing: radians from straight back (screen left), positive hanging down.
     It wraps only for hair pointing screen right, which a coat lying back from a face never does. */
  function angleOn({ right, up }, d) { return Math.atan2(-dot(d, up), -dot(d, right)); }
  const flowAngle = (dir, yaw, pitch) => angleOn(screen(yaw, pitch), dir);

  /* turns what was lofted from vertex `from` into fur. The stroke coordinates are the drawing's own plane, pinned
     to a moving point so the hair rides with its part; `tone` is how pale the coat is, 0 dark to 1 */
  function comb(mesh, from, { flow, pin, tone = () => 0.5, yaw, pitch, edge }) {
    const view = screen(yaw, pitch), v = mesh.v;
    for (let at = from * 10; at < v.length; at += 10) {
      const x = v[at], y = v[at + 1], z = v[at + 2], o = pin(x, y, z), d = [x - o[0], y - o[1], z - o[2]];
      v[at + 6] = dot(d, view.right);
      v[at + 7] = dot(d, view.up);
      v[at + 8] = angleOn(view, flow(x, y, z));
      const pale = Math.min(1, Math.max(0, tone(x, y, z)));
      /* below FUR (still rounding to it) tells the runtime how to treat this skin's edge against another part */
      const how = typeof edge === 'function' ? edge(x, y, z) : edge;
      v[at + 9] = how === 'blend' ? FUR - 0.26 - 0.21 * pale : how ? FUR - 0.01 - 0.21 * pale : FUR + 0.45 * pale;
    }
  }

  /* hairs standing off the skin where it is seen edge-on, so the outline is broken hair and not a shell */
  function guardHairs(mesh, from, { flow, toCam, length, share }) {
    const v = mesh.v, to = v.length / 10;
    for (let i = from; i < to; i++) {
      const at = i * 10, p = [v[at], v[at + 1], v[at + 2]], n = [v[at + 3], v[at + 4], v[at + 5]];
      const edge = 1 - Math.abs(dot(n, toCam)) / 0.42, chance = Math.abs(Math.sin(i * 12.9898) * 43758.5453) % 1;
      if (edge <= 0 || chance > share) continue;
      const along = flow(...p), lie = sub(along, scale(n, dot(along, n)));
      if (len(lie) < 1e-3) continue;
      const t = norm(lie), wide = scale(norm(cross(n, t)), 0.004), long = length * (0.6 + 0.8 * (chance / share)) * Math.min(1, edge * 2);
      const tip = add(p, add(scale(t, long), scale(n, long * 0.3))), sunk = sub(p, scale(n, 0.004));
      const base = v.length / 10;
      for (const q of [add(sunk, wide), sub(sunk, wide), tip]) v.push(...q, ...n, 0, 0, 0, HAIR);
      mesh.i.push(base, base + 1, base + 2);
    }
  }

  /* one lofted part with its coat: hair lying along `flow`, broken hairs round the outline (`hair` is their
     length, 0 for none). `edge` rules a line where it meets another part (true) or draws none where it passes in
     front of one ('blend'); a function (x, y, z) => true | 'blend' | false does so for a stretch of it.
     Returns the part's first vertex. */
  function coat(mesh, points, rings, { segments, up, flow, pin = () => [0, 0, 0], tone, edge, hair = 0, share = 0.5, yaw, pitch }) {
    const from = mesh.v.length / 10, y = yaw * Math.PI / 180, p = pitch * Math.PI / 180;
    C.tube(mesh, points, rings, { segments, up });
    comb(mesh, from, { flow, pin, tone, yaw, pitch, edge });
    if (hair) guardHairs(mesh, from, { flow, toCam: [Math.sin(y) * Math.cos(p), Math.sin(p), Math.cos(y) * Math.cos(p)], length: hair, share });
    return from;
  }

  /* a limb's top is buried in the body: shade it as the body there does (round the x axis at height `centre_y`),
     fully above y1 and not at all below y0, so the joint has no rim or cap */
  function merge(mesh, from, centre_y, y0, y1) {
    const v = mesh.v;
    for (let at = from * 10; at < v.length; at += 10) {
      const k = Math.min(1, Math.max(0, (v[at + 1] - y0) / (y1 - y0)));
      if (!k) continue;
      const away = norm([0, v[at + 1] - centre_y, v[at + 2]]);
      const n = norm([0, 1, 2].map((j) => v[at + 3 + j] * (1 - k) + away[j] * k));
      v[at + 3] = n[0]; v[at + 4] = n[1]; v[at + 5] = n[2];
    }
  }

  /* stroke coordinates for a sheet stretched between rows[i][0] and rows[i][last]: [metres along, bowed by `sag`
     between the two bones so a stroke hangs toward the far end, fraction of the way along] */
  function tension(rows, sag) {
    const n = rows.length, m = rows[0].length, out = rows.map(() => []);
    for (let j = 0; j < m; j++) {
      let run = 0;
      for (let i = 0; i < n; i++) {
        if (i) run += len(sub(rows[i][j], rows[i - 1][j]));
        out[i][j] = [run - sag * Math.sin(Math.PI * j / (m - 1)) * (i / (n - 1)), i / (n - 1)];
      }
    }
    return out;
  }

  /* two-tone skin, scutes, contour feathers, one flight feather */
  const TWO_TONE = 18, SCUTE = 19, FEATHER = 20, VANE = 21;
  /* a shield with striations radiating from its centre, and skin in polygonal plates */
  const RAYED = 22, SKIN_PLATE = 23;
  /* plain countershaded skin; 40 and above stay plain, so a new material takes a free number below (listed in creature-base) */
  const PLAIN = 40;

  /* gives what was built from vertex `from` its own surface coordinates and material: uvw(x, y, z, u, v, circ) */
  function paint(mesh, from, material, uvw) {
    const v = mesh.v;
    for (let at = from * 10; at < v.length; at += 10) {
      const c = uvw(v[at], v[at + 1], v[at + 2], v[at + 6], v[at + 7], v[at + 8]);
      v[at + 6] = c[0]; v[at + 7] = c[1]; v[at + 8] = c[2]; v[at + 9] = material;
    }
  }

  /* which plate of a tiled surface (p, q) is on: the nearest seed, the distance to it, and to the seam */
  function plate(seeds, p, q) {
    if (seeds.length < 2) throw new RangeError('plate needs at least two seeds');
    let a = Infinity, b = Infinity, id = 0, next = 0;
    for (let i = 0; i < seeds.length; i++) {
      const d = (seeds[i][0] - p) ** 2 + (seeds[i][1] - q) ** 2;
      if (d < a) { b = a; next = id; a = d; id = i; } else if (d < b) { b = d; next = i; }
    }
    /* the seam is the perpendicular bisector of the two nearest seeds */
    const apart = Math.hypot(seeds[id][0] - seeds[next][0], seeds[id][1] - seeds[next][1]) || 1;
    return { id, d: Math.sqrt(a), edge: (b - a) / (2 * apart) };
  }

  /* one flight feather along the control points of its shaft, `width` at its widest, flat across `normal`.
     The trailing half (away from normal x shaft) is the broader, as on a real vane. uv: metres along,
     metres across, side of the shaft (-1..1); paleness (0 dark, 1 white) rides in the material's fraction. */
  function vane(mesh, points, width, { normal = [0, 1, 0], toCam, pale = 0, rows = 16 } = {}) {
    const spine = resample(points, rows), base = mesh.v.length / 10;
    const seen = toCam && dot(normal, toCam) < 0 ? scale(normal, -1) : normal;
    let along = 0;
    spine.forEach((p, i) => {
      if (i) along += len(sub(p, spine[i - 1]));
      const s = i / (rows - 1), t = norm(sub(spine[Math.min(i + 1, rows - 1)], spine[Math.max(i - 1, 0)]));
      const across = norm(cross(normal, t)), n = norm(sub(seen, scale(t, dot(seen, t))));
      const half = width / 2 * Math.min(1, 0.5 + 2.5 * s) * Math.sqrt(Math.max(0.0025, 1 - s ** 10));
      for (const side of [-1, 0, 1]) {
        const off = side * half * (side < 0 ? 1.25 : 0.75);
        mesh.v.push(...add(p, scale(across, off)), ...n, along, off, side, VANE + 0.45 * pale);
      }
    });
    for (let i = 0; i < rows - 1; i++) for (let j = 0; j < 2; j++) {
      const a = base + i * 3 + j, b = a + 3;
      mesh.i.push(a, b, a + 1, a + 1, b, b + 1);
    }
    return mesh;
  }

  /* ---- heads: shared anatomy ---- */

  /* Where a skull's parts lie, as shares of its length back from the snout tip: the eye's centre, the corner of the
     mouth (`gape`) and the jaw hinge. Read by eye off one photograph each, so expect 10-15% error. */
  const SKULLS = {
    orca: { eye: 0.74, gape: 0.6, hinge: 0.9, from: 'estimated from https://commons.wikimedia.org/wiki/File:Killer_whale_squeleton.jpg (gape: design, the lips run past the tooth row)' },
    turtle: { eye: 0.32, gape: 0.44, hinge: 0.6, from: 'estimated from https://commons.wikimedia.org/wiki/File:Green_sea_turtle_near_Marsa_Alam.JPG (hinge: design)' },
    beaver: { eye: 0.41, gape: 0.3, hinge: 0.77, from: 'estimated from https://commons.wikimedia.org/wiki/File:Castor_fiber_vs._Castor_canadensis_skulls.jpg (gape: design)' },
    bat: { eye: 0.4, gape: 0.46, hinge: 0.76, from: 'estimated from https://commons.wikimedia.org/wiki/File:Pteropus_melanotus_02_MWNH_237.jpg' },
  };

  /* a head from its snout tip to the back of its skull: at(k) is k of the way back, then `up` and `side` in metres */
  function skull({ snout, back }) {
    if (!(len(sub(back, snout)) > 0)) throw new RangeError('a skull needs a length');
    return { at: (k, up = 0, side = 0) => add(add(snout, scale(sub(back, snout), k)), [0, up, side]) };
  }

  /* brow, cheek, melon (push > 0) and eye socket (push < 0): moves what was built from `from` along its normals,
     fading to nothing `r` from `at`, and tips the normals to match, so the light finds the new form */
  function sculpt(mesh, from, dents) {
    const v = mesh.v;
    for (const { at, r, push } of dents) {
      for (let i = from * 10; i < v.length; i += 10) {
        const dx = v[i] - at[0];
        if (dx >= r || dx <= -r) continue; /* a head is a small slab of a body: this runs on every vertex, every frame */
        const dy = v[i + 1] - at[1], dz = v[i + 2] - at[2], q = (dx * dx + dy * dy + dz * dz) / (r * r);
        if (q >= 1) continue;
        const n = [v[i + 3], v[i + 4], v[i + 5]], slope = -4 * push * (1 - q) / (r * r);
        const g = [dx * slope, dy * slope, dz * slope], along = dot(g, n), out = push * (1 - q) ** 2;
        const tipped = norm(sub(n, sub(g, scale(n, along))));
        for (let j = 0; j < 3; j++) { v[i + j] += n[j] * out; v[i + 3 + j] = tipped[j]; }
      }
    }
    return mesh;
  }

  /* half extents of each pupil, as shares of the eye's radius: across, then up */
  const PUPILS = { round: [0.42, 0.42], bar: [0.8, 0.19], slit: [0.14, 0.75] };

  /* one eye of radius r at `at`, looking along `out`: a mid-toned iris filling the opening, a dark pupil, a lid of
     the animal's own skin over `lid` of its height and `under` of it from below. White only if the species shows it.
     skin(mesh, from) paints the lids, iris(mesh, from) the iris in place of the mid tone; `rim` rules the upper lid's margin */
  function eye(mesh, { at, out, r, up = [0, 1, 0], pupil = 'round', sclera = false, tone = 0.34, lid = 0.25, under = 0.1, skin, iris: paintIris, glint = true, rim = false }) {
    if (!PUPILS[pupil]) throw new RangeError(`unknown pupil "${pupil}"`);
    const o = norm(out), across = norm(cross(up, o)), over = cross(o, across);
    const on = (x, y, z) => add(at, add(add(scale(across, x * r), scale(over, y * r)), scale(o, z * r)));
    if (sclera) C.blob(mesh, at, o, r * 0.3, r, r, 9, 16);
    const from = mesh.v.length / 10, iris = sclera ? 0.64 : 1; /* the iris's share of the opening */
    C.blob(mesh, on(0, 0, sclera ? 0.14 : 0), o, r * 0.3, r * iris, r * iris, 8, 12);
    if (paintIris) paintIris(mesh, from);
    else paint(mesh, from, SCUTE, (x, y, z) => [-(10 + dot(sub([x, y, z], at), over) * 2.3), 1, tone]);
    const [wide, high] = PUPILS[pupil];
    C.blob(mesh, on(0, 0, sclera ? 0.4 : 0.27), across, r * wide * iris, r * high * iris, r * 0.12, 8, 8);
    if (glint) C.blob(mesh, on(0.3, 0.2, 0.44), o, r * 0.07, r * 0.13, r * 0.13, 9, 6);
    const lids = mesh.v.length / 10, THICK = 0.24;
    const arc = (y, bow, z, fat) => [-1.25, -0.65, 0, 0.65, 1.25].map((x) => [...on(x, y - bow * x * x, z - 0.22 * x * x), r * fat, r * fat]);
    if (lid > 0) C.tube(mesh, arc(1 - 2 * lid + THICK, 0.3, 0.32, THICK * 0.99), 10, { segments: 8 });
    if (under > 0) C.tube(mesh, arc(-1 + 2 * under - THICK * 0.7, -0.22, 0.2, THICK * 0.7), 8, { segments: 6 });
    if (mesh.v.length / 10 > lids) {
      if (skin) skin(mesh, lids);
      else paint(mesh, lids, PLAIN, (x, y, z, u, v, circ) => [v * circ, 0.2, 1]);
    }
    if (rim && lid > 0) C.tube(mesh, arc(1 - 2 * lid, 0.3, 0.55, 0.09), 14, { segments: 5, material: 8 });
  }

  /* the line of a mouth from the snout tip to its corner, arched up by `bow`. It never sags below the straight
     line between them, which is what reads as a smile */
  function gapeLine(tip, corner, { bow = 0, n = 9 } = {}) {
    if (!(bow >= 0)) throw new RangeError('a gape does not sag');
    return Array.from({ length: n }, (_, i) => {
      const t = i / (n - 1), p = tip.map((v, j) => v + (corner[j] - v) * t);
      p[1] += bow * 4 * t * (1 - t);
      return p;
    });
  }

  /* shades what was built from `from` as the neck or body it grows out of: normals turn toward the one radiating
     from centre(x, y, z), by weight(x, y, z), so no rim marks a head off as a ball */
  function neckBlend(mesh, from, weight, centre) {
    const v = mesh.v;
    for (let i = from * 10; i < v.length; i += 10) {
      const k = Math.min(1, Math.max(0, weight(v[i], v[i + 1], v[i + 2])));
      if (!k) continue;
      const away = norm(sub([v[i], v[i + 1], v[i + 2]], centre(v[i], v[i + 1], v[i + 2])));
      const n = norm([0, 1, 2].map((j) => v[i + 3 + j] * (1 - k) + away[j] * k));
      v[i + 3] = n[0]; v[i + 4] = n[1]; v[i + 5] = n[2];
    }
  }

  /* Head landmarks. A piece marks its head in world units as it builds it: skull centre, crown, snout tip and the
     two eyes (R is the +z side, the animal's right when it faces +x). Each mark is a vertex no triangle uses, so it
     rides every later bend, roll and pose. landmarks(mesh) reads them back; a creature element gives the last frame's
     as headLandmarks(): {centre, crown, snout, eyes: [left, right], forward, up, radius}. radius reaches the snout or
     the crown, whichever is further; ears, horns and frills are outside it. */
  const MARKS = ['centre', 'crown', 'snout', 'eyeL', 'eyeR'];
  function mark(mesh, points) {
    mesh.marks ??= {};
    for (const name of MARKS) {
      mesh.marks[name] = mesh.v.length / 10;
      mesh.v.push(...points[name].slice(0, 3), 0, 0, 0, 0, 0, 0, 10);
    }
  }
  function landmarks(mesh) {
    if (!mesh?.marks) throw new RangeError('no head has been marked on this mesh');
    const [centre, crown, snout, eyeL, eyeR] = MARKS.map((name) => mesh.v.slice(mesh.marks[name] * 10, mesh.marks[name] * 10 + 3));
    const ahead = sub(snout, centre), top = sub(crown, centre), forward = norm(ahead);
    return { centre, crown, snout, eyes: [eyeL, eyeR], forward, up: norm(sub(top, scale(forward, dot(top, forward)))), radius: Math.max(len(ahead), len(top)) };
  }

  /* adds mesh `from` to mesh `to`, marks and all. `to.v` is a new array afterwards: concat copies a
     large cached part several times faster than pushing its numbers one by one */
  function append(to, from) {
    const base = to.v.length / 10;
    to.v = to.v.concat(from.v);
    for (const n of from.i) to.i.push(n + base);
    for (const [name, at] of Object.entries(from.marks ?? {})) (to.marks ??= {})[name] = at + base;
    for (const [a, b] of from.gear ?? []) (to.gear ??= []).push([a + base, b + base]);
  }

  /* ---- the helmet: a glass dome round a head ---- */
  /* marks what was built since vertex `from` as standing off the skull (ears, horns, a casque), which a helmet must clear */
  function headgear(mesh, from) { (mesh.gear ??= []).push([from, mesh.v.length / 10]); }

  /* The dome for a head's landmarks. `fit` is in head radii, so the dome holds its size while the head moves:
     r its radius, at [ahead, up] its centre from the skull's, neck [ahead, up] the way the neck leaves it,
     collar half the angle of the opening. */
  function helmet({ centre, forward, up, radius }, { r = 1.35, at = [0, 0], neck = [-1, -0.5], collar = 40 } = {}) {
    if (!(r >= 1)) throw new RangeError('a helmet is at least as big as the head in it');
    const along = ([ahead, high]) => add(scale(forward, ahead), scale(up, high));
    return { centre: add(centre, scale(along(at), radius)), radius: r * radius, neck: norm(along(neck)), collar_deg: collar };
  }

  Object.assign(C, { headgear, helmet });
  Object.assign(C, { SKULLS, skull, sculpt, eye, gapeLine, neckBlend, mark, landmarks, append });
  Object.assign(C, { TWO_TONE, SCUTE, FEATHER, VANE, RAYED, SKIN_PLATE, PLAIN, paint, plate, vane });
  Object.assign(C, { FUR, HAIR, MEMBRANE, BONE, flowAngle, comb, guardHairs, coat, merge, tension });
  Object.assign(C, { v: { add, sub, scale, dot, cross, len, norm }, resample, frames, twoBone, createMesh, loft, shear, tube, blob });
})();
