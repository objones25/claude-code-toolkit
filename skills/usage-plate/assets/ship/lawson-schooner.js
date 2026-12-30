/* <lawson-schooner>: the seven-masted schooner Thomas W. Lawson (1902) as an engraved side plate that carries one
   week: a mast's gaff sail is hoisted to that day's share, the hull sits as deep as the week is used, and the hold
   in cutaway carries one crate per unit of work. Set el.data; read el.anchors() (CSS px, final state) to place text.
   Needs atelier.js, creature-geom.js, machine-geom.js, creature-base.js.

   Sources.
   [ME] Marine Engineering, November 1902, pp. 560-564 (photographs and deck plan),
        https://archive.org/details/marineengineerin71902newy : waterline 368 ft, beam 50 ft, length over all of the
        hull 403 ft 4 in, lower masts 135 ft and 32 in thick, topmasts 58 ft, truck 155 ft above deck, bowsprit 85 ft,
        six hatches 17 ft 4 in long, deckhouses, double bottom 4 ft, two 10,000 lb stockless anchors.
   [W]  https://en.wikipedia.org/wiki/Thomas_W._Lawson_(ship) : 475 ft overall, keel to truck 189.25 ft, draught
        35.33 ft at 11,000 tons, depth of hold 32 ft, painted white when launched, deckhouses round mast 5 and abaft
        mast 6, naming the masts after the days of the week was discussed (marked "citation needed" there).
   Where they differ: [ME] says she draws 26 ft 6 in fully loaded and [W] 35.33 ft; [W]'s is used as the full-load
   mark, since it is her full 11,000 tons and gives the reading the most travel. [W] gives 395 ft on deck (other pages
   385); the deck here is 395 ft from the stem.

   Estimated from [ME]'s deck plan (scale from the 17 ft 4 in hatches): foremast 50 ft abaft the stem, masts 46 ft
   apart. Estimated from the 1902 photograph of her under sail (Wikimedia Commons, "Schooner 'Thomas W. Lawson'
   1902-1907a.jpg"): light draught 12 ft (no source found), boom and full-hoist heights, gaff length and peak, sheer.
   Design values: view angles, hull lines between the cited sizes, hold bay, crates, pennant, marks, water.
   Departures from the ship: all seven gaff sails are one width (hers spread wider on the spanker), so that only
   height differs; topsails, staysails and jibs stay furled, so nothing but a day's sail shows a height.
   Units are feet; y = 0 is the water; bow toward -x. */
(function () {
  const C = (globalThis.atelierCreature ??= {});
  const { add, sub, scale, cross, norm, dot } = C.v;
  const RAD = Math.PI / 180;
  const PALE_PAINT = 1, GREY_PAINT = -1, PAINTED = 18, ACCENT = 4, DARK = 8, PALE = 9, INK = 11;

  const DIM = {
    beam_ft: 50, waterline_ft: 368, on_deck_ft: 395, hull_ft: 403.33, truck_ft: 189.25, deck_ft: 34.25,
    lower_mast_ft: 135, topmast_ft: 58, bowsprit_ft: 85, double_bottom_ft: 4,
    light_ft: 12, loaded_ft: 35.33, design_ft: 22,
    boom_ft: 17, hoist_ft: 75, luff_ft: 1.6, sail_ft: 40, gaff_ft: 32, peak_deg: 16,
  };
  const STEM = -DIM.on_deck_ft / 2, BOW_END = -201.665, STERN_END = 201.665, HALF = DIM.beam_ft / 2;
  const MAST_x = Array.from({ length: 7 }, (_, i) => STEM + 50 + 46 * i);
  const BOWSPRIT_TIP = -262, BOOM_END = 213;
  /* the hold bay under the masts, in keel coordinates */
  const BAY = { x0: -150, x1: 132, y0: DIM.double_bottom_ft, y1: 33, bulkhead: 4 };
  const OPEN_ft = 90, PITCH_ft = 5.5, CRATE_ft = 4.4, GROUP_ft = 1.6, ROWS = 5;
  const VIEW = { yaw: 8, pitch: 4, at: [-24.5, 70, 0], span: [486, 226], radius: 260, ground: false };
  const ENTRANCE_s = 2.4;

  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const smooth = (k) => { const t = clamp(k, 0, 1); return t * t * (3 - 2 * t); };
  const lerp = (a, b, t) => a + (b - a) * t;

  /* ---- data ---- */

  function share(n, what) {
    if (!(typeof n === 'number' && n >= 0 && n <= 1)) throw new RangeError(`<lawson-schooner> ${what} is a number from 0 to 1, not ${JSON.stringify(n)}`);
  }
  function validate(data) {
    const fail = (why) => { throw new RangeError(`<lawson-schooner> ${why}`); };
    if (!Array.isArray(data?.days) || data.days.length !== 7) fail('data.days holds exactly 7 days');
    data.days.forEach((d, i) => {
      share(d.share, `days[${i}].share`);
      if (d.usual != null) share(d.usual, `days[${i}].usual`);
      if (!['past', 'today', 'ahead'].includes(d.state)) fail(`days[${i}].state is past, today or ahead, not ${JSON.stringify(d.state)}`);
      if (typeof d.label !== 'string') fail(`days[${i}].label is a string`);
    });
    if (data.load !== null) {
      if (typeof data.load !== 'object') fail('data.load is { used, pace } or null');
      share(data.load.used, 'load.used');
      share(data.load.pace, 'load.pace');
    }
    if (!Array.isArray(data.holds) || data.holds.length > 6) fail('data.holds is a list of up to 6 holds');
    data.holds.forEach((h, i) => {
      for (const k of ['main', 'sub']) if (!(Number.isInteger(h[k]) && h[k] >= 0)) fail(`holds[${i}].${k} is a whole number of crates, not ${JSON.stringify(h[k])}`);
      if (typeof h.label !== 'string') fail(`holds[${i}].label is a string`);
    });
    return data;
  }

  const draughtFor = (load) => load ? lerp(DIM.light_ft, DIM.loaded_ft, load.used) : DIM.design_ft;
  const shown = (day) => day.state === 'ahead' ? 0 : day.share;

  /* width of `cols` crates side by side, a wider gap after every fifth so they count in fives */
  const run_ft = (cols) => cols ? cols * PITCH_ft + Math.floor((cols - 1) / 5) * GROUP_ft : 0;

  /* compartments are equal unless one needs more room than its share; crates are never scaled */
  function layout(holds) {
    const n = holds.length;
    if (!n) return { windows: [], crates: [] };
    const room = BAY.x1 - BAY.x0 - BAY.bulkhead * (n - 1);
    const need = holds.map((h) => run_ft(Math.ceil((h.main + h.sub) / ROWS)) + 3);
    const over = room - need.reduce((a, b) => a + b, 0);
    if (over < 0) throw new RangeError('<lawson-schooner> more crates than the hull can show at their true size');
    const even = need.every((w) => w <= room / n) ? need.map(() => room / n) : need.map((w) => w + over / n);
    /* one or two kinds of work would open the whole side: a compartment is no wider than it needs to be */
    const widths = even.map((w, i) => Math.min(w, Math.max(need[i], OPEN_ft)));
    const windows = [], crates = [];
    let x = BAY.x0 + (room - widths.reduce((a, b) => a + b, 0)) / 2;
    holds.forEach((h, hold) => {
      const w = { x0: x, x1: x + widths[hold], y0: BAY.y0, y1: BAY.y1 };
      windows.push(w);
      x = w.x1 + BAY.bulkhead;
      let cols = 0;
      while (run_ft(cols + 1) + 3 <= widths[hold]) cols++;
      /* as few columns as the stack needs beyond ten, so a small count does not lie in one long line */
      cols = Math.max(Math.ceil((h.main + h.sub) / ROWS), Math.min(cols, 10));
      for (let k = 0; k < h.main + h.sub; k++) {
        const col = k % cols, row = Math.floor(k / cols);
        crates.push({ hold, sub: k >= h.main, x: w.x0 + 1.5 + run_ft(col) + (col && col % 5 === 0 ? GROUP_ft : 0) + PITCH_ft / 2, y: BAY.y0 + PITCH_ft * (row + 0.5) });
      }
    });
    return { windows, crates };
  }

  /* ---- the hull, in keel coordinates ---- */

  /* the sheer: the top of the bulwarks, raised over the forecastle and the poop */
  const top_ft = (x) => DIM.deck_ft + 5 + 7 * smooth((-150 - x) / 30) + 7 * smooth((x - 135) / 20);
  /* where the plating ends fore and aft at height y: a curved stem, and the counter overhanging the rudder */
  const bow_x = (y) => lerp(-184, BOW_END, clamp(y / 46, 0, 1) ** 1.6);
  const aft_x = (y) => y < 30 ? lerp(176, STERN_END, Math.sin(clamp(y / 30, 0, 1) * Math.PI / 2) ** 2.2) : STERN_END;
  function breadth(x, y) {
    const bow = bow_x(y), aft = aft_x(y);
    if (x < -130) return HALF * Math.max(0.03, Math.sin(clamp((x - bow) / (-130 - bow), 0, 1) * Math.PI / 2) ** 0.75);
    if (x > 130) return HALF * (0.45 + 0.55 * Math.sqrt(clamp((aft - x) / (aft - 130), 0, 1)));
    return HALF;
  }

  const vertex = (mesh, p, n, u, v, w, material) => mesh.v.push(...p, ...n, u, v, w, material) / 10 - 1;
  /* a flat quad, its normal turned toward `out` */
  function quad(mesh, pts, out, material, paint) {
    let n = norm(cross(sub(pts[2], pts[0]), sub(pts[3], pts[1])));
    if (!n.every(Number.isFinite) || !(Math.hypot(...n) > 0)) n = out;
    if (dot(n, out) < 0) n = scale(n, -1);
    const ids = pts.map((p) => vertex(mesh, p, n, p[0], p[1], paint, material));
    mesh.i.push(ids[0], ids[1], ids[2], ids[0], ids[2], ids[3]);
  }

  function plating(windows) {
    const mesh = C.createMesh();
    const xs = [...new Set([BOW_END, -198, -193, -186, -176, -165, -150, -140, -130, -90, -45, 0, 45, 90, 130, 143, 155, 168, 180, 190, 197, STERN_END,
      ...windows.flatMap((w) => [w.x0, w.x1])])].sort((a, b) => a - b);
    const levels = [0, 2, BAY.y0, 10, 18, 25, 30, BAY.y1, 36];
    const at = (x, row, side) => {
      const y = row < levels.length ? levels[row] : top_ft(x);
      const cx = x <= BOW_END ? bow_x(y) : x >= STERN_END ? aft_x(y) : clamp(x, bow_x(y), aft_x(y));
      return [cx, y, side * breadth(cx, y)];
    };
    for (const side of [1, -1]) {
      for (let i = 0; i < xs.length - 1; i++) {
        const mid = (xs[i] + xs[i + 1]) / 2;
        const open = side > 0 && windows.some((w) => mid > w.x0 && mid < w.x1);
        for (let row = 0; row < levels.length; row++) {
          if (open && levels[row] >= BAY.y0 && levels[row] < BAY.y1) continue;
          quad(mesh, [at(xs[i], row, side), at(xs[i + 1], row, side), at(xs[i + 1], row + 1, side), at(xs[i], row + 1, side)], [0, 0, side], PAINTED, PALE_PAINT);
        }
      }
    }
    /* the deck, five feet under the rail */
    for (let i = 0; i < xs.length - 1; i++) {
      const p = (x, side) => [x, top_ft(x) - 5, side * breadth(x, top_ft(x) - 5)];
      quad(mesh, [p(xs[i], 1), p(xs[i + 1], 1), p(xs[i + 1], -1), p(xs[i], -1)], [0, 1, 0], C.METAL, 1);
    }
    /* the transom */
    for (let row = 0; row < levels.length; row++) {
      quad(mesh, [at(STERN_END, row, 1), at(STERN_END, row, -1), at(STERN_END, row + 1, -1), at(STERN_END, row + 1, 1)], [1, 0, 0], PAINTED, PALE_PAINT);
    }
    return mesh;
  }

  /* an ink (or accent) line lying on the near side from x0 to x1 */
  function onSide(mesh, x0, x1, y, r, material, proud = 0.3) {
    const n = Math.max(1, Math.ceil((x1 - x0) / 12));
    const p = (k) => { const x = lerp(x0, x1, k / n), h = typeof y === 'function' ? y(x) : y; return [x, h, breadth(clamp(x, bow_x(h), aft_x(h)), h) + proud]; };
    for (let k = 0; k < n; k++) C.bar(mesh, p(k), p(k + 1), r, material);
  }

  const LADDERS = [-168, 158];
  const tick_y = (k) => lerp(DIM.light_ft, DIM.loaded_ft, k);

  /* everything fixed to the hull: plating, hold bay, rails, anchors and the draught marks */
  function hullParts(data) {
    const { windows, crates } = layout(data.holds);
    const skin = plating(windows), mesh = C.createMesh(), cargo = C.createMesh();
    C.append(mesh, skin);
    onSide(mesh, BOW_END + 0.5, STERN_END - 0.5, top_ft, 0.7, INK);
    onSide(mesh, bow_x(0) + 1, aft_x(0.5) - 1, 0.6, 0.6, INK);
    for (const w of windows) {
      C.box(mesh, { at: [(w.x0 + w.x1) / 2, (w.y0 + w.y1) / 2, 14], size: [w.x1 - w.x0 + 4, w.y1 - w.y0 + 3, 1], material: PALE_PAINT });
      const z = HALF + 0.3, c = [[w.x0, w.y0, z], [w.x1, w.y0, z], [w.x1, w.y1, z], [w.x0, w.y1, z]];
      c.forEach((p, i) => C.bar(mesh, p, c[(i + 1) % 4], 0.55, INK));
    }
    for (const c of crates) {
      C.box(cargo, { at: [c.x, c.y, 20], size: [CRATE_ft, CRATE_ft, 3], material: PALE });
      if (c.sub) C.box(cargo, { at: [c.x, c.y, 21.8], size: [CRATE_ft - 0.9, 1.5, 0.6], material: DARK });
    }
    /* the stockless anchor hung at the bow: shank, crown and two flukes standing up beside it */
    const az = breadth(-188, 32) + 1.5;
    C.bar(mesh, [-188, 38, az], [-188, 27, az], 0.6, INK);
    C.bar(mesh, [-191.5, 27, az], [-184.5, 27, az], 1.1, INK);
    for (const side of [-1, 1]) C.bar(mesh, [-188 + side * 3.5, 27, az], [-188 + side * 4.2, 31.5, az], 0.7, INK);
    if (data.load) {
      onSide(mesh, -196, STERN_END - 1, DIM.loaded_ft, 1.3, ACCENT, 0.6);
      for (const x of LADDERS) {
        const z = breadth(x, 24) + 0.6;
        C.bar(mesh, [x, tick_y(0), z], [x, tick_y(1), z], 0.3, INK);
        for (let k = 0; k <= 10; k++) {
          const half = k % 5 ? 2.2 : 4.5;
          onSide(mesh, x - half, x + half, tick_y(k / 10), k % 5 ? 0.3 : 0.45, INK, 0.5);
        }
      }
      /* the pace: a solid pointer at each ladder, inboard of the ticks */
      for (const [x, way] of [[LADDERS[0], 1], [LADDERS[1], -1]]) {
        const y = tick_y(data.load.pace), tip = x + way * 5.5;
        C.prism(mesh, [[tip, y], [tip + way * 7, y + 2.6], [tip + way * 7, y - 2.6]], 0.8, { at: [0, 0, HALF + 2], material: INK });
      }
    }
    return { plating: skin, hull: mesh, cargo, windows, crates };
  }

  /* ---- deck, spars and standing rigging, in keel coordinates ---- */

  function rigParts(data) {
    const mesh = C.createMesh(), D = DIM.deck_ft, TRUCK = DIM.truck_ft, cap = DIM.double_bottom_ft + DIM.lower_mast_ft;
    const house = (x0, x1, y0, h, half = 15) => {
      C.box(mesh, { at: [(x0 + x1) / 2, y0 + h / 2, 0], size: [x1 - x0, h, half * 2], material: C.METAL });
      C.bar(mesh, [x0 - 0.8, y0 + h, half + 0.3], [x1 + 0.8, y0 + h, half + 0.3], 0.6, INK);
      for (const k of C.row(Math.max(2, Math.floor((x1 - x0) / 8)), { seed: x0 + 500 | 0 })) C.box(mesh, { at: [x0 + k * (x1 - x0), y0 + h - 3, half + 0.2], size: [1.6, 1.8, 0.4], material: DARK });
    };
    house(MAST_x[4] - 14, MAST_x[4] + 12, D, 10);
    house(MAST_x[5] + 6, MAST_x[5] + 30, D, 9.5);
    house(146, 190, D + 7, 8.5, 14);
    /* the boats at the stern, under davits */
    for (const [x0, x1, z] of [[166, 188, 19], [172, 194, -19]]) {
      C.prism(mesh, [[x0, 53], [x0 + 4, 49], [x1 - 4, 49], [x1, 53]], 7, { at: [0, 0, z], material: C.METAL });
      for (const x of [x0 + 3, x1 - 3]) C.bar(mesh, [x, 45, z], [x, 56, z], 0.45, INK);
    }
    MAST_x.forEach((x, i) => {
      C.lathe(mesh, [[1.33, DIM.double_bottom_ft], [1.33, D + 92, 1], [1.15, cap, 1], [0, cap]], { at: [x, 0, 0], segments: 10, material: INK });
      C.lathe(mesh, [[0.85, TRUCK - DIM.topmast_ft], [0.45, TRUCK - 1.2, 1], [1.1, TRUCK - 1.2, 1], [1.1, TRUCK, 1], [0, TRUCK]], { at: [x, 0, 0], segments: 8, material: INK });
      C.box(mesh, { at: [x, cap - 6, 0], size: [8, 0.9, 8], material: INK });
      /* shrouds on the far side only: they never cross a sail */
      for (const [dx, y] of [[5, cap - 6], [11, cap - 6], [7, TRUCK - 6]]) C.bar(mesh, [x + dx, y > cap ? cap - 6 : D, y > cap ? -5 : -HALF + 1], [x, y, 0], 0.22, INK);
      if (i) C.bar(mesh, [MAST_x[i - 1], TRUCK - 2, 0], [x, TRUCK - 2, 0], 0.18, INK);
    });
    /* bowsprit, its stays and the head sails furled along them */
    const heel = [-180, 44, 0], tip = [BOWSPRIT_TIP, 44 + 82 * Math.tan(15 * RAD), 0];
    C.bar(mesh, heel, tip, 1.2, INK);
    const along = (k) => add(heel, scale(sub(tip, heel), k));
    for (const [k, y] of [[0.3, cap - 6], [0.55, cap], [0.78, TRUCK - 22], [0.99, TRUCK - 4]]) {
      const foot = along(k), head = [MAST_x[0], y, 0];
      C.bar(mesh, foot, head, 0.22, INK);
      C.bar(mesh, add(foot, scale(sub(head, foot), 0.05)), add(foot, scale(sub(head, foot), 0.34)), 0.9, PALE);
    }
    /* bobstay and the dolphin striker */
    const strike = [-232, 36, 0];
    for (const [a, b] of [[along(0.62), strike], [strike, tip], [strike, [-190, 12, 0]]]) C.bar(mesh, a, b, 0.35, INK);
    /* booms; the spanker's runs out over the stern */
    MAST_x.forEach((x, i) => C.bar(mesh, [x, D + DIM.boom_ft, 0], [i === 6 ? BOOM_END : x + DIM.sail_ft + 0.5, D + DIM.boom_ft + 0.8, 0], 0.7, INK));
    /* today: a long swallow-tailed pennant at the truck. usual: a batten across the mast at that hoist */
    data.days.forEach((day, i) => {
      const x = MAST_x[i];
      if (day.state === 'today') {
        C.prism(mesh, [[x + 0.5, TRUCK - 9], [x + 33, TRUCK - 11.5], [x + 24, TRUCK - 7.5], [x + 35, TRUCK - 3], [x + 0.5, TRUCK - 0.2]], 0.6, { at: [0, 0, 0.8], material: INK });
      }
      if (day.usual != null) {
        const y = D + DIM.boom_ft + day.usual * DIM.hoist_ft;
        C.bar(mesh, [x - 5.5, y, 4.5], [x + 4, y, 4.5], 0.8, INK);
        C.prism(mesh, [[x - 5.5, y - 2], [x - 2.5, y], [x - 5.5, y + 2]], 0.8, { at: [0, 0, 4.5], material: INK });
      }
    });
    return mesh;
  }

  /* ---- sails ---- */

  /* one gaff sail hoisted `s` of the way, keel coordinates; 0 is furled on the boom */
  function sail(mast, s) {
    const mesh = C.createMesh(), x = mast + DIM.luff_ft, foot = DIM.deck_ft + DIM.boom_ft, throat = foot + s * DIM.hoist_ft;
    if (s <= 0) {
      for (const [a, b, r] of [[0, 13, 1.7], [12.5, 27, 2.1], [26.5, 37, 1.5]]) C.lathe(mesh, [[0, a], [r * 0.7, a + 0.6], [r, a + 3], [r * 0.85, b - 2], [0, b]], { at: [x, foot + 1.9, 0], axis: 'x', segments: 8, material: PALE });
      for (const a of [6, 13, 20, 27, 33]) C.bar(mesh, [x + a, foot, 2.2], [x + a + 0.6, foot + 4, 2.2], 0.3, INK);
      return mesh;
    }
    const angle = DIM.peak_deg * RAD * Math.min(1, s * 8);
    const throat_p = [x, throat], peak = [x + DIM.gaff_ft * Math.cos(angle), throat + DIM.gaff_ft * Math.sin(angle)];
    const tack = [x, foot + 0.8], clew = [mast + DIM.sail_ft, foot + 1.4];
    const N = 8, at = (i, j) => {
      const a = i / N, b = j / N;
      const low = [lerp(tack[0], clew[0], a), lerp(tack[1], clew[1], a)], high = [lerp(throat_p[0], peak[0], a), lerp(throat_p[1], peak[1], a)];
      return [lerp(low[0], high[0], b), lerp(low[1], high[1], b), 2.6 * Math.sin(Math.PI * a) * Math.sin(Math.PI * b) * Math.min(1, s * 4)];
    };
    const base = mesh.v.length / 10;
    for (let j = 0; j <= N; j++) for (let i = 0; i <= N; i++) {
      const p = at(i, j);
      const n = norm([-0.3 * Math.cos(Math.PI * i / N) * Math.sin(Math.PI * j / N), -0.15 * Math.sin(Math.PI * i / N) * Math.cos(Math.PI * j / N), 1]);
      /* v runs along the boom, so the strokes stand like the cloths' seams */
      vertex(mesh, p, n, p[1], p[0] - mast, GREY_PAINT, PAINTED);
    }
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
      const a = base + j * (N + 1) + i;
      mesh.i.push(a, a + 1, a + N + 2, a, a + N + 2, a + N + 1);
    }
    const z = 0.3, p3 = ([px, py], d = z) => [px, py, d];
    C.bar(mesh, p3(throat_p), p3(peak), 0.85, INK);
    C.bar(mesh, p3(clew), p3(peak), 0.45, INK);
    C.bar(mesh, p3(tack), p3(clew), 0.45, INK);
    C.bar(mesh, p3(tack), p3(throat_p), 0.45, INK);
    return mesh;
  }

  /* ---- the water: it never moves ---- */

  function water(windows, draught_ft) {
    const mesh = C.createMesh(), z = HALF + 1.2;
    const dash = (x0, x1, y, r) => {
      /* broken where the hull is cut open, so no line crosses a crate */
      let spans = [[x0, x1]];
      for (const w of windows) {
        if (y < w.y0 - draught_ft - 0.5 || y > w.y1 - draught_ft + 0.5) continue;
        spans = spans.flatMap(([a, b]) => b <= w.x0 || a >= w.x1 ? [[a, b]] : [[a, w.x0 - 0.5], [w.x1 + 0.5, b]]);
      }
      for (const [a, b] of spans) if (b - a > 1) C.bar(mesh, [a, y, z], [b, y, z], r, INK);
    };
    dash(-266, 217, 0, 0.8);
    /* the waterline carried across the cutaway as a broken line on the hold's far side, behind the crates */
    for (const w of windows) {
      if (w.y0 - draught_ft > 0 || w.y1 - draught_ft < 0) continue;
      for (let x = w.x0 + 1; x < w.x1 - 3; x += 7) C.bar(mesh, [x, 0, 15.5], [Math.min(x + 3.5, w.x1 - 1), 0, 15.5], 0.3, INK);
    }
    /* close-ruled over the submerged hull, so its depth reads as a tone; open water only a few strokes. The draught
       ladders are left clear */
    const clear = (x0, x1, y, r) => {
      let from = x0;
      for (const x of LADDERS) if (x + 14 > from && x - 14 < x1) { if (x - 14 > from) dash(from, x - 14, y, r); from = x + 14; }
      if (x1 > from) dash(from, x1, y, r);
    };
    for (let row = 0, y = -2.6; y > -draught_ft + 1; row++, y -= 2.6) {
      const bow = bow_x(y + draught_ft) + 1, aft = aft_x(y + draught_ft) - 1;
      for (const [k, x] of C.row(16, { jitter: 0.6, seed: 31 + row }).entries()) {
        const at = lerp(bow, aft, x), half = 3.5 + 6 * ((k * 0.618 + row * 0.31) % 1);
        clear(Math.max(bow, at - half), Math.min(aft, at + half), y, 0.33);
      }
    }
    for (const [i, [y, n]] of [[-4, 9], [-12, 7], [-22, 5], [-33, 3]].entries()) {
      for (const [k, x] of C.row(n, { jitter: 0.8, seed: 7 + i }).entries()) {
        const half = 3 + 5 * ((k * 0.618 + i * 0.31) % 1);
        for (const [a, b] of [[-266, bow_x(y + draught_ft) - 2], [aft_x(y + draught_ft) + 2, 219]]) {
          const at = lerp(a, b, x);
          dash(Math.max(a, at - half), Math.min(b, at + half), y, 0.25);
        }
      }
    }
    return mesh;
  }

  /* ---- the whole plate ---- */

  const sink = (mesh, d) => {
    const out = { v: mesh.v.slice(), i: mesh.i };
    for (let i = 1; i < out.v.length; i += 10) out.v[i] -= d;
    return out;
  };
  const fixed = (data) => ({ ...hullParts(validate(data)), rig: rigParts(data) });
  /* `k` runs 0 to 1 through the entrance: the sails go up and the hull settles the last few feet */
  function scene(data, k = 1, parts = fixed(data)) {
    const e = smooth(k), target_ft = draughtFor(data.load), draught_ft = target_ft - 4 * (1 - e);
    const hoisted = data.days.map((d) => shown(d) * e);
    return {
      draught_ft, windows: parts.windows, crates: parts.crates,
      throats_ft: hoisted.map((s) => DIM.deck_ft + DIM.boom_ft + s * DIM.hoist_ft - draught_ft),
      plating: sink(parts.plating, draught_ft), hull: sink(parts.hull, draught_ft), cargo: sink(parts.cargo, draught_ft), rig: sink(parts.rig, draught_ft),
      sails: hoisted.map((s, i) => sink(sail(MAST_x[i], s), draught_ft)),
      water: water(parts.windows, draught_ft),
    };
  }

  /* CSS pixels in a w x h stage, the same camera creature-base draws with */
  function project(p, w, h, view = VIEW, zoom = 1) {
    const y = view.yaw * RAD, t = view.pitch * RAD;
    const toward = [Math.sin(y) * Math.cos(t), Math.sin(t), Math.cos(y) * Math.cos(t)], right = [Math.cos(y), 0, -Math.sin(y)];
    const d = sub(p, view.at), unit = Math.min(w / view.span[0], h / view.span[1]) * zoom;
    return [w / 2 + dot(d, right) * unit, h / 2 - dot(d, cross(toward, right)) * unit];
  }

  function anchors(data, w, h, view = VIEW, zoom = 1) {
    validate(data);
    const at = (p) => project(p, w, h, view, zoom), d = draughtFor(data.load), deck = DIM.deck_ft - d;
    const LABEL_x = -196; /* the forward end of the stripe, so a label can sit clear ahead of the bow */
    const mark = data.load && at([LABEL_x, DIM.loaded_ft - d, HALF]);
    return {
      masts: MAST_x.map((x) => {
        const [sx, deck_y] = at([x, deck, 0]);
        return { x: sx, deck_y, full_y: at([x, deck + DIM.boom_ft + DIM.hoist_ft, 0])[1] };
      }),
      holds: layout(data.holds).windows.map((win) => {
        const a = at([win.x0, win.y1 - d, HALF]), b = at([win.x1, win.y1 - d, HALF]);
        return { x: (a[0] + b[0]) / 2, y: (a[1] + b[1]) / 2, width: b[0] - a[0] };
      }),
      waterline_y: at([0, 0, HALF])[1],
      load_line: mark ? { x: mark[0], y: mark[1] } : null,
      load_line_ft: LABEL_x,
    };
  }

  const pct = (s) => `${Math.round(s * 100)}%`;
  function describe(data) {
    if (!data) return 'The schooner Thomas W. Lawson, seven masts, no data yet.';
    const days = data.days.map((d) => d.state === 'ahead' ? `${d.label} ahead` : `${d.label} ${pct(d.share)}${d.state === 'today' ? ' (today)' : ''}${d.usual != null ? `, usually ${pct(d.usual)}` : ''}`);
    const load = data.load ? `Loaded to ${pct(data.load.used)} of the limit, pace ${pct(data.load.pace)}.` : 'Share of the limit unknown.';
    const holds = data.holds.length ? ` Crates (main + sub): ${data.holds.map((h) => `${h.label} ${h.main} + ${h.sub}`).join('; ')}.` : '';
    return `Sail hoisted by day: ${days.join('; ')}. ${load}${holds}`;
  }

  C.lawson = { DIM, MAST_x, VIEW, CRATE_ft, ENTRANCE_s, validate, layout, scene, sail, project, anchors, describe };
  if (!C.AtelierCreature) return;

  class LawsonSchooner extends C.AtelierCreature {
    get animal() { return 'Schooner Thomas W. Lawson'; }
    get action() { return 'Hoist'; }
    get view() { return VIEW; }

    connectedCallback() {
      /* data set before the element was defined sits on the instance and hides the setter */
      if (Object.hasOwn(this, 'data')) { const d = this.data; delete this.data; this.data = d; }
      super.connectedCallback();
    }
    get data() { return this.week ?? null; }
    set data(data) {
      const parts = fixed(data); /* throws before anything changes */
      this.week = structuredClone(data);
      this.parts = parts;
      if (this.abort) { this.draw(); this.moved(); }
    }

    anchors() {
      if (!this.week || !this.stage) return null;
      const s = this.stage, a = anchors(this.week, s.clientWidth, s.clientHeight, { ...VIEW, yaw: VIEW.yaw + this.turn }, this.knobs?.scale ?? 1);
      const x = s.offsetLeft, y = s.offsetTop;
      return {
        masts: a.masts.map((m) => ({ x: m.x + x, deck_y: m.deck_y + y, full_y: m.full_y + y })),
        holds: a.holds.map((h) => ({ ...h, x: h.x + x, y: h.y + y })),
        waterline_y: a.waterline_y + y,
        load_line: a.load_line && { x: a.load_line.x + x, y: a.load_line.y + y },
      };
    }
    moved() { if (this.week) this.dispatchEvent(new CustomEvent('anchors')); }

    reset() { this.t_s = 0; }
    pose() { this.t_s = ENTRANCE_s; }
    step(dt_s) {
      this.t_s = Math.min(ENTRANCE_s, this.t_s + dt_s);
      if (this.t_s === ENTRANCE_s) { this.stop(); queueMicrotask(() => this.moved()); }
    }
    /* the entrance plays once and the plate is then still: no frame loop, and nothing to pause or press */
    sync() {
      if (this.t_s >= ENTRANCE_s) this.stop(); else super.sync();
      if (this.act) this.act.hidden = this.pauser.hidden = true;
    }
    fit() { super.fit(); if (this.abort) this.moved(); }
    build(mesh) {
      if (!this.week) return {};
      const s = scene(this.week, this.t_s / ENTRANCE_s, this.parts);
      for (const part of [s.hull, s.cargo, s.rig, s.water, ...s.sails]) C.append(mesh, part);
      return {};
    }
    describe() { return describe(this.week); }
  }
  C.AtelierCreature.define('lawson-schooner', LawsonSchooner);
})();
