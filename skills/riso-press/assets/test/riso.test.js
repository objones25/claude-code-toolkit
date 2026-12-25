// Contents (approximate line numbers)
//    11  helpers
//    34  solver, options and seeds
//   120  ink suggestion
//   189  dots and drum streaks
//   236  one test per press behaviour
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { INKS, separate, predict, buildSeparation, printPixels, deltaE, targetColor, suggestInks, reconstructionError } from '../riso.js';

const PAPER = '#f5f1e8';
function rng(seed) {
  return () => (seed = (seed * 48271) % 2147483647) / 2147483647;
}
const solid = (w, h, [r, g, b]) => {
  const data = new Uint8ClampedArray(w * h * 4);
  for (let i = 0; i < data.length; i += 4) data.set([r, g, b, 255], i);
  return { data, width: w, height: h };
};
const QUIET = { misregistration_px: 0, misregistration_deg: 0, unevenness: 0, streaks: 0, starve: 0, speckle: 0, texture: 0, dotGain: 0 };

for (const inks of [['fluorescent-pink', 'blue'], ['fluorescent-pink', 'blue', 'yellow'], ['bright-red', 'teal', 'sunflower']]) {
  test(`known mixes recover their coverages: ${inks}`, () => {
    const r = rng(7);
    const o = { inks, paper: PAPER };
    for (let n = 0; n < 60; n++) {
      const truth = inks.map(() => 0.05 + 0.9 * r());
      const got = separate(predict(truth, o), o);
      truth.forEach((t, i) => assert.ok(Math.abs(got[i] - t) < 0.03, `${truth} -> ${got}`));
    }
  });
}

test('four inks reproduce the colour of a known mix', () => {
  const r = rng(11);
  const o = { inks: ['fluorescent-pink', 'blue', 'yellow', 'black'], paper: PAPER };
  for (let n = 0; n < 40; n++) {
    const want = predict(o.inks.map(() => r() * 0.8), o);
    const de = deltaE(predict(separate(want, o), o), want);
    assert.ok(de.ok < 0.01, `deltaE ok ${de.ok}`);
  }
});

test('property: coverages are finite and within [0,1] for any colour and ink set', () => {
  const r = rng(3);
  for (let n = 0; n < 400; n++) {
    const pool = [...INKS];
    const inks = Array.from({ length: 2 + Math.floor(r() * 3) }, () => pool.splice(Math.floor(r() * pool.length), 1)[0].id);
    for (const a of separate([r() * 255, r() * 255, r() * 255], { inks, paper: PAPER })) {
      assert.ok(Number.isFinite(a) && a >= 0 && a <= 1, `${inks}: ${a}`);
    }
  }
});

test('paper colour takes no ink', () => {
  const o = { inks: ['fluorescent-pink', 'blue'], paper: PAPER };
  for (const a of separate(predict([0, 0], o), o)) assert.ok(a < 0.01, `${a}`);
});

test('lookup table agrees with the exact solve', () => {
  const o = { inks: ['fluorescent-pink', 'blue', 'yellow'], paper: PAPER };
  const lut = buildSeparation(o);
  const r = rng(5);
  let sum = 0;
  for (let n = 0; n < 200; n++) {
    const rgb = [r() * 255, r() * 255, r() * 255];
    sum += deltaE(predict(lut.lookup(rgb), o), predict(separate(targetColor(rgb, lut.options), o), o)).ok;
  }
  assert.ok(sum / 200 < 0.02, `mean ${sum / 200}`);
});

test('unknown ink, wrong ink count and repeated ink are rejected', () => {
  const img = solid(4, 4, [0, 0, 0]);
  assert.throws(() => printPixels(img, { inks: ['mauve-ish', 'blue'] }), RangeError);
  assert.throws(() => printPixels(img, { inks: ['blue'] }), RangeError);
  assert.throws(() => printPixels(img, { inks: ['blue', 'blue'] }), RangeError);
  assert.throws(() => printPixels(img, { screen: 'lines' }), RangeError);
});

test('same seed gives identical pixels, another seed does not', () => {
  const img = solid(120, 90, [180, 90, 120]);
  for (const screen of ['am', 'grain']) {
    const a = printPixels(img, { seed: 4, screen });
    assert.deepEqual(printPixels(img, { seed: 4, screen }).data, a.data);
    assert.notDeepEqual(printPixels(img, { seed: 5, screen }).data, a.data);
  }
});

const linear = (v) => (v <= 10.31475 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4);
for (const screen of ['am', 'grain']) {
  test(`${screen} screen keeps the mean light of the solved mix`, () => {
    const o = { inks: ['fluorescent-pink', 'blue'], paper: PAPER, screen, pitch_px: 8, toneMap: 0, ...QUIET };
    for (const rgb of [[240, 200, 220], [150, 120, 190], [70, 80, 150]]) {
      const out = printPixels(solid(256, 256, rgb), o);
      const want = predict(separate(targetColor(rgb, o), o), o);
      for (let c = 0; c < 3; c++) {
        let sum = 0;
        for (let i = c; i < out.data.length; i += 4) sum += linear(out.data[i]);
        assert.ok(Math.abs(sum / 65536 - linear(want[c])) < 0.035, `${rgb} channel ${c}: ${sum / 65536} vs ${linear(want[c])}`);
      }
    }
  });
}

test('plate view is black ink only and margin grows the sheet', () => {
  const out = printPixels(solid(40, 30, [90, 60, 140]), { plate: 'blue', margin_px: 5 });
  assert.deepEqual([out.width, out.height], [50, 40]);
  for (let i = 0; i < out.data.length; i += 4) assert.ok(out.data[i] === out.data[i + 1] && out.data[i] === out.data[i + 2]);
  assert.ok(out.data.some((v, i) => i % 4 === 0 && v < 40), 'has black dots');
  assert.equal(out.data[0], 255);
});

test('malformed numeric options are rejected instead of printing garbage', () => {
  const img = solid(4, 4, [0, 0, 0]);
  for (const bad of [{ angles_deg: [15] }, { pitch_scales: [1, 0] }, { pitch_px: -3 }, { seed: NaN }, { opacity: 2 }, { margin_px: Infinity }]) {
    assert.throws(() => printPixels(img, bad), RangeError, JSON.stringify(bad));
  }
});

// Blocks of flat colour, one row per [colour, share of the height].
function blocks(rows, w = 32, h = 80) {
  const img = solid(w, h, [0, 0, 0]);
  let y = 0;
  for (const [rgb, share] of rows) {
    for (const end = y + Math.round(share * h); y < end && y < h; y++) {
      for (let x = 0; x < w; x++) img.data.set([...rgb, 255], (y * w + x) * 4);
    }
  }
  return img;
}
const ORANGE_SUIT = blocks([[[222, 82, 40], 0.5], [[30, 30, 40], 0.25], [[190, 205, 215], 0.25]]);
const GARDEN = blocks([[[60, 130, 70], 0.3], [[250, 210, 40], 0.2], [[190, 40, 90], 0.2], [[240, 235, 225], 0.15], [[40, 50, 90], 0.15]]);
const POOL = ['fluorescent-pink', 'blue', 'yellow', 'black', 'orange', 'teal', 'green', 'bright-red', 'sunflower', 'federal-blue', 'aqua', 'purple'];

const subsets = (list, n) => (n === 0 ? [[]] : list.flatMap((v, i) => subsets(list.slice(i + 1), n - 1).map((rest) => [v, ...rest])));
for (const count of [2, 3, 4]) {
  test(`suggestInks finds the exhaustive best ${count}-ink set of a 12-ink pool`, () => {
    for (const img of [ORANGE_SUIT, GARDEN]) {
      let best = { score: Infinity };
      for (const inks of subsets(POOL, count)) {
        const [only] = suggestInks(img, count, { candidates: inks });
        if (only.score < best.score) best = only;
      }
      const [got] = suggestInks(img, count, { candidates: POOL });
      assert.ok(got.score <= best.score + 0.05, `got ${got.inks} ${got.score}, best ${best.inks} ${best.score}`);
    }
  });
}

test('suggestInks returns three different sets, best first, with scores that match the reconstruction error', () => {
  const found = suggestInks(ORANGE_SUIT, 2);
  assert.equal(found.length, 3);
  assert.equal(new Set(found.map((f) => [...f.inks].sort().join())).size, 3);
  assert.ok(found[0].score <= found[1].score && found[1].score <= found[2].score);
  const full = reconstructionError(ORANGE_SUIT, { inks: found[0].inks }, 1).toSource.lab;
  assert.ok(Math.abs(full - found[0].deltaE) < 2.5, `${full} vs ${found[0].deltaE}`);
  assert.ok(found[0].score < reconstructionError(ORANGE_SUIT, { inks: ['fluorescent-pink', 'blue'] }, 1).toSource.lab - 5, 'much better than pink and blue on orange');
});

test('suggestInks reports hue loss, and ranks a set that keeps two hues apart above a closer one that merges them', () => {
  // mostly dark orange with some lime: sunflower and black match the lightness but print both the same hue
  const image = solid(60, 10, [200, 110, 40]);
  for (let i = 0; i < 60 * 4 * 4; i += 4) image.data.set([150, 180, 50, 255], i);
  const [merged] = suggestInks(image, 2, { candidates: ['sunflower', 'black'] });
  const [kept] = suggestInks(image, 2, { candidates: ['yellow', 'fluorescent-pink'] });
  // yellow and pink only half keep them apart (the darker lime needs pink to reach its lightness)
  assert.ok(merged.hueLoss > 60 && kept.hueLoss < merged.hueLoss - 40, `merged ${merged.hueLoss}, kept ${kept.hueLoss}`);
  assert.ok(suggestInks(image, 2, { candidates: ['orange', 'green'] })[0].hueLoss < 5, 'an ink for each hue loses nothing');
  assert.ok(kept.score < merged.score, `kept ${kept.score}, merged ${merged.score}`);
  assert.equal(suggestInks(solid(8, 8, [90, 90, 90]), 2)[0].hueLoss, 0, 'a grey image has no hue to lose');
});

test('pulls prints only the first drums, in place, for the pull sequence', () => {
  const image = solid(16, 16, [61, 30, 130]); // dark violet: needs both inks
  const options = { ...QUIET, inks: ['fluorescent-pink', 'blue'], seed: 4 };
  const full = printPixels(image, options), both = printPixels(image, { ...options, pulls: 2 }), first = printPixels(image, { ...options, pulls: 1 });
  assert.deepEqual(both.data, full.data);
  const mean = (p, c) => p.data.reduce((t, v, i) => (i % 4 === c ? t + v : t), 0) / (p.width * p.height);
  assert.ok(mean(first, 0) > mean(full, 0) + 40, `no blue yet, so more red: ${mean(first, 0)} vs ${mean(full, 0)}`);
  assert.ok(mean(first, 1) < 200, 'the pink drum is already down');
  for (const pulls of [0, 1.5, 5]) assert.throws(() => printPixels(image, { pulls }), RangeError);
});

test('suggestInks rejects a bad ink count or pool', () => {
  assert.throws(() => suggestInks(GARDEN, 5), RangeError);
  assert.throws(() => suggestInks(GARDEN, 3, { candidates: ['blue', 'black'] }), RangeError);
});

// Darkness of each 10x10 halftone cell of a plate, screen angle 0.
function cellInk({ data, width, height }) {
  const cells = [];
  for (let y = 0; y + 10 <= height; y += 10) {
    for (let x = 0; x + 10 <= width; x += 10) {
      let sum = 0;
      for (let j = 0; j < 10; j++) for (let i = 0; i < 10; i++) sum += 1 - linear(data[((y + j) * width + x + i) * 4]);
      cells.push(sum / 100);
    }
  }
  const mean = cells.reduce((t, v) => t + v, 0) / cells.length;
  return { mean, spread: Math.sqrt(cells.reduce((t, v) => t + (v - mean) ** 2, 0) / cells.length) / mean };
}

test('stencil dots differ in size from dot to dot, keep the tone, and follow the seed', () => {
  const img = solid(200, 200, [150, 160, 215]);
  const o = { plate: 'blue', angles_deg: [0, 0], pitch_px: 10 };
  const even = cellInk(printPixels(img, { ...o, dotJitter: 0 }));
  const rough = printPixels(img, o);
  const got = cellInk(rough);
  assert.ok(even.mean > 0.08 && even.mean < 0.7, `test needs a midtone, got ${even.mean}`);
  assert.ok(even.spread < 0.02, `even dots ${even.spread}`);
  assert.ok(got.spread > 0.07 && got.spread < 0.3, `jittered dots ${got.spread}`);
  assert.ok(Math.abs(got.mean / even.mean - 1) < 0.06, `tone ${got.mean} vs ${even.mean}`);
  assert.deepEqual(printPixels(img, o).data, rough.data);
  assert.notDeepEqual(printPixels(img, { ...o, seed: 2 }).data, rough.data);
});

test('drum streaks change width and strength down the sheet', () => {
  const pink = predict([1, 0], { inks: ['fluorescent-pink', 'blue'], paper: PAPER });
  const o = { ...QUIET, paper: PAPER, inks: ['fluorescent-pink', 'blue'], streaks: 0.4, toneMap: 0, dotJitter: 0 };
  const out = printPixels(solid(400, 600, pink), o);
  // light let through per column, in the top and the bottom third of the sheet
  const profile = (from) => Array.from({ length: 400 }, (_, x) => {
    let sum = 0;
    for (let y = from; y < from + 200; y++) sum += linear(out.data[(y * 400 + x) * 4 + 1]);
    return sum / 200;
  });
  const [top, bottom] = [profile(0), profile(400)];
  const spread = (p) => Math.max(...p) - Math.min(...p);
  assert.ok(spread(top) > 0.01 && spread(bottom) > 0.01, `no streaks: ${spread(top)} ${spread(bottom)}`);
  const centre = (p) => { const m = p.reduce((t, v) => t + v, 0) / p.length; return p.map((v) => v - m); };
  const [a, b] = [centre(top), centre(bottom)];
  const corr = a.reduce((t, v, i) => t + v * b[i], 0) / Math.sqrt(a.reduce((t, v) => t + v * v, 0) * b.reduce((t, v) => t + v * v, 0));
  assert.ok(corr < 0.8, `top and bottom stripes are the same: ${corr}`);
});

// ---------- press behaviour, each pinned down on its own ----------
const PAIR = { ...QUIET, inks: ['fluorescent-pink', 'blue'], paper: PAPER, dotJitter: 0, seed: 4 };
const channel = (p, c) => Array.from({ length: p.width * p.height }, (_, i) => p.data[i * 4 + c]);
const meanOf = (a) => a.reduce((t, v) => t + v, 0) / a.length;
// a square of one colour in the middle of a white sheet
function square(size, side, rgb) {
  const image = solid(size, size, [255, 255, 255]);
  const from = (size - side) / 2;
  for (let y = from; y < from + side; y++) for (let x = from; x < from + side; x++) image.data.set([...rgb, 255], (y * size + x) * 4);
  return image;
}
const region = (p, c, x0, y0, x1, y1) => {
  const out = [];
  for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) out.push(p.data[(y * p.width + x) * 4 + c]);
  return meanOf(out);
};

test('a transparent image prints as bare paper', () => {
  const clear = { data: new Uint8ClampedArray(32 * 32 * 4), width: 32, height: 32 };
  assert.deepEqual(printPixels(clear, PAIR).data, printPixels(solid(32, 32, [255, 255, 255]), PAIR).data);
});

test('the plates drop stray flecks and close up near-solids', () => {
  const lut = buildSeparation(PAIR);
  const towardPink = (t) => [255, 0x48, 0xb0].map((v) => Math.round(255 + t * (v - 255)));
  const colourWith = (lo, hi) => {
    for (let t = 0; t <= 1; t += 0.002) {
      const [pink, blue] = lut.lookup(towardPink(t));
      if (pink > lo && pink < hi && blue < 0.02) return towardPink(t);
    }
    assert.fail(`no colour with pink coverage in ${lo}..${hi}`);
  };
  const plate = (rgb) => channel(printPixels(solid(32, 32, rgb), { ...PAIR, plate: 'fluorescent-pink' }), 0);
  assert.ok(plate(colourWith(0.01, 0.028)).every((v) => v === 255), 'a 2% tint leaves no flecks on the master');
  assert.ok(plate(colourWith(0.972, 0.99)).every((v) => v === 0), 'a 98% area is solid on the master');
});

test('a starved drum prints the edges of a solid weaker than its middle', () => {
  const image = square(64, 32, [255, 0x48, 0xb0]);
  const even = printPixels(image, PAIR), starved = printPixels(image, { ...PAIR, starve: 1 });
  const edge = (p) => region(p, 1, 16, 20, 19, 44), middle = (p) => region(p, 1, 28, 28, 36, 36);
  assert.ok(edge(starved) > edge(even) + 8, `edge ${edge(even)} -> ${edge(starved)}`);
  assert.ok(Math.abs(middle(starved) - middle(even)) < 1, 'the middle is fed');
});

test('misregistration moves each drum by its own offset, within the limit', () => {
  const image = square(96, 40, [10, 0, 60]);
  const centroid = (p, c) => {
    const paper = p.data[c];
    let sx = 0, sy = 0, total = 0;
    for (let y = 0; y < p.height; y++) for (let x = 0; x < p.width; x++) {
      const w = Math.max(0, paper - p.data[(y * p.width + x) * 4 + c]);
      sx += w * x; sy += w * y; total += w;
    }
    return [sx / total, sy / total];
  };
  const shift = (extra, c) => {
    const still = centroid(printPixels(image, { ...PAIR, ...extra }), c);
    const moved = centroid(printPixels(image, { ...PAIR, ...extra, misregistration_px: 6 }), c);
    return [moved[0] - still[0], moved[1] - still[1]];
  };
  const pink = shift({ pulls: 1 }, 1), blue = shift({}, 0); // only blue absorbs red
  for (const [name, d] of [['pink', pink], ['blue', blue]]) {
    const size = Math.hypot(...d);
    assert.ok(size > 0.5 && size < 9, `${name} moved ${size} px`);
  }
  assert.ok(Math.hypot(pink[0] - blue[0], pink[1] - blue[1]) > 0.5, `both drums moved together: ${pink} ${blue}`);
});

test('dot gain darkens midtones', () => {
  const image = solid(64, 64, [180, 130, 200]);
  const tone = (dotGain) => meanOf(channel(printPixels(image, { ...PAIR, dotGain }), 1));
  assert.ok(tone(0.2) < tone(0) - 4, `${tone(0)} -> ${tone(0.2)}`);
});

test('pinholes leave light specks in a solid', () => {
  const image = solid(128, 128, [255, 0x48, 0xb0]); // exactly the pink ink: a true solid
  const whole = channel(printPixels(image, PAIR), 1), holed = channel(printPixels(image, { ...PAIR, speckle: 1.5 }), 1);
  const lightest = Math.max(...whole);
  const specks = holed.filter((v) => v > lightest + 30).length / holed.length;
  assert.ok(specks > 0.02, `${specks}`);
});

test('paper tooth varies the bare sheet', () => {
  const spread = (texture) => new Set(channel(printPixels(solid(64, 64, [255, 255, 255]), { ...PAIR, texture }), 0)).size;
  assert.equal(spread(0), 1);
  assert.ok(spread(0.1) > 8, `${spread(0.1)} paper levels`);
});

test('suggested inks come lightest first, which is the print order', () => {
  const light = (id) => {
    const hex = INKS.find((i) => i.id === id).hex;
    const [r, g, b] = [1, 3, 5].map((i) => linear(parseInt(hex.slice(i, i + 2), 16)));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  for (const { inks } of [...suggestInks(GARDEN, 3), ...suggestInks(ORANGE_SUIT, 4)]) {
    assert.deepEqual(inks, [...inks].sort((a, b) => light(b) - light(a)));
  }
});

test('reconstructionError samples the whole sheet, whatever its width', () => {
  // every 97th column differs: a fixed stride of 97 across a 970px sheet lands on those alone
  const image = solid(970, 60, [0, 255, 0]);
  for (let y = 0; y < 60; y++) for (let x = 0; x < 970; x += 97) image.data.set([250, 250, 250, 255], (y * 970 + x) * 4);
  const o = { inks: ['fluorescent-pink', 'blue'] };
  const all = reconstructionError(image, o, 1).toSource.lab, sampled = reconstructionError(image, o, 97).toSource.lab;
  assert.ok(Math.abs(all - sampled) < 3, `${sampled} vs ${all}`);
});

test('reconstructionError reads a transparent image as white', () => {
  const clear = { data: new Uint8ClampedArray(40 * 40 * 4), width: 40, height: 40 };
  const o = { inks: ['fluorescent-pink', 'blue'] };
  assert.deepEqual(reconstructionError(clear, o), reconstructionError(solid(40, 40, [255, 255, 255]), o));
});

test('suggestInks samples a sheet one pixel wide', () => {
  const candidates = ['orange', 'black', 'blue'];
  const [thin] = suggestInks(solid(1, 200000, [220, 80, 40]), 2, { candidates });
  const [plain] = suggestInks(solid(100, 100, [220, 80, 40]), 2, { candidates });
  assert.ok(thin.deltaE > 0);
  assert.deepEqual(thin, plain);
});

test('drum streaks are soft bands, not scratches', () => {
  const pink = predict([1, 0], { inks: ['fluorescent-pink', 'blue'], paper: PAPER });
  const out = printPixels(solid(600, 600, pink), { ...QUIET, paper: PAPER, inks: ['fluorescent-pink', 'blue'], streaks: 0.4, toneMap: 0, dotJitter: 0 });
  let step = 0, lo = 1, hi = 0;
  for (let top = 0; top < 600; top += 40) {
    const column = Array.from({ length: 600 }, (_, x) => meanOf(Array.from({ length: 40 }, (_, y) => linear(out.data[((top + y) * 600 + x) * 4 + 1]))));
    for (let x = 3; x < 600; x++) step = Math.max(step, Math.abs(column[x] - column[x - 3]));
    lo = Math.min(lo, ...column); hi = Math.max(hi, ...column);
  }
  assert.ok(hi - lo > 0.05, `no streaks left: ${hi - lo}`);
  assert.ok(step < 0.08, `edge of a streak steps ${step} in 3px`);
});

test('a sheet printed in bands matches the sheet printed whole, however far the drums wander', () => {
  const image = solid(96, 400, [255, 255, 255]);
  for (let y = 0; y < 400; y++) for (let x = 0; x < 96; x++) {
    if (((x >> 3) + (y >> 3)) % 2) image.data.set([(y * 7) % 256, 40, (x * 5) % 256, 255], (y * 96 + x) * 4);
  }
  const o = { ...PAIR, margin_px: 5, starve: 1, misregistration_px: 30, misregistration_deg: 2 };
  for (const drums of [{}, { misregistration_px: 0, misregistration_deg: 0 }]) {
    const whole = printPixels(image, { ...o, ...drums }).data;
    const bands = [0, 1, 2, 3, 4].flatMap((part) => [...printPixels(image, { ...o, ...drums }, [part, 5]).data]);
    assert.deepEqual(Buffer.from(bands), Buffer.from(whole));
  }
});
