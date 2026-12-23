# csvstat

Summary statistics for each column of a CSV file.

```bash
pip install -e .
csvstat examples/sales.csv
csvstat examples/sales.csv --format json --columns units,price
csvstat examples/sales_semicolon.csv --delimiter ";"
```

Options: `--delimiter`, `--columns`, `--format table|json`, `--log-level`.
The cache directory is `CSVSTAT_CACHE_DIR` (default `~/.cache/csvstat`).
