"""Opens one GitHub issue per finding of the weekly scan. Reads the scan's JSON from FINDINGS."""

import json
import os
import subprocess

LABEL = "factory-scan"
ISSUES_MAX = 5


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True, timeout=60).stdout


def plain(text):
    return str(text).replace("@", "@\u200b")


def main():
    findings = json.loads(os.environ["FINDINGS"])["findings"]
    gh("label", "create", LABEL, "--force", "--description", "Found by the weekly codebase scan")
    # Closed ones count too: closing an issue is how the user turns a finding down.
    known = {
        i["title"]
        for i in json.loads(
            gh("issue", "list", "--label", LABEL, "--state", "all", "--limit", "500", "--json", "title")
        )
    }
    new = [f for f in findings if plain(f["title"]) not in known]
    for f in new[:ISSUES_MAX]:
        body = "\n\n".join(
            [
                f"`{f['file']}:{f['line']}`",
                plain(f["problem"]),
                f"**What goes wrong:** {plain(f['failure'])}",
                f"**Suggested fix:** {plain(f['fix'])}",
            ]
        )
        gh("issue", "create", "--label", LABEL, "--title", plain(f["title"]), "--body", body)
    print(f"{len(findings)} found, {min(len(new), ISSUES_MAX)} opened, {len(findings) - len(new)} already known")


if __name__ == "__main__":
    main()
