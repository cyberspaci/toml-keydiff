#!/usr/bin/env python3
"""Compare TOML documents by flattened key path without exposing values."""
from __future__ import annotations

import argparse
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Change:
    kind: str
    path: str
    before: Any = None
    after: Any = None


def _escape(segment: str) -> str:
    """Escape one key segment using JSON Pointer's reversible escaping."""
    return segment.replace("~", "~0").replace("/", "~1")


def flatten(document: dict[str, Any]) -> dict[str, Any]:
    """Flatten tables to slash-prefixed paths; arrays and scalars stay atomic."""
    flat: dict[str, Any] = {}

    def visit(value: Any, parts: tuple[str, ...]) -> None:
        if isinstance(value, dict) and value:
            for key, child in value.items():
                visit(child, parts + (str(key),))
        elif isinstance(value, dict):
            # Preserve an explicit empty table as a leaf so its presence differs.
            if parts:
                flat["/" + "/".join(_escape(part) for part in parts)] = value
        else:
            flat["/" + "/".join(_escape(part) for part in parts)] = value

    visit(document, ())
    return flat


def _same(left: Any, right: Any) -> bool:
    """Compare TOML values without Python's bool/int equality surprises."""
    if type(left) is not type(right):
        return False
    if isinstance(left, list):
        return len(left) == len(right) and all(_same(x, y) for x, y in zip(left, right))
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_same(left[k], right[k]) for k in left)
    return left == right


def compare(left: dict[str, Any], right: dict[str, Any]) -> list[Change]:
    """Return deterministic added, removed, and changed leaf paths."""
    a, b = flatten(left), flatten(right)
    changes: list[Change] = []
    for path in sorted(a.keys() | b.keys()):
        if path not in a:
            changes.append(Change("ADDED", path, after=b[path]))
        elif path not in b:
            changes.append(Change("REMOVED", path, before=a[path]))
        elif not _same(a[path], b[path]):
            changes.append(Change("CHANGED", path, before=a[path], after=b[path]))
    return changes


def read_document(path: Path) -> dict[str, Any]:
    """Read TOML without including source text in any parse error message."""
    try:
        with path.open("rb") as stream:
            parsed = tomllib.load(stream)
    except OSError as exc:
        raise ValueError(f"cannot read {path}: {exc.strerror or 'I/O error'}") from None
    except tomllib.TOMLDecodeError:
        raise ValueError(f"invalid TOML: {path}") from None
    if not isinstance(parsed, dict):  # defensive; TOML's root is always a table
        raise ValueError(f"invalid TOML root: {path}")
    return parsed


def _display(value: Any) -> str:
    return repr(value)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare TOML key paths; values are hidden unless explicitly requested."
    )
    parser.add_argument("before", type=Path, help="baseline TOML file")
    parser.add_argument("after", type=Path, help="TOML file to compare")
    parser.add_argument(
        "--show-values", action="store_true",
        help="show old/new values in output (may reveal secrets)",
    )
    args = parser.parse_args(argv)
    try:
        changes = compare(read_document(args.before), read_document(args.after))
    except ValueError as exc:
        print(f"toml-keydiff: {exc}", file=sys.stderr)
        return 2

    if not changes:
        print("No differences.")
        return 0
    for change in changes:
        line = f"{change.kind:7} {change.path}"
        if args.show_values:
            old = "<missing>" if change.kind == "ADDED" else _display(change.before)
            new = "<missing>" if change.kind == "REMOVED" else _display(change.after)
            line += f"  {old} -> {new}"
        print(line)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
