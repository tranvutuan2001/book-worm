#!/usr/bin/env python3
"""Check Python changes against the CLAUDE.md rules that a machine can decide.

Only lines added since the merge base with --base are reported, so touching a file
that predates the rules does not oblige anyone to clean the rest of it up.
Use --all to audit every line instead. Standard library only.

Exit status: 0 clean, 1 violations found, 2 could not run.
"""

import argparse
import ast
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

SERVICES = ("backend", "llm-server")
TYPING_ALIASES = {
    "List": "list", "Dict": "dict", "Set": "set", "FrozenSet": "frozenset",
    "Tuple": "tuple", "Type": "type", "Optional": "X | None", "Union": "X | Y",
}
VENDOR_PACKAGES = {
    "fastapi", "starlette", "openai", "anthropic", "mlx", "mlx_lm", "mlx_vlm",
    "pydantic_ai", "faiss", "pdfplumber",
}
TYPING_MODULES = {"typing", "typing_extensions"}
FORBIDDEN_APP_IMPORTS = {
    "services": ("app.infrastructure", "app.api", "app.container"),
    "infrastructure": ("app.services", "app.api", "app.container"),
    "api": ("app.infrastructure",),
}
HUNK = re.compile(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@")


@dataclass(frozen=True)
class Violation:
    path: str
    line: int
    rule: str
    message: str


@dataclass
class Change:
    """What a change did to one file. ``lines`` is None when the whole file is new."""

    lines: set[int] | None
    old_path: str | None = None

    def covers(self, violation: Violation) -> bool:
        if self.lines is None or violation.rule == "syntax" or violation.line in self.lines:
            return True
        # Moving a file to another layer makes imports it already had wrong.
        return violation.rule == "layer" and self.old_path is not None and (
            Path(self.old_path).parts[:3] != Path(violation.path).parts[:3]
        )


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), "-c", "core.quotePath=false", *args],
        capture_output=True, text=True, check=False,
    )
    if result.returncode != 0:
        print(f"git {' '.join(args)} failed: {result.stderr.strip()}", file=sys.stderr)
        sys.exit(2)
    return result.stdout


def is_checked(path: str) -> bool:
    parts = Path(path).parts
    if len(parts) < 3 or parts[0] not in SERVICES or parts[1] != "app":
        return False
    name = parts[-1]
    return (
        name.endswith(".py")
        and not name.startswith("test_")
        and name != "conftest.py"
        and "unit_test" not in parts
    )


def changes_since(root: Path, merge_base: str, services: list[str]) -> dict[str, Change]:
    changes: dict[str, Change] = {}
    old_path: str | None = None
    current: Change | None = None
    diff = git(root, "diff", "-U0", "-M", "--no-color", "--no-ext-diff", "--diff-filter=d",
               "--src-prefix=a/", "--dst-prefix=b/", merge_base, "--", *services)
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            old_path, current = None, None
        elif current is None and line.startswith("rename from "):
            old_path = line.removeprefix("rename from ")
        elif current is None and line.startswith("rename to "):
            changes[line.removeprefix("rename to ")] = Change(set(), old_path)
        elif current is None and line.startswith("--- a/"):
            old_path = line.removeprefix("--- a/").rstrip("\t")
        elif current is None and line.startswith("+++ b/"):
            current = Change(set(), old_path)
            changes[line.removeprefix("+++ b/").rstrip("\t")] = current
        elif current is not None and current.lines is not None and (hunk := HUNK.match(line)):
            first, count = int(hunk[1]), int(hunk[2] or 1)
            current.lines.update(range(first, first + count))
    for path in git(root, "ls-files", "--others", "--exclude-standard", "--", *services).splitlines():
        changes[path] = Change(None)
    return changes


def public_classes(source: str) -> list[ast.ClassDef]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    return [n for n in tree.body if isinstance(n, ast.ClassDef) and not n.name.startswith("_")]


def imported_modules(node: ast.stmt, path: str) -> list[str]:
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if isinstance(node, ast.ImportFrom):
        module = node.module or ""
        if node.level:
            package = Path(path).parts[1:-1]
            anchor = package[: len(package) - (node.level - 1)]
            module = ".".join([*anchor, module]).rstrip(".")
        # "from app import services" names the layer in the alias, not in the module.
        return [f"app.{alias.name}" for alias in node.names] if module == "app" else [module]
    return []


def quoted_annotations(tree: ast.Module) -> list[tuple[int, ast.expr]]:
    """Parse annotations written entirely as strings, such as ``def f(x: "Any")``."""
    parsed: list[tuple[int, ast.expr]] = []
    for node in ast.walk(tree):
        annotation = node.returns if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) else (
            node.annotation if isinstance(node, (ast.arg, ast.AnnAssign)) else None
        )
        if isinstance(annotation, ast.Constant) and isinstance(annotation.value, str):
            try:
                parsed.append((annotation.lineno, ast.parse(annotation.value, mode="eval").body))
            except SyntaxError:
                continue
    return parsed


def typing_names_used(tree: ast.Module) -> list[tuple[int, str]]:
    """List every use of a name from ``typing``, under its original name, with its line."""
    modules: set[str] = set()
    names: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules |= {a.asname or a.name for a in node.names if a.name in TYPING_MODULES}
        elif isinstance(node, ast.ImportFrom) and node.module in TYPING_MODULES:
            names |= {a.asname or a.name: a.name for a in node.names}

    def original(node: ast.AST) -> str | None:
        if isinstance(node, ast.Name):
            return names.get(node.id)
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in modules:
            return node.attr
        return None

    used = [(n.lineno, name) for n in ast.walk(tree) if isinstance(n, ast.expr) and (name := original(n))]
    for line, annotation in quoted_annotations(tree):
        used += [(line, name) for n in ast.walk(annotation) if (name := original(n))]
    return used


def within(module: str, prefix: str) -> bool:
    return module == prefix or module.startswith(prefix + ".")


def layer_problem(layer: str, module: str) -> str | None:
    top = module.split(".")[0]
    if layer == "domain":
        if top in sys.stdlib_module_names or top == "pydantic" or within(module, "app.domain"):
            return None
        return f"domain must stay isolated but imports '{module}'"
    if any(within(module, prefix) for prefix in FORBIDDEN_APP_IMPORTS.get(layer, ())):
        return f"{layer} must not import '{module}'; depend on a domain Protocol and wire it in container.py"
    if layer == "services" and top in VENDOR_PACKAGES:
        return f"services must not import vendor package '{top}'; put it behind a domain Protocol"
    return None


def check_source(path: str, source: str, known_classes: set[str]) -> list[Violation]:
    found: list[Violation] = []

    def report(line: int, rule: str, message: str) -> None:
        found.append(Violation(path, line, rule, message))

    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [Violation(path, exc.lineno or 1, "syntax", exc.msg)]

    layer = Path(path).parts[2]
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for module in imported_modules(node, path):
                if problem := layer_problem(layer, module):
                    report(node.lineno, "layer", problem)
        if isinstance(node, ast.ClassDef) and len(node.bases) > 1:
            bases = [ast.unparse(base) for base in node.bases]
            hint = "use enum.StrEnum" if bases == ["str", "Enum"] else "use composition"
            report(node.lineno, "single-inheritance", f"{node.name} has {len(bases)} base classes; {hint}")

    for line, name in typing_names_used(tree):
        if name == "Any":
            report(line, "no-any",
                   "use an exact type (pydantic.JsonValue for arbitrary JSON, a Protocol or TypeVar otherwise)")
        elif name in TYPING_ALIASES:
            report(line, "builtin-types", f"use {TYPING_ALIASES[name]} instead of typing.{name}")

    # An exception hierarchy is one responsibility, so exceptions.py may hold several classes.
    public = public_classes(source)
    if len(public) > 1 and Path(path).name != "exceptions.py":
        # Blame the classes this change added. In a new file, the first one is the rightful owner.
        owner = next((c for c in public if c.name in known_classes), public[0])
        for extra in public:
            if extra is not owner and extra.name not in known_classes:
                report(extra.lineno, "one-public-class",
                       f"{extra.name} shares the file with {owner.name}; move it or prefix it with '_'")
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default="main", help="ref the change is compared with (default: main)")
    parser.add_argument("--all", action="store_true", help="audit every tracked file, not just added lines")
    parser.add_argument("services", nargs="*", help=f"limit to these services (default: {' '.join(SERVICES)})")
    args = parser.parse_args()
    services = args.services or list(SERVICES)
    if unknown := set(services) - set(SERVICES):
        parser.error(f"unknown service: {', '.join(sorted(unknown))}")

    root = Path(git(Path(__file__).resolve().parent, "rev-parse", "--show-toplevel").strip())
    merge_base = ""
    if args.all:
        changes = {path: Change(None) for path in git(root, "ls-files", "--", *services).splitlines()}
    else:
        merge_base = git(root, "merge-base", "HEAD", args.base).strip()
        changes = changes_since(root, merge_base, services)

    files = sorted(p for p in changes if is_checked(p) and (root / p).is_file())
    violations: set[Violation] = set()
    for path in files:
        change = changes[path]
        known: set[str] = set()
        if change.old_path:
            known = {c.name for c in public_classes(git(root, "show", f"{merge_base}:{change.old_path}"))}
        source = (root / path).read_text(encoding="utf-8")
        violations.update(v for v in check_source(path, source, known) if change.covers(v))

    for v in sorted(violations, key=lambda v: (v.path, v.line, v.rule)):
        print(f"{v.path}:{v.line}: [{v.rule}] {v.message}")
    print(f"conventions: {len(violations)} violation(s) in {len(files)} file(s) checked")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
