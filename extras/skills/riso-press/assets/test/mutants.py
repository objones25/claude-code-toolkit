"""Breaks one piece of behaviour at a time in a throwaway copy and checks that a test notices.

Run from the folder above this one: python3 -I test/mutants.py
"""
import pathlib
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
NODE = ['node', '--test', 'test/riso.test.js']


def browser(name):
    return ['node', '--test', '--test-timeout=60000', f'--test-name-pattern={name}', 'test/browser.test.js']


# name: (file, text to replace, replacement, test command that must then fail)
MUTANTS = {
    'transparency composited on black': ('riso.js', 'lut.lookupInto(out, p, data[i] * alpha + white, data[i + 1] * alpha + white, data[i + 2] * alpha + white)', 'lut.lookupInto(out, p, data[i] * alpha, data[i + 1] * alpha, data[i + 2] * alpha)', NODE),
    'no fleck cleanup': ('riso.js', 'if (plate[p] < 0.06) plate[p] = Math.max(0, plate[p] * 2 - 0.06);', 'if (false) ;', NODE),
    'no solid close-up': ('riso.js', 'else if (plate[p] > 0.94) plate[p] = Math.min(1, plate[p] * 2 - 0.94);', 'else if (false) ;', NODE),
    'no edge starving': ('riso.js', 'if (edge > 0) { density -= s.starve * edge * hole; miss += s.starve * edge; }', 'if (false) ;', NODE),
    'no misregistration': ('riso.js', 'const dx = offset() * s.misregistration_px, dy = offset() * s.misregistration_px;', 'const dx = offset() * 0, dy = offset() * 0;', NODE),
    'no dot gain': ('riso.js', 'if (!master) a += s.dotGain * 4 * a * (1 - a);', '', NODE),
    'no pinholes': ('riso.js', 'if (miss > 0.86) density -= s.speckle * (miss - 0.86) * 5;', '', NODE),
    'no paper tooth': ('riso.js', 'const shade = 1 + s.texture * grain * 2;', 'const shade = 1;', NODE),
    'bands separate too few rows at the seam': ('riso.js', 'const reach = Math.ceil(Math.max(drift, 4 * 4)) + 4;', 'const reach = Math.ceil(drift) + 4;', NODE),
    'suggested inks print dark first': ('riso.js', 'lightness(b) - lightness(a)', 'lightness(a) - lightness(b)', NODE),
    'ink choice ignores hue loss': ('riso.js', 'const HUE_WEIGHT = 0.15;', 'const HUE_WEIGHT = 0;', browser('suggested pair for citrus')),
    'a bad job wedges the worker queue': ('riso.js', '    running.reject(error);\n    running = null;\n    pump();', '    throw error;', browser('cannot receive')),
    'glyphs hidden by color, not fill': ('riso-element.js', '-webkit-text-fill-color: transparent !important; -webkit-text-stroke-color', 'color: transparent !important; -webkit-text-fill-color: transparent !important; -webkit-text-stroke-color', browser('focus rings')),
}

alive = []
for name, (file, old, new, command) in MUTANTS.items():
    # inside ROOT, so the copy still finds node_modules above it
    with tempfile.TemporaryDirectory(dir=ROOT, prefix='.mutant-') as tmp:
        shutil.copytree(ROOT, tmp, dirs_exist_ok=True, ignore=shutil.ignore_patterns('node_modules', '.mutant-*'))
        target = pathlib.Path(tmp, file)
        source = target.read_text()
        if source.count(old) != 1:
            raise SystemExit(f'{name}: expected the text once in {file}, found it {source.count(old)} times. Update MUTANTS.')
        target.write_text(source.replace(old, new))
        died = subprocess.run(command, cwd=tmp, capture_output=True, timeout=300).returncode != 0
    print('dies ' if died else 'LIVES', name)
    if not died:
        alive.append(name)
raise SystemExit(f'{len(alive)} of {len(MUTANTS)} survived: {", ".join(alive)}' if alive else 0)
