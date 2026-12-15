"""Work out which files a piece of inline Python would overwrite, move or remove.

It reads the script without running it. A path it can follow (a literal, a variable, Path(...) / "x",
os.path.join, a glob, sys.argv) is returned as written. When it can't follow one, it returns every string
in the script, so the caller can check whether any of them is a file it cares about. Appending is not
reported, since it keeps what was there.
"""
from __future__ import annotations

import ast
import itertools
import os
from collections.abc import Iterator

# os and shutil functions -> positions of the arguments whose file changes.
FUNCTIONS = {
    "remove": (0,), "unlink": (0,), "truncate": (0,), "rename": (0, 1), "replace": (0, 1),
    "rmtree": (0,), "move": (0, 1), "copy": (1,), "copy2": (1,), "copyfile": (1,),
}
PATHS_MAX = 200


class _Unknown(Exception):
    """The path can't be worked out from the text."""


def written_paths(script: str, arguments: tuple[str, ...] = ()) -> list[str]:
    """Paths, possibly with globs, relative to wherever the script runs. Empty if it doesn't parse."""
    try:
        tree = ast.parse(script)
    except (SyntaxError, ValueError, RecursionError):
        return []  # Python can't run it either
    reader = _Reader(tree, arguments)
    found: dict[str, None] = {}
    for target in reader.targets(tree):
        try:
            paths = reader.resolve(target, frozenset())
        except _Unknown:
            paths = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
            paths += arguments
        found.update(dict.fromkeys(p for p in paths if p and "\0" not in p and "\n" not in p))
    return list(found)


class _Reader:
    def __init__(self, tree: ast.Module, arguments: tuple[str, ...]) -> None:
        self.arguments = list(arguments)
        self.values: dict[str, list[ast.expr]] = {}  # variable -> everything it is set to
        self.imported: dict[str, str] = {}  # local name -> os or shutil function
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    self._set(target, node.value)
            elif isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
                self._set(node.target, node.iter)
            elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)) and node.value is not None:
                self._set(node.target, node.value)
            elif isinstance(node, ast.ImportFrom) and node.module in ("os", "shutil"):
                self.imported.update({a.asname or a.name: a.name for a in node.names})

    def _set(self, target: ast.expr, value: ast.expr) -> None:
        if isinstance(target, ast.Name):
            self.values.setdefault(target.id, []).append(value)

    def targets(self, tree: ast.Module) -> Iterator[ast.expr]:
        """The expression for each file that some call writes, moves or removes."""
        for call in ast.walk(tree):
            if not isinstance(call, ast.Call):
                continue
            func, args = call.func, call.args
            if isinstance(func, ast.Name):
                name, owner = self.imported.get(func.id, ""), None
                if func.id == "open":
                    name = "open"
            elif isinstance(func, ast.Attribute):
                name, owner = func.attr, func.value
                if isinstance(owner, ast.Name) and owner.id in ("os", "shutil", "io", "codecs"):
                    owner = None
            else:
                continue
            if name == "open":
                path = args[:1] if owner is None else [owner]
                if path and _overwrites(call, 1 if owner is None else 0):
                    yield path[0]
            elif owner is None:
                yield from (args[i] for i in FUNCTIONS.get(name, ()) if i < len(args))
            elif name in ("write_text", "write_bytes", "unlink"):
                yield owner
            elif name in ("rename", "replace") and len(args) == 1:  # str.replace takes two
                yield from (owner, args[0])

    def resolve(self, node: ast.expr, seen: frozenset[str]) -> list[str]:
        """Every path the expression may stand for. Raises _Unknown."""
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return [node.value]
        if isinstance(node, ast.Name) and node.id in self.values and node.id not in seen:
            return [p for value in self.values[node.id] for p in self.resolve(value, seen | {node.id})]
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            return [p for item in node.elts for p in self.resolve(item, seen)]
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            return self._join([node.left, node.right], seen)
        if isinstance(node, ast.Subscript) and ast.unparse(node.value) == "sys.argv":
            return self.arguments
        if isinstance(node, ast.Call):
            return self._resolve_call(node, seen)
        raise _Unknown

    def _resolve_call(self, call: ast.Call, seen: frozenset[str]) -> list[str]:
        name = ast.unparse(call.func)
        if name in ("Path", "pathlib.Path", "os.path.join") and call.args:
            return self._join(call.args, seen)
        if name in ("str", "sorted", "list", "glob.glob", "glob.iglob") and call.args:
            return self.resolve(call.args[0], seen)
        if isinstance(call.func, ast.Attribute):
            owner, method = call.func.value, call.func.attr
            if method in ("glob", "joinpath"):
                return self._join([owner, *call.args], seen)
            if method in ("rglob", "resolve", "absolute", "iterdir"):
                return self.resolve(owner, seen)
        raise _Unknown

    def _join(self, parts: list[ast.expr], seen: frozenset[str]) -> list[str]:
        choices = [self.resolve(part, seen) for part in parts]
        joined = [os.path.join(*c) for c in itertools.islice(itertools.product(*choices), PATHS_MAX + 1)]
        if len(joined) > PATHS_MAX:
            raise _Unknown
        return joined


def _overwrites(call: ast.Call, position: int) -> bool:
    """Whether open()'s mode can change what the file already holds."""
    mode = next((k.value for k in call.keywords if k.arg == "mode"), None)
    if mode is None and len(call.args) > position:
        mode = call.args[position]
    if mode is None:
        return False
    if not isinstance(mode, ast.Constant):
        return True
    return isinstance(mode.value, str) and ("w" in mode.value or ("r" in mode.value and "+" in mode.value))
