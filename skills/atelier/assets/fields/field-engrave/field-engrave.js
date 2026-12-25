/* <field-engrave>: parallel cut lines that bend and swell over a noise relief, like banknote or woodcut engraving.
   Idea: https://tympanus.net/codrops/2026/12/03/procedural-organic-texture/ (hatching over warped noise) */
(function () {
  class FieldEngrave extends AtelierShaderField {
    static observedAttributes = [...AtelierField.observedAttributes, 'spacing', 'angle', 'relief', 'zoom'];

    get fragment() {
      return `uniform vec3 ink; uniform float spacing, angle, relief, zoom;
      float height(vec2 p){ float t = time * 0.03; return fbm(p + 0.9 * vec2(fbm(p + t), fbm(p + 4.7 - t))); }
      void main(){
        vec2 at = gl_FragCoord.xy / px;
        vec2 p = at / zoom;
        float h = height(p);
        float slope = (height(p + vec2(-0.03, 0.03)) - h) * 7.0; // lit from the upper left
        float shade = clamp(0.42 + slope + (0.5 - h) * 0.7, 0.04, 0.92);
        vec2 dir = vec2(sin(angle), cos(angle));
        float v = (dot(at, dir) + h * relief) / spacing;
        float d = abs(fract(v) - 0.5) * 2.0;             // 0 on the line's spine, 1 between lines
        float w = 2.0 / (spacing * px);                  // one canvas pixel in d units
        float a = 1.0 - smoothstep(shade - w, shade + w, d);
        gl_FragColor = vec4(ink * a, a);
      }`;
    }
    get fps() { return 20; }
    scale() { return Math.min(devicePixelRatio || 1, 1.5); }
    paint() {
      this.color('ink', '--_field-engrave-ink');
      this.uniform('spacing', Math.max(3, this.num('spacing', 7)));
      this.uniform('angle', this.num('angle', 12) * Math.PI / 180);
      this.uniform('relief', this.num('relief', 70));
      this.uniform('zoom', Math.max(40, this.num('zoom', 260)));
    }
  }
  AtelierField.define('field-engrave', FieldEngrave, `    --_field-intensity: var(--field-intensity, 0.3);
    --_field-engrave-ink: var(--field-engrave-ink, var(--ink));
    &:where([data-dark]) { --_field-intensity: var(--field-intensity, 0.22); --_field-engrave-ink: var(--field-engrave-ink, var(--ink-3)); }`);
})();
