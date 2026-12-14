# Examples

| Folder | Shows |
|---|---|
| `signup-form/` | A browser script with a side effect: it fills a web form, hands unknown required questions back as residue, and submits once |

`signup-form/` is illustrative. The site is a local stand-in (`tests/fake_site.py`), and every name and address is made up. Copy its structure, not its selectors.

Its tests need Chromium: `uvx --from playwright==1.65.2 playwright install --no-remove chromium`. `--no-remove` keeps browser builds that other Playwright versions installed.
