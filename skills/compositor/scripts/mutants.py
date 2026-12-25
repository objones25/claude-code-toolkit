"""Break the key logic one piece at a time; every mutant must make the tests fail.

python3 mutants.py <folder holding compositor.js and test/>
The folder is copied to a temporary one; the original is not changed. Takes several minutes.
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTANTS = [
    ('linebreak.js', "if (line.flagged && prev.flagged) d += o.flaggedDemerits;", "", 'no stacked-hyphen penalty'),
    ('linebreak.js', "if (Math.abs(line.fitness - prev.fitness) > 1) d += o.fitnessDemerits;", "", 'no fitness demerits'),
    ('linebreak.js', "let d = p >= 0 ? (base + p) ** 2 : p > FORCED ? base ** 2 - p ** 2 : base ** 2;", "let d = base ** 2 + p;", 'wrong penalty formula'),
    ('linebreak.js', "if (prev.flagged) d += o.finalHyphenDemerits;\n      if (line.chars < o.minLastChars && line.from", "if (line.chars < o.minLastChars && line.from", 'hyphen into the last line'),
    ('linebreak.js', "(line.overfull && line.beyond > p.hangMax)", "line.overfull", 'pruning ignores what hangs'),
    ('linebreak.js', "if (o.looseness) {\n    const want", "if (false) {\n    const want", 'looseness ignored'),
    ('linebreak.js', " && items[i].y !== Infinity", "", 'break at the finishing glue'),
    ('compositor.js', "const REPAIRS = 3;", "const REPAIRS = 0;", 'no repair passes'),
    ('compositor.js', "span.style.marginLeft = `${-hangs[r].get(from)}px`;", "", 'no left hang'),
    ('compositor.js', "clearTimeout(timer);\n      document", "document", 'destroy leaves the timer'),
    ('compositor.js', "      observer.disconnect();\n", "", 'destroy keeps the resize observer'),
    ('compositor.js', "      mutations.disconnect();\n      clearTimeout", "      clearTimeout", 'destroy keeps the mutation observer'),
    ('compositor.js', "document.fonts.removeEventListener('loadingdone', fontsArrived);", "", 'destroy keeps the font listener'),
    ('compositor.js', "observer.observe(element);\n  if (element.parentElement) observer.observe(element.parentElement);", "", 'no resize observer'),
    ('compositor.js', "document.fonts.addEventListener('loadingdone', fontsArrived);", "", 'no font listener'),
    ('compositor.js', "broken = seen.filter((s) => s && !s.ok).length;", "broken = 0;", 'broken always 0'),
    ('compositor.js', "    restoreStyle();\n  }", "  }", 'styles not restored'),
    ('compositor.js', "if (![...composed].some((el) => ranges.some((r) => r.intersectsNode(el)))) return;", "return;", 'copy handler off'),
]


def main(source: Path) -> int:
    modules = next((p / 'node_modules' for p in [source, *source.parents] if (p / 'node_modules').is_dir()), None)
    if modules is None:
        sys.exit(f'no node_modules at or above {source}: run npm install there first')
    bad = 0
    for file, old, new, name in MUTANTS:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / 'copy'
            shutil.copytree(source, copy, ignore=shutil.ignore_patterns('node_modules'))
            (copy / 'node_modules').symlink_to(modules)
            text = (copy / file).read_text()
            if text.count(old) != 1:
                print(f'STALE    {name}: its pattern is in {file} {text.count(old)} times')
                bad += 1
                continue
            (copy / file).write_text(text.replace(old, new))
            run = subprocess.run('node --test --test-concurrency=1 --test-timeout=30000 --test-reporter=spec test/*.test.js',
                                 shell=True, cwd=copy, capture_output=True, text=True, timeout=300)
            failed = re.search(r'fail (\d+)', run.stdout)
            killed = run.returncode != 0
            bad += not killed
            print(f"{'killed  ' if killed else 'SURVIVED'} {name} ({failed[1] if failed else '?'} failing)", flush=True)
    return 1 if bad else 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(Path(sys.argv[1]).resolve()))
