"""Run a check script's main() in this process on a setup file written to tmp_path.

In-process because each new interpreter spends seconds importing torch. One test
per script still starts a real one.
"""

import sys
from pathlib import Path
from types import SimpleNamespace

TESTS = Path(__file__).resolve().parent
SCRIPTS = TESTS.parent / "scripts"


def runner(main, sources, tmp_path, monkeypatch, capsys):
    folder = tmp_path / "project"
    folder.mkdir()
    for name, source in sources.items():
        (folder / name).write_text(source.replace("TESTS_DIR", repr(str(TESTS))))

    def run(file, *args, cwd=None):
        before = set(sys.modules)
        monkeypatch.setattr(sys, "path", list(sys.path))
        monkeypatch.chdir(cwd or folder)
        capsys.readouterr()
        try:
            code = main([str(folder / file), *args])
        finally:
            for name in set(sys.modules) - before:
                if str(getattr(sys.modules[name], "__file__", "")).startswith(str(folder)):
                    del sys.modules[name]
        out = capsys.readouterr()
        return SimpleNamespace(returncode=code, stdout=out.out, stderr=out.err)

    return run
