"""Lists every one-step change to the Python files of a package: a flipped comparison, and/or swapped, one clause dropped,
a `not` or minus dropped, the branches of `a if c else b` swapped, + for -, a whole number plus one, True for False, and one
string dropped from a tuple, list or set. Each is one bug to plant with run.py.

    python code_changes.py <repo> <package folder> <out.json>
"""
import ast
import collections
import copy
import json
import sys
from pathlib import Path

REPO, PACKAGE, OUT = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
SWAP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}


def variants(node):
    """Mutated copies of one expression node, each with a word for what changed."""
    if isinstance(node, ast.Compare):
        for i, op in enumerate(node.ops):
            new = copy.deepcopy(node); new.ops[i] = SWAP[type(op)](); yield "compare", new
    elif isinstance(node, ast.BoolOp):
        new = copy.deepcopy(node); new.op = ast.Or() if isinstance(node.op, ast.And) else ast.And(); yield "and-or", new
        if len(node.values) > 1:
            for i in range(len(node.values)):
                new = copy.deepcopy(node); del new.values[i]
                yield "drop-clause", new if len(new.values) > 1 else new.values[0]
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.Not, ast.USub)) and not isinstance(node.operand, ast.Constant):
        yield "drop-not" if isinstance(node.op, ast.Not) else "drop-minus", copy.deepcopy(node.operand)
    elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
        yield "bool", ast.Constant(not node.value)
    elif isinstance(node, ast.Constant) and type(node.value) is int:
        yield "number", ast.Constant(node.value + 1)
    elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
        new = copy.deepcopy(node); new.op = ast.Sub() if isinstance(node.op, ast.Add) else ast.Add(); yield "plus-minus", new
    elif isinstance(node, (ast.Tuple, ast.List, ast.Set)) and len(node.elts) >= 2 and all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in node.elts):
        for i in range(len(node.elts)):
            new = copy.deepcopy(node); del new.elts[i]; yield "drop-item", new
    elif isinstance(node, ast.IfExp):
        new = copy.deepcopy(node); new.body, new.orelse = new.orelse, new.body; yield "swap-branches", new


def skipped(tree):
    """Nodes where a change is no bug: annotations, docstrings, text inside f-strings, and the `if __name__` line."""
    out = set()
    for node in ast.walk(tree):
        parts = []
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            parts += [node.returns, *(a.annotation for a in ast.walk(node.args) if isinstance(a, ast.arg))]
        if isinstance(node, ast.AnnAssign):
            parts.append(node.annotation)
        if isinstance(node, ast.JoinedStr):
            parts.append(node)
        if isinstance(node, ast.If) and isinstance(node.test, ast.Compare) and isinstance(node.test.left, ast.Name) and node.test.left.id == "__name__":
            parts.append(node.test)
        for part in parts:
            if part is not None:
                out |= {id(n) for n in ast.walk(part)}
    return out


def main():
    found = []
    for file in sorted((REPO / PACKAGE).rglob("*.py")):
        source = file.read_bytes()
        lines = source.split(b"\n")
        starts = [0]
        for line in lines:
            starts.append(starts[-1] + len(line) + 1)
        tree = ast.parse(source)
        skip = skipped(tree)
        owner = {}
        for fn in ast.walk(tree):
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for n in ast.walk(fn):
                    owner[id(n)] = fn.name  # the innermost wins, since inner functions are walked later
        seen = set()
        for node in ast.walk(tree):
            if id(node) in skip or not isinstance(node, ast.expr):
                continue
            a, b = starts[node.lineno - 1] + node.col_offset, starts[node.end_lineno - 1] + node.end_col_offset
            for kind, new in variants(node):
                text = "(" + ast.unparse(ast.fix_missing_locations(new)) + ")"
                mutated = source[:a] + text.encode() + source[b:]
                if mutated in seen:
                    continue
                seen.add(mutated)
                try:
                    ast.parse(mutated)
                except SyntaxError:
                    continue
                found.append({"id": f"c{len(found):05}", "file": str(file.relative_to(REPO)), "function": owner.get(id(node), "<module>"), "kind": kind, "line": node.lineno,
                              "start": a, "end": b, "was": source[a:b].decode()[:160], "now": text[:160], "now_full": text})
    OUT.write_text(json.dumps(found, indent=0))
    print(len(found), "changes:", dict(collections.Counter(m["kind"] for m in found).most_common()))


main()
