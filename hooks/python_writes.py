"""Work out which files a piece of inline Python would overwrite, move or remove.

It reads the script without running it. It can follow literals, variables, f-strings, +, Path(...) / "x",
os.path.join, globs and sys.argv. It ignores the order of assignments, so a variable stands for everything
it is ever set to. When it can't follow a path, it returns every string in the script as a guess, for the
caller to check against the files it cares about. Appending is not reported, since it keeps what was there.
"""
from __future__ import annotations

import ast
import itertools
import os
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

# os and shutil functions -> positions of the arguments whose file changes.
FILE_ARGUMENTS = {
    "remove": (0,), "unlink": (0,), "truncate": (0,), "rename": (0, 1), "replace": (0, 1),
    "rmtree": (0,), "move": (0, 1), "copy": (1,), "copy2": (1,), "copyfile": (1,),
}
TAKES_FOLDERS = {"rename", "replace", "rmtree", "move"}  # their first argument can be a whole folder
MODULES = {"os", "shutil", "io", "codecs"}
STEPS_MAX = 5000


@dataclass
class Written:
    """Paths, possibly with globs, relative to wherever the script runs."""
    files: set[str] = field(default_factory=set)
    folders: set[str] = field(default_factory=set)  # with everything in them, if they are folders
    guesses: set[str] = field(default_factory=set)


class _Unknown(Exception):
    """The path can't be worked out from the text."""


def written_paths(script: str, arguments: tuple[str, ...] = ()) -> Written:
    """What the script writes. Empty if it doesn't parse, since Python can't run it either."""
    found = Written()
    try:
        tree = ast.parse(script)
        nodes = list(ast.walk(tree))
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return found
    reader = _Reader(nodes, arguments)
    for target, whole_folder in reader.targets(nodes):
        try:
            paths = reader.resolve(target, frozenset())
        except (_Unknown, RecursionError):
            found.guesses.update(n.value for n in nodes if isinstance(n, ast.Constant) and isinstance(n.value, str))
            found.guesses.update(arguments)
        else:
            (found.folders if whole_folder else found.files).update(paths)
    for paths in (found.files, found.folders, found.guesses):
        paths.difference_update([p for p in paths if not p or "\0" in p or "\n" in p])
    return found


class _Reader:
    def __init__(self, nodes: list[ast.AST], arguments: tuple[str, ...]) -> None:
        self.arguments = list(arguments)
        self.values: dict[str, list[ast.expr]] = {}  # variable -> everything it is set to
        self.imported: dict[str, str] = {}  # local name -> os or shutil function
        self.steps = 0
        for node in nodes:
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

    def targets(self, nodes: list[ast.AST]) -> Iterator[tuple[ast.expr, bool]]:
        """The expression for each path some call changes, and whether it may be a whole folder."""
        for call in nodes:
            if not isinstance(call, ast.Call):
                continue
            func, args = call.func, call.args
            owner: ast.expr | None = None
            if isinstance(func, ast.Name):
                name = "open" if func.id == "open" else self.imported.get(func.id, "")
            elif isinstance(func, ast.Attribute):
                name = func.attr
                if not (isinstance(func.value, ast.Name) and func.value.id in MODULES):
                    owner = func.value
            else:
                continue
            if name == "open":
                # path.open("w") has the mode first. open(path, "w") and gzip.open(path, "w") have it second.
                on_path = owner is not None and (not args or _mode(args[0]) is not None)
                path = owner if on_path else args[0] if args else None
                if path is not None and _overwrites(call, 0 if on_path else 1):
                    yield path, False
            elif owner is None:
                for i in FILE_ARGUMENTS.get(name, ()):
                    if i < len(args):
                        yield args[i], i == 0 and name in TAKES_FOLDERS
            elif name in ("write_text", "write_bytes", "unlink"):
                yield owner, False
            elif name in ("rename", "replace") and len(args) == 1:  # str.replace takes two
                yield owner, True
                yield args[0], False

    def resolve(self, node: ast.expr, seen: frozenset[str]) -> set[str]:
        """Every path the expression may stand for. Raises _Unknown."""
        self._count(1)
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return {node.value}
        if isinstance(node, ast.Name) and node.id in self.values and node.id not in seen:
            return self._any(self.values[node.id], seen | {node.id})
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            return self._any(node.elts, seen)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            return self._combine([node.left, node.right], seen, os.path.join)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return self._combine([node.left, node.right], seen, _concatenate)
        if isinstance(node, ast.JoinedStr):
            parts = [p.value if isinstance(p, ast.FormattedValue) else p for p in node.values]
            return self._combine(parts, seen, _concatenate)
        if isinstance(node, ast.Subscript) and ast.unparse(node.value) == "sys.argv":
            if isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, int) and node.slice.value > 0:
                return set(self.arguments[node.slice.value - 1:node.slice.value])
            return set(self.arguments)
        if isinstance(node, ast.Call):
            return self._resolve_call(node, seen)
        raise _Unknown

    def _resolve_call(self, call: ast.Call, seen: frozenset[str]) -> set[str]:
        name = ast.unparse(call.func)
        if name in ("Path", "pathlib.Path", "os.path.join") and call.args:
            return self._combine(call.args, seen, os.path.join)
        if name in ("str", "sorted", "list", "glob.glob", "glob.iglob") and call.args:
            return self.resolve(call.args[0], seen)
        if isinstance(call.func, ast.Attribute):
            owner, method = call.func.value, call.func.attr
            if method in ("glob", "joinpath"):
                return self._combine([owner, *call.args], seen, os.path.join)
            if method == "rglob" and len(call.args) == 1:
                return self._combine([owner, ast.Constant("**"), call.args[0]], seen, os.path.join)
            if method == "iterdir":
                return self._combine([owner, ast.Constant("*")], seen, os.path.join)
            if method in ("resolve", "absolute"):
                return self.resolve(owner, seen)
        raise _Unknown

    def _any(self, nodes: list[ast.expr], seen: frozenset[str]) -> set[str]:
        return {path for node in nodes for path in self.resolve(node, seen)}

    def _combine(self, parts: list[ast.expr], seen: frozenset[str], join: Callable[..., str]) -> set[str]:
        combined: set[str] = set()
        for choice in itertools.product(*[self.resolve(part, seen) for part in parts]):
            self._count(1)
            combined.add(join(*choice))
        return combined

    def _count(self, steps: int) -> None:
        self.steps += steps
        if self.steps > STEPS_MAX:
            raise _Unknown


def _concatenate(*parts: str) -> str:
    return "".join(parts)


def _mode(node: ast.expr) -> str | None:
    """The text of an open() mode, or None if this isn't one."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value and set(node.value) <= set("rwxabt+U"):
        return node.value
    return None


def _overwrites(call: ast.Call, position: int) -> bool:
    """Whether open()'s mode can change what the file already holds."""
    node = next((k.value for k in call.keywords if k.arg == "mode"), None)
    if node is None and len(call.args) > position:
        node = call.args[position]
    if node is None:
        return False
    if not isinstance(node, ast.Constant):
        return True
    mode = _mode(node) or ""
    return "w" in mode or ("r" in mode and "+" in mode)
