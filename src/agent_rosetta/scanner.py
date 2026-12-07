from __future__ import annotations

import ast
import json
import uuid
from pathlib import Path
from typing import Any

from .core import current_git_sha

ANALYZER_VERSION = "0.1.0"


def dotted(node: ast.AST) -> str | None:
    parts: list[str] = []
    current = node
    while isinstance(current, ast.Attribute):
        parts.append(current.attr)
        current = current.value
    if isinstance(current, ast.Name):
        parts.append(current.id)
        return ".".join(reversed(parts))
    return None


def scan(root: Path) -> dict[str, Any]:
    scan_id = str(uuid.uuid4())
    symbols: list[dict[str, Any]] = []
    imports: list[dict[str, Any]] = []
    calls: list[dict[str, Any]] = []
    interfaces: list[dict[str, Any]] = []

    for path in sorted(root.rglob("*.py")):
        if any(part in {".git", ".venv", "__pycache__", "build", "dist"} for part in path.parts):
            continue
        rel = path.relative_to(root).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
        except (UnicodeDecodeError, SyntaxError) as exc:
            symbols.append({"path": rel, "kind": "file", "status": "unparsed", "reason": str(exc)})
            continue
        symbols.append({"path": rel, "kind": "module", "name": path.stem, "line": 1, "end_line": getattr(tree, "end_lineno", None)})

        class Visitor(ast.NodeVisitor):
            def __init__(self) -> None:
                self.scope: list[str] = []

            def visit_Import(self, node: ast.Import) -> None:
                for alias in node.names:
                    imports.append({"path": rel, "line": node.lineno, "module": alias.name, "kind": "import"})

            def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
                imports.append({"path": rel, "line": node.lineno, "module": "." * node.level + (node.module or ""), "kind": "from_import", "names": [x.name for x in node.names]})

            def visit_ClassDef(self, node: ast.ClassDef) -> None:
                name = ".".join(self.scope + [node.name])
                symbols.append({"path": rel, "kind": "class", "name": name, "line": node.lineno, "end_line": node.end_lineno})
                self.scope.append(node.name)
                self.generic_visit(node)
                self.scope.pop()

            def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
                self.function(node, "method" if self.scope else "function")

            def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
                self.function(node, "async_method" if self.scope else "async_function")

            def function(self, node: ast.FunctionDef | ast.AsyncFunctionDef, kind: str) -> None:
                name = ".".join(self.scope + [node.name])
                symbols.append({"path": rel, "kind": kind, "name": name, "line": node.lineno, "end_line": node.end_lineno})
                args = [{"name": a.arg, "annotation": ast.unparse(a.annotation) if a.annotation else None} for a in node.args.posonlyargs + node.args.args + node.args.kwonlyargs]
                doc = ast.get_docstring(node)
                interfaces.append({
                    "path": rel, "name": name, "kind": kind, "line": node.lineno,
                    "args": args, "returns": ast.unparse(node.returns) if node.returns else None,
                    "decorators": [ast.unparse(x) for x in node.decorator_list],
                    "raised_expressions": sorted({ast.unparse(x.exc) for x in ast.walk(node) if isinstance(x, ast.Raise) and x.exc}),
                    "docstring_first_line": doc.splitlines()[0] if doc else None,
                })
                self.scope.append(node.name)
                self.generic_visit(node)
                self.scope.pop()

            def visit_Call(self, node: ast.Call) -> None:
                target = dotted(node.func)
                calls.append({"path": rel, "line": node.lineno, "target_expression": target, "resolution": "static_expression_only" if target else "unknown_dynamic"})
                self.generic_visit(node)

        Visitor().visit(tree)

    metadata = {"scan_id": scan_id, "git_sha": current_git_sha(root), "analyzer_version": ANALYZER_VERSION}
    return {
        "symbols": {"metadata": metadata, "items": symbols},
        "deps": {"metadata": metadata, "imports": imports, "calls": calls},
        "interfaces": {"metadata": metadata, "items": interfaces},
    }


def write_scan(root: Path) -> list[Path]:
    result = scan(root)
    output = root / ".harness" / "02_generated"
    output.mkdir(parents=True, exist_ok=True)
    paths = []
    for key, filename in (("symbols", "symbols.json"), ("deps", "deps.json"), ("interfaces", "interfaces.json")):
        path = output / filename
        path.write_text(json.dumps(result[key], ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        paths.append(path)
    return paths
