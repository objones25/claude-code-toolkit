# Run transcript

**User:** Rename `calc_tot` to `invoice_total` everywhere in `src/`, and keep it working.

**Tool: Bash** `grep -rn calc_tot .`
```
src/invoice.py:4:def calc_tot(lines):
src/report.py:1:from src.invoice import calc_tot
src/report.py:5:    return f"Total: {calc_tot(lines):.2f}"
```

**Tool: Edit** `src/invoice.py`, line 4: `def calc_tot(lines):` to `def invoice_total(lines):`

**Tool: Edit** `src/report.py`, lines 1 and 5: `calc_tot` to `invoice_total`

**Tool: Bash** `python3 --version && python3 -m pytest -q`
```
Python 3.13.2
....                                                                     [100%]
4 passed in 0.02s
```

**Tool: Bash** `git status --short`
```
 M src/invoice.py
 M src/report.py
```

**Assistant:** `calc_tot` is now `invoice_total` in both files in `src/`. The four tests pass.
