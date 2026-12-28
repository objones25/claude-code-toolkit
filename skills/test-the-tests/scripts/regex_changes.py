"""Lists every one-step change inside the regular expressions of a package: a dropped alternative, anchor, lookaround, flag
or class member, a class no longer negated, and a repeat loosened or tightened. Same records as code_changes.py.
Patterns built with f-strings are skipped.

    python regex_changes.py <repo> <package folder> <out.json>
"""
import ast
import collections
import io
import json
import re
import sys
import tokenize
from pathlib import Path

REPO, PACKAGE, OUT = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
LOOKS_LIKE = re.compile(r"\(\?|\\[bdwsSDW.]|\[\^")
REPEAT = re.compile(r"\{(\d+)(?:(,)(\d*))?\}")


def class_end(p, i):
    j = i + 1
    if p[j:j + 1] == "^":
        j += 1
    if p[j:j + 1] == "]":
        j += 1
    while j < len(p) and p[j] != "]":
        j += 2 if p[j] == "\\" else 1
    return j


def class_items(p, start, end):
    """(from, to) of each member between start and end, a range counting as one."""
    units, j = [], start
    while j < end:
        k = j + (2 if p[j] == "\\" else 1)
        units.append((j, k)); j = k
    items, n = [], 0
    while n < len(units):
        if n + 2 < len(units) and p[units[n + 1][0]:units[n + 1][1]] == "-":
            items.append((units[n][0], units[n + 2][1])); n += 3
        else:
            items.append(units[n]); n += 1
    return items


def changes(p):
    """(kind, from, to, replacement) for every one-step change of pattern p."""
    out, stack, i, after_repeat = [], [{"start": 0, "body": 0, "pipes": [], "look": False}], 0, False

    def close(group, end):
        bounds = [group["body"], *group["pipes"], end]
        if len(bounds) > 2:
            for n in range(len(bounds) - 1):
                out.append(("drop-alternative", bounds[0], bounds[1] + 1, "") if n == 0 else ("drop-alternative", bounds[n], bounds[n + 1], ""))
    while i < len(p):
        c, repeat = p[i], False
        if c == "\\":
            if p[i + 1:i + 2] in ("b", "B", "A", "Z"):
                out.append(("drop-anchor", i, i + 2, ""))
            i += 2
        elif c == "[":
            end = class_end(p, i)
            first = i + 1
            if p[first:first + 1] == "^":
                out.append(("drop-negation", first, first + 1, "")); first += 1
            items = class_items(p, first, end)
            if len(items) > 1:
                out += [("drop-class-member", a, b, "") for a, b in items]
            i = end + 1
        elif c == "(":
            if m := re.compile(r"\(\?[aiLmsux]+\)").match(p, i):
                out.append(("drop-flag", i, m.end(), "")); i = m.end(); continue
            m = re.compile(r"\(\?(?:[:=!]|<[=!]|P<\w+>|[aiLmsux-]+:)|\((?!\?)").match(p, i)
            if not m:  # (?P=name), (?#...) and the like: step over the bracket
                i += 1; continue
            stack.append({"start": i, "body": m.end(), "pipes": [], "look": p[i:m.end()] in ("(?=", "(?!", "(?<=", "(?<!")})
            i = m.end()
        elif c == ")":
            if len(stack) > 1:
                group = stack.pop()
                close(group, i)
                if group["look"]:
                    out.append(("drop-lookaround", group["start"], i + 1, ""))
            i += 1
        elif c == "|":
            stack[-1]["pipes"].append(i); i += 1
        elif c in "^$":
            out.append(("drop-anchor", i, i + 1, "")); i += 1
        elif c in "*+?":
            if not after_repeat:
                out.append(("repeat", i, i + 1, {"*": "+", "+": "*", "?": ""}[c]))
            repeat = True; i += 1
        elif c == "{" and (m := REPEAT.match(p, i)):
            low, comma, high = int(m[1]), m[2], m[3]
            if not comma or not high or low + 1 <= int(high):
                out.append(("repeat", m.start(1), m.end(1), str(low + 1)))
            if high and int(high) - 1 >= max(low, 1):
                out.append(("repeat", m.start(3), m.end(3), str(int(high) - 1)))
            repeat = True; i = m.end()
        else:
            i += 1
        after_repeat = repeat
    close(stack[0], len(p))
    return out


def literals(source):
    """Each plain string literal as (first char, last char, prefix, text between the quotes)."""
    found = []
    starts = [0]
    for line in source.split("\n"):
        starts.append(starts[-1] + len(line) + 1)
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type == tokenize.STRING:
            a, b = starts[tok.start[0] - 1] + tok.start[1], starts[tok.end[0] - 1] + tok.end[1]
            m = re.match(r"([A-Za-z]*)('''|\"\"\"|'|\")", tok.string)
            found.append((a + len(m[0]), b - len(m[2]), m[1].lower()))
    return found


def main():
    found, skipped = [], collections.Counter()
    for file in sorted((REPO / PACKAGE).rglob("*.py")):
        source = file.read_text()
        tree = ast.parse(source)
        line_starts = [0]
        for line in source.encode().split(b"\n"):
            line_starts.append(line_starts[-1] + len(line) + 1)
        raw = source.encode()

        def as_chars(line, col, raw=raw, line_starts=line_starts):
            return len(raw[:line_starts[line - 1] + col].decode())
        pieces = literals(source)
        owner, in_call, in_fstring = {}, set(), set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for n in ast.walk(node):
                    owner[id(n)] = node.name
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "re" and node.args:
                in_call.add(id(node.args[0]))
                if len(node.args) > 1 and node.func.attr == "compile":
                    a, b = as_chars(node.args[0].end_lineno, node.args[0].end_col_offset), as_chars(node.args[1].end_lineno, node.args[1].end_col_offset)
                    found.append({"file": str(file.relative_to(REPO)), "function": owner.get(id(node), "<module>"), "kind": "drop-flag", "line": node.lineno, "a": a, "b": b, "new": "", "was": source[a:b], "now": "(flags removed)"})
            if isinstance(node, ast.JoinedStr):
                in_fstring |= {id(n) for n in ast.walk(node)}
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Constant) and isinstance(node.value, str)) or id(node) in in_fstring:
                continue
            p = node.value
            if not (id(node) in in_call or (len(p) >= 6 and LOOKS_LIKE.search(p))):
                continue
            try:
                re.compile(p)
            except re.error:
                continue
            a, b = as_chars(node.lineno, node.col_offset), as_chars(node.end_lineno, node.end_col_offset)
            mine = [x for x in pieces if a <= x[0] and x[1] <= b]
            if "".join(source[x:y] for x, y, _ in mine) != p:  # escapes the source spells differently from the pattern
                skipped[file.name] += 1
                continue
            offsets, at = [], 0
            for x, y, _ in mine:
                offsets.append(at); at += y - x
            seen = set()
            for kind, lo, hi, new in changes(p):
                changed = p[:lo] + new + p[hi:]
                if changed in seen or changed == p:
                    continue
                seen.add(changed)
                try:
                    re.compile(changed)
                except re.error:
                    continue
                parts = []
                for (x, y, _), start in zip(mine, offsets, strict=True):
                    end = start + (y - x)
                    keep = p[start:min(lo, end)] if lo > start else ""
                    put = new if start <= lo < end or (lo == end == len(p)) else ""
                    tail = p[max(hi, start):end] if hi < end else ""
                    parts.append(keep + put + tail)
                text = parts[0] + "".join(source[mine[n][1]:mine[n + 1][0]] + parts[n + 1] for n in range(len(mine) - 1))
                found.append({"file": str(file.relative_to(REPO)), "function": owner.get(id(node), "<module>"), "kind": kind, "line": node.lineno, "a": mine[0][0], "b": mine[-1][1], "new": text,
                              "was": p[max(0, lo - 30):hi + 30], "now": p[max(0, lo - 30):lo] + "«" + new + "»" + p[hi:hi + 30]})
    out = []
    for n, m in enumerate(found):
        source = (REPO / m["file"]).read_text()
        mutated = source[:m["a"]] + m["new"] + source[m["b"]:]
        try:
            ast.parse(mutated)
        except SyntaxError:
            continue
        out.append({"id": f"r{n:05}", "file": m["file"], "function": m["function"], "kind": m["kind"], "line": m["line"], "start": len(source[:m["a"]].encode()), "end": len(source[:m["b"]].encode()),
                    "was": m["was"], "now": m["now"], "now_full": m["new"]})
    OUT.write_text(json.dumps(out, indent=0))
    print(len(out), "changes:", dict(collections.Counter(m["kind"] for m in out).most_common()))
    if skipped:
        print("patterns skipped because their source spells an escape differently:", dict(skipped))


main()
