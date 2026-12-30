/* atelier creatures: the element every creature extends, and its engraving renderer (WebGL2).
   Load after atelier.js and creature-geom.js (machine-geom.js, for hard subjects, after those). Classic script; adds AtelierCreature to window.atelierCreature.

   Three passes: the animal seen from the light (shadows), the animal shaded as hatch lines into a buffer,
   then outlines and the three token colours. Colours are read from the element, so themes can nest.

   The `helmet` attribute puts a glass dome round the head (creature-geom helmet, fitted by the subclass's
   helmetFit). It is stroked on a second 2D canvas over the plate, so it takes no material and costs no geometry.

   A subclass gives: view = {yaw, pitch (degrees), at: [x,y,z], span: [w,h] world units, radius,
   ground: false to leave out the floor (swimmers, fliers)},
   action (button label), and the hooks reset(), step(dt_s, held), pose() (the still one),
   build(mesh) -> {ghosts: [mesh] (drawn half-tone, no outline), scroll, light (degrees added to --creature-light)},
   describe() -> one line.

   Materials (vertex slot 9): 0 body diamonds, 1 banded tail, 2 keratin, 3 snake head, 4 eye, 5 tongue,
   6 pebbled hide, 7 teeth, 8 dark in every theme, 9 light in every theme, 10 ground, 11 ink line,
   12 engraved plate (accent tint), 13 shark skin, 14 shark fin,
   15 fur: uv holds stroke coordinates in the drawing's plane and the hair's angle (creature-geom comb),
   below 15 is the same fur with its edge treated (comb's edge): 14.99 down to 14.78 an ink line ruled where it
   meets another surface, 14.74 down to 14.53 no line where it passes in front of other fur;
   11 doubles as one guard hair, 16 a stretched wing sheet (uv: metres along, fraction out, nearness to the body),
   17 a raised bone. 11, 15 and 16 are soft: no outline is ruled round them.
   For 18 to 21 the three surface coordinates are written by creature-geom paint() or vane():
   18 two-tone skin: metres along, metres across, paint (+1 white, -1 grey, 0 black; the edge is drawn at 0.5);
      strokes run along the body, and black stays black and white stays white in every theme
   19 scutes and large scales: metres from the plate's centre (a scale instead: -(10 + metres across it)),
      metres from its seam, how pale the plate is 0..1; strokes ring a scute and cross a scale, and the seam is clear
   20 contour feathers: rows along (1 = one feather, rising tailward), feathers across, paint (1 white,
      0 dark, below 0 the accent)
   21 a flight feather (vane()): metres along, metres across, side of the shaft; paleness in the fraction
   22 a rayed shield: metres x and z from the plate's centre, metres from its seam; paleness in the fraction
   23 polygonal skin plates: two surface coordinates in plate widths, how pale 0..1; the seams are pale
   24 a laid-out shield: metres across its own hatching, metres from its seam, how pale 0..1; the seam is pale
   25 to 29 are hard surfaces (machine-geom): uvw is metres along the strokes, metres across them, half width of
   the face. 25 metal: strokes along u, denser at a cylinder's edges, a bare band where the light falls;
   26 glass: paper with three slanting strokes, framed by whatever it sits in; 27 rubber: black in every theme,
   one highlight on the crown; 28 vapour, for ghosts: broken strokes along u, thinning as w runs from 0 at the
   source to 1; 29 foil: straight strokes in irregular facets, one tone to a facet.
   40 (creature-geom PLAIN) and above is plain countershaded skin with rings, strokes across u. That range is
   reserved: a new material takes a free number from 30 to 39 (30 to 35 are proposed for water, masonry,
   timber, cells, tile and chrome), and a number in use never changes its meaning. */
(function () {
  const C = (globalThis.atelierCreature ??= {});
  if (C.AtelierCreature || typeof HTMLElement === 'undefined') return;
  const { sub, dot, cross, norm, add, scale } = C.v;

  const PIXELS_MAX = 3e6, SHADOW_PX = 1024, DT_MAX_s = 0.1, BURST_s = 3;

  const style = document.createElement('style');
  style.textContent = `
    :where(.creature) { display: block; position: relative; min-width: 0;
      --_creature-ink: var(--creature-ink, var(--ink)); --_creature-paper: var(--creature-paper, var(--surface)); --_creature-accent: var(--creature-accent, var(--accent)); }
    :where(.creature__stage) { position: relative; width: 100%; aspect-ratio: var(--creature-aspect, var(--_creature-aspect)); }
    :where(.creature__stage) > canvas { position: absolute; inset: 0; width: 100%; height: 100%; }
    .creature__probe { position: absolute; width: 0; height: 0; overflow: hidden; }
    .creature__probe > i:nth-child(1) { color: var(--_creature-ink); }
    .creature__probe > i:nth-child(2) { color: var(--_creature-paper); }
    .creature__probe > i:nth-child(3) { color: var(--_creature-accent); }
    @media (forced-colors: active) {
      .creature__probe > i { forced-color-adjust: none; }
      .creature__probe > i:nth-child(1), .creature__probe > i:nth-child(3) { color: CanvasText; }
      .creature__probe > i:nth-child(2) { color: Canvas; }
    }
    .creature__bar { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-2) var(--space-3); }
    .creature__caption { flex: 1 1 14rem; margin: 0; font-size: var(--text-s); color: var(--ink-2); }
    .creature__bar button {
      min-height: 28px; cursor: pointer; font: var(--text-xs) var(--font-body); color: var(--ink); background: var(--surface);
      border: var(--border-w) solid var(--line-strong); padding: var(--space-1) var(--space-3);
      border-radius: var(--radius-control); corner-shape: var(--corner-shape-control);
    }
    .creature__bar button:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }`;
  document.head.append(style);

  const VS = `#version 300 es
    in vec3 pos; in vec3 nrm; in vec4 uv;
    uniform mat4 vp, lightVP;
    out vec3 vN, vP; out vec4 vL; out vec3 vUv; flat out float vMat;
    void main() { vN = nrm; vP = pos; vUv = uv.xyz; vMat = uv.w; vL = lightVP * vec4(pos, 1.0); gl_Position = vp * vec4(pos, 1.0); }`;

  const SHADE = `#version 300 es
    precision highp float; precision highp sampler2DShadow;
    in vec3 vN, vP; in vec4 vL; in vec3 vUv; flat in float vMat;
    uniform vec3 light, toCam, back;
    uniform float flip, lines, ghost, scroll, pool;
    uniform sampler2DShadow shadows;
    out vec4 o;
    float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
    float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
      return mix(mix(hash(i), hash(i+vec2(1,0)), f.x), mix(hash(i+vec2(0,1)), hash(i+vec2(1,1)), f.x), f.y); }
    /* distance to the nearest and second nearest scale centre: their difference is 0 on a scale's edge */
    vec2 cells(vec2 p) { vec2 i = floor(p), f = fract(p); float a = 8.0, b = 8.0;
      for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        vec2 g = vec2(float(x), float(y)); float d = length(g + 0.15 + 0.7*vec2(hash(i+g), hash(i+g+17.3)) - f);
        if (d < a) { b = a; a = d; } else if (d < b) b = d; }
      return vec2(a, b); }
    /* cells() with a number for the nearer cell, so each polygon can take its own shade */
    vec3 polygons(vec2 p) { vec2 i = floor(p), f = fract(p); float a = 8.0, b = 8.0, id = 0.0;
      for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        vec2 g = vec2(float(x), float(y)); float d = length(g + 0.15 + 0.7*vec2(hash(i+g), hash(i+g+17.3)) - f);
        if (d < a) { b = a; a = d; id = hash(i+g+5.1); } else if (d < b) b = d; }
      return vec3(a, b, id); }
    /* one family of engraved strokes at coordinate q, covering tone of the space between them */
    float stroke(float q, float tone) {
      float w = fwidth(q) * 1.4, d = abs(fract(q) - 0.5) * 2.0;
      float line = smoothstep(tone + w, tone - w, d) * step(0.02, tone);
      return mix(line, tone, smoothstep(0.28, 0.5, fwidth(q)));
    }
    /* short tapered hairs, two scattered in every cell of p, lying at th from straight back; wider where tone is deeper */
    float flicks(vec2 p, float th, float tone) {
      vec2 d = -vec2(cos(th), sin(th)), s = vec2(-d.y, d.x), i = floor(p);
      float aa = length(fwidth(p)) * 0.6, c = 0.0;
      for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) for (int k = 0; k < 2; k++) {
        vec2 g = i + vec2(float(x), float(y)), seed = g + float(k) * 41.7;
        vec2 o = p - g - vec2(hash(seed), hash(seed + 7.3));
        float t = dot(o, d) / (0.75 + 0.45 * hash(seed + 3.1));
        if (abs(t) >= 1.0) continue;
        float w = 0.25 * tone * (1.0 - t * t) * (1.0 - 0.5 * t); /* a thick root and a fine tip */
        c = max(c, smoothstep(w + aa, w - aa, abs(dot(o, s) + (hash(seed + 9.0) - 0.5) * 0.12 * t * t)) * step(0.02, w));
      }
      return mix(c, tone, smoothstep(0.6, 1.2, aa * 2.0));
    }
    /* how much ink a surface takes that is painted pale (0 black, 1 white) and turned \`lit\` to the light (0..1).
       In white line (dark themes) the ink is the light, so black stays black and white white in every theme */
    float painted(float pale, float lit) {
      return flip > 0.5 ? mix(0.04 + 0.34 * lit * lit, 0.42 + 0.5 * lit, pale)
                        : mix(0.95 - 0.3 * lit, 0.02 + 0.6 * (1.0 - lit) * (1.0 - lit), pale);
    }
    float lit_by_shadow_map() {
      vec3 p = vL.xyz / vL.w * 0.5 + 0.5;
      if (p.x < 0.0 || p.x > 1.0 || p.y < 0.0 || p.y > 1.0) return 1.0;
      float s = 0.0, t = 1.5 / ${SHADOW_PX}.0;
      for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) s += texture(shadows, vec3(p.xy + vec2(x, y) * t, p.z - 0.004));
      return s / 9.0;
    }
    void main() {
      int mat = int(vMat + 0.5);
      if (ghost >= 0.0 && mod(floor(gl_FragCoord.x) + 2.0*floor(gl_FragCoord.y) + ghost, 4.0) > 1.5) discard;
      float sh = lit_by_shadow_map();
      if (mat == 10) { /* ground: only its cast shadow (or, in white line, the lit pool around it) is drawn */
        float fade = 1.0 - smoothstep(0.35, 0.82, length(vUv.xy));
        float g = vP.z * lines * 0.8, dash = noise(vec2((vP.x + scroll) * lines * 0.13, floor(g) * 7.1));
        float tone = flip > 0.5 ? sh * pool * 0.3 : (1.0 - sh) * 0.62;
        tone = tone * fade + smoothstep(0.7, 0.86, dash) * fade * 0.16;
        o = vec4(stroke(g, clamp(tone, 0.0, 0.8)), 0.0, 0.0, 1.0);
        return;
      }
      vec3 n = normalize(vN);
      float u = vUv.x, v = vUv.y, circ = vUv.z;
      float side = min(v, 1.0 - v);              /* 0 on the back, 0.5 on the belly */
      float dorsal = cos(v * 6.28319);
      vec2 skin = vec2(u, side * circ);
      float albedo = mix(1.02, 0.6, smoothstep(-0.55, 0.65, dorsal)); /* countershading */
      float mark = 0.0, accent = 0.0, tone_cut = 1.0, hide = 0.0; /* mark: ink drawn on the skin whatever the light */

      if (mat == 0 || mat == 1 || mat == 3) {    /* rattlesnake: keeled scales, diamonds, banded tail, striped face */
        float size = mat == 3 ? 0.017 : 0.023;
        vec2 cell = skin / size;
        vec2 d = vec2(cell.x + cell.y * 1.25, cell.x - cell.y * 1.25) * 0.72;
        vec2 e = abs(fract(d) - 0.5);
        float edge = smoothstep(0.5 - fwidth(d.x) * 1.6 - 0.04, 0.5, max(e.x, e.y));
        float fade = 1.0 - smoothstep(0.25, 0.55, fwidth(d.x));
        if (dorsal > -0.6) mark = max(mark, edge * fade * 0.6);
        else mark = max(mark, smoothstep(0.82, 0.97, abs(fract(u / 0.034) - 0.5) * 2.0) * 0.5); /* belly plates */
        if (mat == 0) {
          float dia = abs(fract(u / 0.27 + 0.07 * noise(skin * 30.0)) - 0.5) * 0.36 + side;
          albedo *= mix(1.0, 0.34, smoothstep(0.172, 0.158, dia));
          if (dia > 0.172 && dia < 0.2) { albedo = 1.15; mark *= 0.35; }
          albedo *= 0.82 + 0.36 * noise(skin / size * 0.9);
        } else if (mat == 1) {
          albedo = fract(u / 0.085) < 0.5 ? 0.18 : 1.05;
        } else {
          float along = u / 0.265;               /* head: a dark mask from the eye to the jaw corner, pale either side */
          float stripe = side - (0.19 + (0.72 - along) * 0.3);
          if (along > 0.22 && along < 0.76) {
            if (abs(stripe) < 0.045) albedo = 0.1;
            else if (abs(stripe) < 0.078) albedo = 1.35;
          }
          float mouth = smoothstep(0.012, 0.004, abs(side - 0.315 - 0.03 * sin(along * 5.0)));
          if (along > 0.3) mark = max(mark, mouth);
          albedo *= 1.0 - 0.35 * smoothstep(0.55, 0.68, noise(skin * 55.0)) * step(side, 0.13);
          albedo *= 0.85 + 0.3 * noise(skin * 90.0);
          tone_cut = 0.72;
        }
      } else if (mat == 2) {                     /* rattle keratin and horn: a groove where each piece starts */
        albedo = 0.92;
        mark = smoothstep(0.0055, 0.003, u);
      } else if (mat == 4) { accent = 0.95; albedo = 1.0; }
      else if (mat == 5) { accent = 0.8; albedo = 0.7; }
      else if (mat == 6) {                       /* theropod hide: pebbled scales, broken dorsal bars */
        float skull = step(10.0, u) - step(19.0, u), limb = step(19.0, u) - step(29.0, u), size = mix(0.085, 0.055, skull); /* the skull's strokes start at u = 10 */
        vec2 c = cells(skin / size + 0.5 * noise(skin * 11.0));
        float fade = 1.0 - smoothstep(0.3, 0.7, fwidth(skin.x / size));
        hide = smoothstep(0.16, 0.03, c.y - c.x) * fade;
        float bars = smoothstep(0.35, 0.75, sin(u * 7.0 + noise(skin * 3.0) * 4.0)) * smoothstep(0.15, 0.8, dorsal);
        albedo = mix(1.16, 0.46, smoothstep(-0.6, 0.75, dorsal));
        albedo *= (1.0 - 0.2 * bars) * (0.78 + 0.34 * noise(skin * 7.0)) * (0.9 + 0.2 * noise(skin * 26.0));
        albedo = mix(albedo, 0.72 * (0.78 + 0.34 * noise(skin * 7.0)), limb); /* a limb has no back or belly */
        /* the hollow in front of the eye, and the creased lip */
        albedo *= 1.0 - skull * 0.5 * (1.0 - smoothstep(0.55, 1.0, length(vec2((u - 10.78) / 0.22, (side * circ - 0.3) / 0.11))));
        mark = max(mark, skull * 0.55 * smoothstep(0.014, 0.004, abs(side - 0.36 - 0.012 * sin(u * 40.0))));
      } else if (mat == 7) albedo = 1.2;         /* teeth */
      else if (mat == 12) {                      /* bony plate: a darker rim, mottled, faintly tinted */
        float rimward = smoothstep(0.34, 0.06, abs(dot(n, toCam)));
        albedo = 1.05 - 0.4 * rimward - 0.3 * smoothstep(0.45, 0.8, noise(vec2(u * 7.0, side * circ * 7.0)));
        accent = 0.2;
      } else if (mat == 13) {                    /* shark: dark back, white belly, a ragged line between */
        float line = dorsal + 0.3 * (noise(vec2(u * 6.0, 1.7)) - 0.5) + 0.12 * (noise(skin * 22.0) - 0.5);
        albedo = mix(1.3, 0.46 + 0.14 * noise(skin * 9.0), smoothstep(-0.3, -0.18, line));
      } else if (mat == 14) albedo = vN.y < -0.35 ? 1.15 : 0.7 + 0.12 * noise(vec2(u, v) * 9.0); /* fin: pale underneath */
      else if (mat == 15) albedo = mix(0.4, 1.18, clamp(vMat >= 15.0 ? (vMat - 15.0) / 0.45 : ((vMat > 14.76 ? 14.99 : 14.74) - vMat) / 0.21, 0.0, 1.0));
      else if (mat == 16) albedo = 1.0;
      else if (mat == 17) albedo = 1.3;

      float ndl = dot(n, light);
      float wrap = clamp(ndl * 0.6 + 0.42, 0.0, 1.0);
      float lum = albedo * (0.14 + 0.98 * pow(wrap, 1.35) * mix(0.42, 1.0, sh));
      float rim = smoothstep(0.55, 0.12, dot(n, toCam)) * smoothstep(-0.1, 0.5, dot(n, back));
      lum = clamp(lum + rim * 0.55, 0.0, 1.0);
      float tone = (flip > 0.5 ? pow(lum, 1.25) * 0.96 : clamp(1.04 - lum, 0.0, 1.0)) * tone_cut;

      if (mat == 15) {
        /* the coat: hairs that thicken and close up in shadow; the edge of the form is shaded so it holds without a line */
        float edge = smoothstep(0.45, 0.05, abs(dot(n, toCam)));
        float deep = clamp(tone + 0.22 * edge, 0.0, 1.0);
        if (flip > 0.5) deep = tone * 0.66 + 0.22 * edge; /* in white line the coat stays dark: a brown animal, not a pale one */
        float cover = flicks(vUv.xy * lines / 1.9, vUv.z, clamp(0.08 + deep * 0.92, 0.0, 1.0));
        cover = max(cover, smoothstep(0.8, 1.0, deep));
        /* alpha tells the compose pass to rule an edge round it (0.25) or to draw none where it is in front (0.6) */
        o = vec4(cover, 0.0, ghost >= 0.0 ? 0.6 : 0.9, vMat >= 15.0 ? 1.0 : vMat > 14.76 ? 0.25 : 0.6);
        return;
      }
      if (mat == 16) {
        /* the wing: strokes hang between the finger bones, broken and uneven; dark by the body and in the
           gutter along each bone, thinning to clear skin toward the trailing edge */
        float out_ = vUv.y, dim = vUv.z;
        float q2 = u * lines * 0.85 + noise(vec2(u * 2.3, out_ * 7.0)) * 0.9 + noise(vec2(u * 9.0, out_ * 23.0)) * 0.35;
        float thin = smoothstep(0.3, 1.0, out_);
        float t2 = flip > 0.5 ? tone * mix(0.55, 0.3, thin) * (1.0 - 0.6 * dim) : mix(0.24, 0.06, thin) + tone * 0.32 + 0.36 * dim * dim;
        t2 *= 0.65 + 0.7 * noise(vec2(floor(q2) * 3.7, out_ * 5.0 + u));
        float cover = stroke(q2, clamp(t2, 0.0, 0.9)) * (1.0 - 0.7 * step(0.68, noise(vec2(floor(q2) * 5.3, u * 4.0 + out_ * 9.0))) * (1.0 - dim));
        cover = max(cover, stroke(out_ * lines * 1.4 + noise(vec2(u * 3.0, out_ * 4.0)), clamp((t2 - 0.5) * 1.3, 0.0, 0.55)));
        o = vec4(cover, 0.0, ghost >= 0.0 ? 0.6 : 0.9, 1.0);
        return;
      }
      if (mat == 17) {
        /* a bone under the skin stands proud: clean along its lit side, solid along the other */
        float turn = clamp(dot(n, light) * 0.5 + 0.5, 0.0, 1.0) * mix(0.55, 1.0, sh);
        float t2 = flip > 0.5 ? smoothstep(0.3, 1.0, turn) * 0.7 : smoothstep(0.95, 0.4, turn);
        o = vec4(max(stroke(u * lines, clamp(t2 * 0.9, 0.14, 0.9)), smoothstep(0.75, 1.0, t2)), 0.0, ghost >= 0.0 ? 0.6 : 1.0, 1.0);
        return;
      }
      if (mat >= 25 && mat <= 29) {
        /* hard surfaces: tone from the normal and the shadow only, with no countershading */
        float lit = clamp(pow(wrap, 1.2) * mix(0.42, 1.0, sh) + rim * 0.5, 0.0, 1.0);
        float glint = dot(n, normalize(light + toCam)), ink, alpha = 1.0;
        if (mat == 25) {
          /* only a curved surface darkens toward its edge: a flat sheet seen aslant keeps one even tint */
          float edge = smoothstep(0.65, 0.12, abs(dot(n, toCam))) * step(1e-4, length(fwidth(vN)));
          float bright = clamp((0.18 + 0.8 * lit) * (1.0 - 0.6 * edge) + 0.8 * smoothstep(0.93, 0.99, glint) * sh, 0.0, 1.0);
          ink = stroke(v * lines, clamp(flip > 0.5 ? bright * bright * 0.75 : (1.0 - bright) * 0.95, 0.0, 0.93));
        } else if (mat == 26) {
          /* the slant across the pane, -1 to 1 near its middle whatever its size */
          float size = max(vUv.z, 1e-3), d = (u - v * 0.7) / size;
          float w = fwidth(d), in_ = 1.0 - smoothstep(0.7, 0.8, abs(v) / size);
          float a = 1.0 - smoothstep(0.055, 0.055 + w, abs(d + 0.45)), b = 1.0 - smoothstep(0.025, 0.025 + w, abs(d + 0.17));
          float c = 1.0 - smoothstep(0.025, 0.025 + w, abs(d - 0.75));
          ink = max(a, max(b, c)) * in_ * 0.9;
          alpha = 0.25; /* asks the compose pass to rule a frame where the pane meets its surround */
        } else if (mat == 27) {
          float crown = smoothstep(0.94, 0.99, glint) * sh;
          ink = stroke(v * lines * 1.3, clamp(mix(painted(0.0, lit * 0.55), flip > 0.5 ? 0.6 : 0.35, crown), 0.0, 0.96));
        } else if (mat == 28) {
          float far_ = clamp(vUv.z, 0.0, 1.0), q2 = v * lines * 0.7 + noise(vec2(u * 2.0, v * 5.0)) * 1.4;
          float on = smoothstep(0.34, 0.5, noise(vec2(u * 3.5 + hash(vec2(floor(q2), 1.0)) * 9.0, floor(q2) * 3.1)) - 0.25 * far_);
          float soft = smoothstep(0.0, 0.45, abs(dot(n, toCam)));
          ink = stroke(q2, 0.75 * (1.0 - 0.8 * far_) * soft) * on;
          if (ink < 0.05) discard; /* vapour adds strokes and hides nothing behind it */
        } else {
          /* polygonal facets a few strokes wide, each with its own slant and its own jump in tone */
          vec3 cell = polygons(vec2(u, v) * lines / 6.0);
          float turn = cell.z * 3.14159, q2 = dot(vec2(u, v), vec2(cos(turn), sin(turn))) * lines * 0.9;
          float bright = clamp(lit + (fract(cell.z * 7.31) - 0.5) * 0.9, 0.0, 1.0);
          ink = stroke(q2, clamp(flip > 0.5 ? bright * bright * 0.85 : (1.0 - bright) * 0.95, 0.0, 0.93));
        }
        o = vec4(ink, 0.0, ghost >= 0.0 ? 0.6 : 1.0, alpha);
        return;
      }
      if (mat >= 18 && mat <= 24) {
        /* painted surfaces: the light on the form apart from the paint, so the two never trade places */
        float lit = clamp(pow(wrap, 1.2) * mix(0.45, 1.0, sh) + rim * 0.5, 0.0, 1.0);
        float ink, tinted = 0.0;
        if (mat == 18) {
          float aa = max(fwidth(vUv.z) * 0.7, 0.01);
          float white = smoothstep(0.5 - aa, 0.5 + aa, vUv.z), grey = smoothstep(0.5 - aa, 0.5 + aa, -vUv.z);
          float q2 = vUv.y * lines + noise(vec2(u * 3.0, vUv.y * 9.0)) * 0.5;
          ink = stroke(q2, clamp(painted(max(white, grey * 0.55), lit), 0.0, 0.92));
          ink = max(ink, stroke((u * 0.6 + vUv.y) * lines + 0.3, clamp((0.45 - lit) * 1.2, 0.0, 0.4) * (1.0 - white) * (1.0 - flip)));
        } else if (mat == 19) {
          /* rings about the plate's centre; the seam is left as bare paper with a hairline in it */
          /* u below zero marks a scale, not a shield: filled straight across instead of ringed */
          bool scale_ = u < -0.5;
          float q2 = scale_ ? (-u - 10.0) * lines * 1.2 : u * lines * 0.85 + noise(vec2(u * 16.0, vUv.z * 40.0)) * 0.9 + noise(vec2(u * 60.0, vUv.z * 7.0)) * 0.35;
          float t2 = painted(vUv.z, lit) * (scale_ ? 1.0 : 0.92);
          float w = fwidth(v) * 0.8, gap = scale_ ? 0.008 : 0.012;
          float seam = smoothstep(gap - w, gap + w, v);
          ink = stroke(q2, clamp(t2, 0.0, 0.9)) * seam;
          /* shield rings are broken into arcs, so they never read as targets */
          if (!scale_) ink *= 1.0 - 0.55 * smoothstep(0.66, 0.76, noise(vP.xz * 23.0 + vUv.z * 30.0));
          /* a darker margin just inside each seam, so every plate has its own edge */
          ink = max(ink, flip > 0.5 ? 0.0 : (1.0 - smoothstep(gap + 0.006, gap + 0.006 + 2.0 * w, v)) * seam * 0.65);
        } else if (mat == 20) {
          float white = clamp(vUv.z, 0.0, 1.0), accent_ = clamp(-vUv.z, 0.0, 1.0);
          float column = floor(v), f = fract(v) - 0.5;
          float x = u + 0.5 * mod(column, 2.0) + 1.1 * f * f + 0.25 * hash(vec2(column, 3.0)) + 0.22 * noise(vec2(u * 0.9, v * 0.8));
          float fade = 1.0 - smoothstep(0.25, 0.6, fwidth(x));
          float tip = smoothstep(0.78, 0.9, fract(x)) * fade;
          float t2 = painted(white, lit) * (0.85 + 0.3 * hash(vec2(floor(x), column)));
          /* three barbs to a feather, running with it */
          ink = stroke(v * 3.0 + 0.2 * f, clamp(t2, 0.0, 0.92));
          if (flip > 0.5) ink = mix(ink, white > 0.5 ? ink * 0.25 : 0.5, tip * 0.85);
          else ink = mix(ink, white > 0.5 ? 0.5 + 0.3 * (1.0 - lit) : 0.06, tip * 0.85);
          tinted = accent_ * (0.55 + 0.45 * lit) * (1.0 - 0.6 * tip);
          ink = mix(ink, flip > 0.5 ? 0.0 : tip * 0.7, accent_);
        } else if (mat == 22) {
          /* a smooth even tone, and over it streaks of uneven length running out from the growth centre */
          float t2 = painted(clamp((vMat - 22.0) / 0.45, 0.0, 1.0), lit);
          /* a growth centre sits toward the back of its shield */
          vec2 g = vUv.xy + vec2(0.055, 0.0);
          float r = max(length(g), 1e-4), n = 56.0;
          float q2 = (atan(g.y, g.x) / 6.28319 + 0.5) * n, id = mod(floor(q2), n);
          q2 += 0.35 * noise(g * 40.0);
          float aa = length(fwidth(vUv.xy)) / r / 6.28319 * n;
          float from = 0.02 + 0.08 * hash(vec2(id, 2.0));
          float wide = clamp(t2 * 0.8, 0.0, 0.6) * smoothstep(from, from + 0.09, r) * (0.35 + 0.85 * smoothstep(0.25, 0.75, noise(vec2(id * 3.7, r * 9.0))));
          float ray = smoothstep(wide + aa, wide - aa, abs(fract(q2) - 0.5) * 2.0) * step(0.02, wide);
          ray = mix(ray, wide, smoothstep(0.5, 1.0, aa));
          ink = max(ray, stroke((vP.x + vP.z * 0.45) * lines, clamp(t2 * 0.62, 0.0, 0.6)));
          float w = fwidth(vUv.z) * 0.8, seam = smoothstep(0.008 - w, 0.008 + w, vUv.z);
          ink = max(ink, flip > 0.5 ? 0.0 : (1.0 - smoothstep(0.013, 0.013 + 2.0 * w, vUv.z)) * 0.55);
          ink = mix(flip > 0.5 ? 0.6 : 0.03, ink, seam);
        } else if (mat == 23) {
          vec3 cell = polygons(vUv.xy);
          float aa = length(fwidth(vUv.xy)), seam = smoothstep(0.13 - aa * 0.7, 0.13 + aa * 0.7, cell.y - cell.x);
          float t2 = painted(clamp(vUv.z * (0.75 + 0.5 * cell.z), 0.0, 1.0), lit);
          /* strokes cross the limb or the head in its own coordinates, so they wrap the form and never curl into rings */
          /* as many strokes to a plate as keep them the drawing's own spacing, whatever its size */
          float fit = max(3.0, floor(lines * 0.085 * 1.3 + 0.5));
          ink = stroke(vUv.x * fit + cell.z * 7.0, clamp(t2, 0.0, 0.85));
          ink = mix(flip > 0.5 ? 0.5 : 0.06, ink, seam);
          ink = mix(ink, t2, smoothstep(0.45, 0.9, aa));
        } else if (mat == 24) {
          float w = fwidth(v) * 0.7 + 1e-5, seam = smoothstep(0.0042 - w, 0.0042 + w, v);
          float t2 = painted(clamp(vUv.z, 0.0, 1.0), lit);
          ink = stroke(u * lines * 1.25, clamp(t2, 0.0, 0.9));
          /* the plate darkens into its seam, and the seam is pale in either kind of line */
          if (flip < 0.5) ink = max(ink, (1.0 - smoothstep(0.008, 0.008 + 2.0 * w, v)) * (1.0 - vUv.z) * 0.8);
          ink = mix(flip > 0.5 ? 0.55 : 0.04, ink, seam);
        } else {
          float pale = clamp((vMat - 21.0) / 0.45, 0.0, 1.0), t = vUv.z, w = fwidth(t);
          float t2 = painted(pale, lit);
          ink = stroke(abs(v) * lines * 1.2 - u * lines * 0.25, clamp(t2, 0.0, 0.92));
          /* the rim and the shaft contrast with the vane, so lapped feathers stay apart */
          float rim_ = smoothstep(0.72 - w, 0.72 + w, abs(t)), shaft = (1.0 - smoothstep(0.06, 0.06 + 2.0 * w, abs(t))) * (1.0 - smoothstep(0.5, 0.9, w * 6.0));
          float opposite = flip > 0.5 ? (pale > 0.5 ? 0.0 : 0.6) : (pale > 0.5 ? 0.7 : 0.0);
          ink = mix(ink, opposite, max(rim_ * 0.8, shaft * 0.7));
        }
        o = vec4(ink * (1.0 - tinted), tinted, ghost >= 0.0 ? 0.6 : 1.0, 1.0);
        return;
      }
      /* strokes wrap the form; a second family crosses them in the darkest (or brightest) parts */
      float wobble = noise(skin * lines * 0.35) * 0.45;
      /* hide takes short slanting strokes; a smooth body takes rings */
      float q = u * lines + wobble;
      if (mat == 3) q = side * circ * lines * 1.6 + wobble;
      if (mat == 2 || mat == 12 || mat == 14) q = side * circ * lines * 1.3 + wobble; /* along a blade, root to tip */
      if (mat == 13) q = side * circ * lines * 1.15 + noise(skin * 5.0) * 0.5; /* along the body */
      /* hide: cross-contour strokes that bow with the body, broken into short flicks so they never band */
      if (mat == 6) { q = side * circ * lines * 1.05 + noise(skin * 7.0) * 0.8;
        tone = tone * (0.7 + 0.6 * noise(vec2(u * lines * 0.3, floor(q) * 7.31)));
        /* engravers push the far limbs back */
        tone = clamp(tone + 0.3 * smoothstep(-0.05, -0.3, vP.z) * step(vP.y, 2.0), 0.0, 1.0); }
      float cover = stroke(q, clamp(tone * 1.02, 0.0, 0.93));
      cover = max(cover, stroke((u * 0.55 + side * circ) * lines * 0.95 + wobble, clamp((tone - 0.55) * 1.6, 0.0, 0.7)));
      /* scale edges: paper cut through the strokes, and a fine line where the hide is lit */
      cover *= 1.0 - hide * 0.7 * (1.0 - smoothstep(0.62, 0.9, tone));
      mark = max(mark, hide * 0.5 * smoothstep(0.06, 0.4, tone));
      /* in white line a scale edge is a gap in the strokes, not more ink */
      cover = flip > 0.5 ? cover * (1.0 - mark) : max(cover, mark);

      if (mat == 8) { cover = flip > 0.5 ? 0.0 : 1.0; }
      if (mat == 9) { cover = flip > 0.5 ? 1.0 : 0.0; }
      if (mat == 11) cover = 1.0;
      if (mat == 7) cover = flip > 0.5 ? mix(cover, 1.0, 0.7) : cover * 0.55;
      /* a hair (alpha 0.75) takes no ruled edge, or every one lying on a ruled part would be inked round */
      o = vec4(cover, accent * (1.0 - cover * 0.7), ghost >= 0.0 ? 0.6 : mat == 11 ? 0.9 : 1.0, mat == 11 ? 0.75 : 1.0);
    }`;

  const DEPTH = `#version 300 es
    precision highp float; out vec4 o; void main() { o = vec4(0.0); }`;

  const QUAD = `#version 300 es
    void main() { vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0); }`;

  const COMPOSE = `#version 300 es
    precision highp float;
    uniform sampler2D picture, depth;
    uniform vec3 ink, paper, tint;
    uniform float edge, deep, step_at;
    out vec4 o;
    void main() {
      ivec2 at = ivec2(gl_FragCoord.xy), size = textureSize(picture, 0);
      vec4 c = texelFetch(picture, at, 0);
      float z = texelFetch(depth, at, 0).r, line = 0.0;
      bool body = c.b > 0.8, soft = body && c.b < 0.95; /* soft surfaces (fur, wing skin) are written as 0.9 */
      for (int i = 0; i < 8; i++) {
        float a = float(i) * 0.7854;
        ivec2 q = clamp(at + ivec2(round(vec2(cos(a), sin(a)) * edge)), ivec2(0), size - 1);
        vec4 t = texelFetch(picture, q, 0);
        float there = t.b;
        if (there <= 0.8) continue;
        float zq = texelFetch(depth, q, 0).r;
        /* a part asked to be ruled is inked round where it meets another, though their depths agree there */
        if (body && c.a > 0.9 && t.a < 0.5 && (z - zq) * deep > -step_at * 0.5) line = 1.0;
        /* the silhouette, and a near limb over a far one */
        bool melts = soft && t.a > 0.5 && t.a < 0.7; /* fur behind fur that asked for no line */
        if (body ? !melts && (z - zq) * deep > step_at * (soft && there < 0.95 ? 3.0 : 1.0) : there > 0.95) line = 1.0;
        /* a hard part standing out of a soft one (a bone in a wing, a claw in fur) is ruled round */
        if (soft && there > 0.95 && (zq - z) * deep < step_at * 0.1) line = 1.0;
      }
      if (line > 0.0) { o = vec4(ink, 1.0); return; }
      if (c.b < 0.3) { o = vec4(ink * c.r, c.r); return; }
      o = vec4(mix(mix(paper, ink, c.r), tint, c.g), 1.0);
    }`;

  function program(gl, vs, fs) {
    const p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type);
      gl.shaderSource(s, src);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(`creature shader: ${gl.getShaderInfoLog(s)}`);
      gl.attachShader(p, s);
    }
    ['pos', 'nrm', 'uv'].forEach((name, i) => gl.bindAttribLocation(p, i, name));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(`creature program: ${gl.getProgramInfoLog(p)}`);
    return p;
  }

  const fill = (kept, Type, from) => {
    const out = kept?.length >= from.length ? kept : new Type(Math.ceil(from.length * 1.2));
    out.set(from);
    return out;
  };

  /* world -> clip for an orthographic view along `toward` (a unit vector from the scene to the eye) */
  function ortho(at, right, up, toward, halfW, halfH, halfD) {
    const rows = [scale(right, 1 / halfW), scale(up, 1 / halfH), scale(toward, -1 / halfD)];
    return new Float32Array([
      rows[0][0], rows[1][0], rows[2][0], 0, rows[0][1], rows[1][1], rows[2][1], 0, rows[0][2], rows[1][2], rows[2][2], 0,
      -dot(rows[0], at), -dot(rows[1], at), -dot(rows[2], at), 1,
    ]);
  }
  const basis = (yaw, pitch) => {
    const y = yaw * Math.PI / 180, p = pitch * Math.PI / 180;
    const toward = [Math.sin(y) * Math.cos(p), Math.sin(p), Math.cos(y) * Math.cos(p)];
    const right = [Math.cos(y), 0, -Math.sin(y)];
    return { toward, right, up: cross(toward, right) };
  };

  /* The glass, over the finished plate: a rim left open where the neck leaves it, a few strokes inside its shaded
     side, a curved highlight toward the light and a ringed collar. `screen(p)` puts a world point on the canvas,
     `r` is the dome's radius there, `toward` points at the eye, `at_light` is the light's angle on the canvas. */
  function glass(g, dome, { screen, r, right, up, toward, at_light, ink, paper, flip, px }) {
    /* the neck is tipped a little toward the eye, so the collar shows as a ring and not as a second rim */
    const { centre, radius } = dome, neck = norm(add(dome.neck, scale(toward, 0.2))), open = dome.collar_deg * Math.PI / 180, TAU = Math.PI * 2, [cx, cy] = screen(centre);
    const around = (a) => add(scale(right, Math.cos(a)), scale(up, Math.sin(a)));
    const line = (points, width, fill) => {
      g.beginPath();
      let pen = false;
      for (const p of points) {
        if (!p) { pen = false; continue; }
        g[pen ? 'lineTo' : 'moveTo'](p[0], p[1]);
        pen = true;
      }
      if (fill) { g.closePath(); g.fillStyle = fill; g.fill(); }
      g.lineWidth = width * px; g.stroke();
    };
    const arc = (from, to, at, n = 40) => Array.from({ length: n + 1 }, (_, i) => {
      const t = i / n, a = from + (to - from) * t, k = at(t);
      return [cx + Math.cos(a) * r * k, cy - Math.sin(a) * r * k];
    });
    g.strokeStyle = ink; g.lineCap = g.lineJoin = 'round';
    /* the outline and, just inside it, the thickness of the glass */
    for (const [k, width] of [[1, 1.4], [0.965, 0.6]]) {
      line(Array.from({ length: 121 }, (_, i) => {
        const a = i / 120 * TAU;
        return dot(around(a), neck) > Math.cos(open) ? null : [cx + Math.cos(a) * r * k, cy - Math.sin(a) * r * k];
      }), width);
    }
    /* engraved shade: concentric hairlines on the side away from the light, each shorter than the last */
    for (let i = 0; i < 4; i++) {
      const span = 0.75 - i * 0.14, mid = at_light + Math.PI;
      line(arc(mid - span, mid + span, () => 0.93 - i * 0.033), 0.6);
    }
    /* the highlight, a crescent thickest at its middle, and a short second glint below it */
    const bright = flip ? ink : paper;
    line([...arc(at_light - 0.62, at_light + 0.62, () => 0.9), ...arc(at_light + 0.62, at_light - 0.62, (t) => 0.9 - 0.11 * Math.sin(Math.PI * t))], 0.8, bright);
    line(arc(at_light + 0.82, at_light + 1.02, () => 0.85, 8), 2.2);

    /* the collar: a metal band from the opening down the neck, only the half of it that faces the viewer */
    const u = norm(cross(neck, Math.abs(dot(neck, toward)) > 0.99 ? up : toward)), v = cross(neck, u);
    /* a point of the band: `down` the neck from the opening and `wide` of it, both in dome radii */
    const ring = (a, down, wide) => screen(add(centre, scale(add(scale(neck, Math.cos(open) + down), scale(add(scale(u, Math.cos(a)), scale(v, Math.sin(a))), Math.sin(open) * wide)), radius)));
    /* the near side of the ring ends exactly where it meets the outline, so the dome closes on its collar */
    const lean = dot(neck, toward), flat = Math.sqrt(Math.max(1e-6, 1 - lean * lean));
    const meet = Math.asin(Math.max(-1, Math.min(1, -lean / Math.tan(open) / flat)));
    const side = dot(v, toward) < 0 ? -1 : 1, STEPS = 40, DEEP = 0.2;
    const at = (t) => side * (meet + t * (Math.PI - 2 * meet)); /* 0..1 along the near side */
    const hoop = (down, wide) => Array.from({ length: STEPS + 1 }, (_, i) => ring(at(i / STEPS), down, wide));
    line([...hoop(0, 1.04), ...hoop(DEEP, 1.1).reverse()], 1.4, paper);
    /* turned metal: hairlines along the band, closing up toward its lower edge, and a few bolts */
    for (const [down, width] of [[0.04, 0.7], [0.12, 0.5], [0.15, 0.7], [0.172, 0.9]]) line(hoop(down, 1.04 + down * 0.3), width);
    g.fillStyle = ink;
    for (const t of [0.09, 0.26, 0.47, 0.7, 0.9]) {
      const [x, y] = ring(at(t), 0.08, 1.065);
      g.beginPath();
      g.arc(x, y, Math.max(px, r * 0.014), 0, TAU);
      g.fill();
    }
  }

  class AtelierCreature extends HTMLElement {
    static observedAttributes = ['paused', 'turn', 'helmet'];

    static define(name, cls) {
      const go = () => customElements.define(name, cls);
      if (window.atelier) go(); else addEventListener('load', go, { once: true });
    }

    get paused() { return this.hasAttribute('paused'); }
    set paused(on) { this.toggleAttribute('paused', !!on); }

    connectedCallback() {
      this.classList.add('creature');
      if (!this.stage) this.markup();
      this.abort = new AbortController();
      const signal = this.abort.signal, on = (el, type, fn) => el.addEventListener(type, fn, { signal });
      this.hover = this.focused = false;
      this.burst_s = 0;
      on(this.stage, 'pointerenter', () => { this.hover = true; this.sync(); });
      on(this.stage, 'pointerleave', () => { this.hover = false; });
      on(this.act, 'focus', () => { this.focused = this.act.matches(':focus-visible'); });
      on(this.act, 'blur', () => { this.focused = false; });
      on(this.act, 'click', () => { this.burst_s = BURST_s; this.paused = false; this.sync(); });
      on(this.pauser, 'click', () => { this.paused = !this.paused; });
      on(matchMedia('(prefers-reduced-motion: reduce)'), 'change', () => this.refresh());
      on(matchMedia('(forced-colors: active)'), 'change', () => this.refresh());
      on(document, 'visibilitychange', () => this.sync());
      if (document.readyState !== 'complete') on(window, 'load', () => this.refresh());
      this.offTheme = atelier.onTheme(() => this.refresh());
      this.init();
      this.reset();
      this.visible = false;
      this.io = new IntersectionObserver((e) => { this.visible = e.at(-1).isIntersecting; this.sync(); });
      this.io.observe(this.stage);
      this.ro = new ResizeObserver(() => this.fit());
      this.ro.observe(this.stage);
      this.fit();
    }

    disconnectedCallback() {
      this.stop();
      this.abort?.abort();
      this.abort = null;
      this.offTheme?.();
      this.io?.disconnect();
      this.ro?.disconnect();
      this.gl?.getExtension('WEBGL_lose_context')?.loseContext();
      this.gl = null;
      this.canvas?.remove(); // a lost context cannot be revived on the same canvas
      this.canvas = null;
      this.dome?.remove();
      this.dome = this.disc = null;
    }

    attributeChangedCallback(name) {
      if (!this.abort) return;
      if (name !== 'paused') this.draw();
      this.sync();
    }

    /* the `turn` attribute swings the view round the animal, in degrees, to check a form from every side.
       Fur strokes and flat sheets are laid out for the piece's own view, so they are only true near 0. */
    get turn() {
      const n = Number(this.getAttribute('turn') ?? 0);
      if (!Number.isFinite(n)) throw new RangeError(`<${this.localName}> turn: "${this.getAttribute('turn')}" is not a number`);
      return n;
    }

    /* the head in the last frame drawn (see creature-geom mark) */
    headLandmarks() { return C.landmarks(this.mesh); }

    markup() {
      const el = (tag, cls, parent = this) => { const e = parent.appendChild(document.createElement(tag)); if (cls) e.className = cls; return e; };
      this.stage = el('div', 'creature__stage');
      this.stage.setAttribute('role', 'img');
      this.stage.style.setProperty('--_creature-aspect', `${this.view.span[0]} / ${this.view.span[1]}`);
      this.probe = el('span', 'creature__probe');
      this.probe.setAttribute('aria-hidden', 'true');
      for (let i = 0; i < 3; i++) el('i', '', this.probe);
      const bar = el('div', 'creature__bar');
      this.caption = el('p', 'creature__caption', bar);
      const buttons = el('span', 'creature__bar', bar); // the two stay together when the bar wraps
      this.act = el('button', 'creature__act', buttons);
      this.pauser = el('button', 'creature__pause', buttons);
      this.act.type = this.pauser.type = 'button';
      this.act.textContent = this.action;
    }

    init() {
      this.canvas = this.stage.appendChild(document.createElement('canvas'));
      this.canvas.setAttribute('aria-hidden', 'true');
      const gl = this.gl = this.canvas.getContext('webgl2', { antialias: true, premultipliedAlpha: true });
      if (!gl) {
        this.caption.textContent = `${this.animal}: the drawing needs WebGL2, which this browser does not offer.`;
        this.stage.setAttribute('aria-label', this.caption.textContent);
        throw new Error(`<${this.localName}> needs WebGL2`);
      }
      const { signal } = this.abort; /* disconnecting loses the old context, and that news can arrive after a move, when a new canvas is drawing */
      this.canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); this.ready = false; this.stop(); }, { signal });
      this.canvas.addEventListener('webglcontextrestored', () => { this.build_gl(); this.fit(); }, { signal });
      this.build_gl();
    }

    build_gl() {
      const gl = this.gl;
      this.shade = program(gl, VS, SHADE);
      this.depth_only = program(gl, VS, DEPTH);
      this.compose = program(gl, QUAD, COMPOSE);
      this.at = new Map(); // uniform locations
      this.vbo = gl.createBuffer();
      this.ibo = gl.createBuffer();
      this.vao = gl.createVertexArray();
      gl.bindVertexArray(this.vao);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.vbo);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.ibo);
      [[3, 0], [3, 12], [4, 24]].forEach(([n, off], i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, 40, off); });
      gl.bindVertexArray(null);
      this.shadow = this.target(SHADOW_PX, SHADOW_PX, false);
      this.buffer = null;
      this.ready = true;
    }

    texture(w, h, internal, format, type, filter) {
      const gl = this.gl, t = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texImage2D(gl.TEXTURE_2D, 0, internal, w, h, 0, format, type, null);
      for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, filter], [gl.TEXTURE_MAG_FILTER, filter], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
      return t;
    }

    target(w, h, color) {
      const gl = this.gl, fbo = gl.createFramebuffer();
      gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
      const depth = this.texture(w, h, gl.DEPTH_COMPONENT24, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT, color ? gl.NEAREST : gl.LINEAR);
      if (!color) {
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL);
      }
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, depth, 0);
      let picture = null;
      if (color) {
        picture = this.texture(w, h, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, gl.NEAREST);
        gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, picture, 0);
      }
      return { fbo, depth, picture };
    }

    fit() {
      const w = this.stage.clientWidth, h = this.stage.clientHeight, gl = this.gl;
      if (!w || !h || !this.ready) return;
      this.w = w; this.h = h;
      // strokes are sub-pixel work: draw at 1.6x or better and let the page scale it down
      this.px = Math.min(Math.max(devicePixelRatio || 1, 1.6), 2, Math.sqrt(PIXELS_MAX / (w * h)));
      this.canvas.width = Math.round(w * this.px);
      this.canvas.height = Math.round(h * this.px);
      if (this.buffer) { gl.deleteFramebuffer(this.buffer.fbo); gl.deleteTexture(this.buffer.depth); gl.deleteTexture(this.buffer.picture); }
      this.buffer = this.target(this.canvas.width, this.canvas.height, true);
      this.refresh();
    }

    knob(name, fallback) {
      const raw = getComputedStyle(this).getPropertyValue(`--creature-${name}`).trim();
      if (!raw) return fallback;
      const n = parseFloat(raw);
      if (!Number.isFinite(n)) throw new RangeError(`<${this.localName}> --creature-${name}: "${raw}" is not a number`);
      return n;
    }

    /* re-read tokens and knobs, then repaint; call it yourself if you theme by anything but data-theme */
    refresh() {
      if (!this.abort || !this.ready || !this.w) return;
      const probe = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
      this.inks = [...this.probe.children].map((i) => getComputedStyle(i).color);
      this.colors = [...this.probe.children].map((i) => {
        probe.clearRect(0, 0, 1, 1);
        probe.fillStyle = getComputedStyle(i).color;
        probe.fillRect(0, 0, 1, 1);
        return [...probe.getImageData(0, 0, 1, 1).data].slice(0, 3).map((c) => c / 255);
      });
      const lum = ([r, g, b]) => 0.2126 * r ** 2.2 + 0.7152 * g ** 2.2 + 0.0722 * b ** 2.2;
      this.flip = lum(this.colors[0]) > lum(this.colors[1]) ? 1 : 0;
      this.knobs = { speed: Math.max(0, this.knob('speed', 1)), scale: Math.min(3, Math.max(0.3, this.knob('scale', 1))), light: this.knob('light', -38), line: Math.max(3, this.knob('line', Math.min(4.2, this.w / 200))) }; // finer strokes for a smaller drawing
      this.frozen = parseFloat(atelier.token(this, '--dur-3')) === 0;
      if (this.motionless) this.pose();
      this.draw();
      this.sync();
    }

    get motionless() { return atelier.reducedMotion() || this.frozen || this.knobs?.speed === 0; }
    get held() { return this.hover || this.focused || this.burst_s > 0; }

    say() {
      const line = this.describe();
      if (this.caption.textContent !== line) {
        this.caption.textContent = line;
      }
      const label = this.hasAttribute('helmet') ? `${line} It wears a glass helmet.` : line;
      if (this.stage.getAttribute('aria-label') !== label) this.stage.setAttribute('aria-label', label);
    }

    sync() {
      if (!this.abort || !this.knobs) return;
      this.act.hidden = this.pauser.hidden = this.motionless;
      const label = this.paused ? 'Play motion' : 'Pause motion';
      if (this.pauser.textContent !== label) this.pauser.textContent = label;
      if (!this.ready || !this.visible || document.hidden || this.paused || this.motionless) return this.stop();
      if (this.raf) return;
      let last_ms = performance.now();
      const tick = (now_ms) => {
        this.raf = requestAnimationFrame(tick);
        const dt_s = Math.min(Math.max(0, now_ms - last_ms) / 1000, DT_MAX_s);
        last_ms = now_ms;
        const from_ms = performance.now();
        this.burst_s = Math.max(0, this.burst_s - dt_s);
        this.step(dt_s * this.knobs.speed, this.held);
        this.draw();
        this.script_ms = (this.script_ms ?? 0) * 0.95 + (performance.now() - from_ms) * 0.05;
      };
      this.raf = requestAnimationFrame(tick);
    }

    stop() { cancelAnimationFrame(this.raf); this.raf = 0; }

    uniform(p, name, ...v) {
      const key = `${p === this.shade ? 's' : p === this.compose ? 'c' : 'd'}${name}`;
      if (!this.at.has(key)) this.at.set(key, this.gl.getUniformLocation(p, name));
      const loc = this.at.get(key);
      if (v.length === 1 && v[0] instanceof Float32Array) this.gl.uniformMatrix4fv(loc, false, v[0]);
      else this.gl[`uniform${v.length}f`](loc, ...v);
    }

    draw() {
      if (!this.ready || !this.buffer || !this.colors) return;
      const gl = this.gl, view = this.view, W = this.canvas.width, H = this.canvas.height;

      // every mesh of the frame in one buffer: ground, the animal, then the blurred copies
      const mesh = C.createMesh(), R = view.radius;
      if (view.ground !== false) {
        for (const [x, z] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) mesh.v.push(view.at[0] + x * R, 0, z * R * 0.7, 0, 1, 0, x, z, 0, 10);
        mesh.i.push(0, 2, 1, 1, 2, 3);
      }
      const extra = this.build(mesh), floor = view.ground !== false ? 6 : 0;
      const parts = [{ first: 0, count: floor, ghost: -1 }, { first: floor, count: mesh.i.length - floor, ghost: -1 }];
      for (const [k, g] of (extra.ghosts ?? []).entries()) {
        const base = mesh.v.length / 10;
        parts.push({ first: mesh.i.length, count: g.i.length, ghost: k });
        for (const n of g.v) mesh.v.push(n);
        for (const n of g.i) mesh.i.push(n + base);
      }
      gl.bindVertexArray(this.vao);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.vbo);
      /* the two upload arrays are kept and only grown: a fresh 1 MB pair every frame is work for the collector */
      this.vdata = fill(this.vdata, Float32Array, mesh.v);
      this.idata = fill(this.idata, Uint32Array, mesh.i);
      gl.bufferData(gl.ARRAY_BUFFER, this.vdata, gl.DYNAMIC_DRAW, 0, mesh.v.length);
      gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, this.idata, gl.DYNAMIC_DRAW, 0, mesh.i.length);

      this.mesh = mesh;
      const cam = basis(view.yaw + this.turn, view.pitch);
      /* a helmet may ask the view to step back a little so the dome stays in the picture */
      const fit = this.hasAttribute('helmet') ? this.helmetFit ?? {} : null;
      const unit = Math.min(W / view.span[0], H / view.span[1]) * this.knobs.scale * (fit?.zoom ?? 1); // canvas pixels per world unit
      const vp = ortho(view.at, cam.right, cam.up, cam.toward, W / unit / 2, H / unit / 2, R * 3);
      const az = (this.knobs.light + (extra.light ?? 0)) * Math.PI / 180, el = 48 * Math.PI / 180;
      const light = norm(add(add(scale(cam.right, Math.sin(az) * Math.cos(el)), [0, Math.sin(el), 0]), scale(cam.toward, Math.cos(az) * Math.cos(el))));
      const lr = norm(cross([0, 1, 0], light));
      const lightVP = ortho(view.at, lr, cross(light, lr), light, R * 1.25, R * 1.25, R * 3);
      const back = norm(sub(scale(cam.right, -Math.sin(az)), scale(cam.toward, 0.4)));

      const p = this.shade, d = this.depth_only;
      gl.useProgram(d);
      gl.enable(gl.DEPTH_TEST);
      // pass 1: depth from the light (the ground casts nothing)
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.shadow.fbo);
      gl.viewport(0, 0, SHADOW_PX, SHADOW_PX);
      gl.clear(gl.DEPTH_BUFFER_BIT);
      this.uniform(d, 'vp', lightVP);
      gl.drawElements(gl.TRIANGLES, parts[1].count, gl.UNSIGNED_INT, parts[1].first * 4);
      // pass 2: strokes
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.buffer.fbo);
      gl.viewport(0, 0, W, H);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.useProgram(p);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, this.shadow.depth);
      this.uniform(p, 'vp', vp);
      this.uniform(p, 'lightVP', lightVP);
      this.uniform(p, 'light', ...light);
      this.uniform(p, 'toCam', ...cam.toward);
      this.uniform(p, 'back', ...back);
      this.uniform(p, 'flip', this.flip);
      this.uniform(p, 'lines', unit / (this.knobs.line * this.px));
      this.uniform(p, 'scroll', extra.scroll ?? 0);
      this.uniform(p, 'pool', 0.7);
      for (const part of parts) {
        this.uniform(p, 'ghost', part.ghost);
        gl.drawElements(gl.TRIANGLES, part.count, gl.UNSIGNED_INT, part.first * 4);
      }
      // pass 3: outlines and colour
      const c = this.compose;
      gl.useProgram(c);
      gl.disable(gl.DEPTH_TEST);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.bindTexture(gl.TEXTURE_2D, this.buffer.picture);
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, this.buffer.depth);
      gl.uniform1i(gl.getUniformLocation(c, 'depth'), 1);
      this.uniform(c, 'ink', ...this.colors[0]);
      this.uniform(c, 'paper', ...this.colors[1]);
      this.uniform(c, 'tint', ...this.colors[2]);
      this.uniform(c, 'edge', Math.max(1, this.px * 0.85));
      this.uniform(c, 'deep', R * 6);
      this.uniform(c, 'step_at', R * 0.035);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.bindTexture(gl.TEXTURE_2D, null);
      gl.activeTexture(gl.TEXTURE0);
      this.wear(fit, cam, unit, az, el);
      this.say();
    }

    /* puts the helmet on the frame just drawn, or takes it off; `disc` is where the dome is, in canvas pixels */
    wear(fit, cam, unit, az, el) {
      if (!fit) {
        this.dome?.remove();
        this.dome = this.disc = null;
        return;
      }
      if (!this.dome) {
        this.dome = this.stage.appendChild(document.createElement('canvas'));
        this.dome.setAttribute('aria-hidden', 'true');
      }
      const { width: W, height: H } = this.canvas, at = this.view.at;
      if (this.dome.width !== W || this.dome.height !== H) { this.dome.width = W; this.dome.height = H; }
      const dome = C.helmet(this.headLandmarks(), fit);
      const screen = (p) => { const d = sub(p, at); return [W / 2 + dot(d, cam.right) * unit, H / 2 - dot(d, cam.up) * unit]; };
      const [x, y] = screen(dome.centre), r = dome.radius * unit;
      this.disc = { x, y, r };
      const g = this.dome.getContext('2d'), [ink, paper] = this.inks;
      g.clearRect(0, 0, W, H);
      glass(g, dome, { screen, r, ...cam, at_light: Math.atan2(Math.sin(el), Math.sin(az) * Math.cos(el)), ink, paper, flip: this.flip, px: this.px * Math.min(1.6, Math.max(0.7, r / this.px / 90)) });
    }
  }

  Object.assign(C, { AtelierCreature });
})();
