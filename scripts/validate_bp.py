#!/usr/bin/env python3
"""Validate Soong Android.bp files using only the Python standard library."""

from __future__ import annotations

import re
import sys
from pathlib import Path

MODULE_HEADER_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*\{")
FIELD_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.+?)\s*,?\s*$", re.MULTILINE)
REQUIRED_FIELDS = ("name", "srcs")


def strip_comments(content: str) -> str:
    """Remove // line comments and /* ... */ block comments outside strings."""
    result: list[str] = []
    i = 0
    n = len(content)
    in_string = False

    while i < n:
        ch = content[i]
        if in_string:
            result.append(ch)
            if ch == "\\" and i + 1 < n:
                result.append(content[i + 1])
                i += 2
                continue
            if ch == '"':
                in_string = False
            i += 1
        else:
            if ch == '"':
                in_string = True
                result.append(ch)
                i += 1
            elif ch == "/" and i + 1 < n and content[i + 1] == "/":
                while i < n and content[i] != "\n":
                    i += 1
            elif ch == "/" and i + 1 < n and content[i + 1] == "*":
                i += 2
                while i + 1 < n and not (content[i] == "*" and content[i + 1] == "/"):
                    if content[i] == "\n":
                        result.append("\n")
                    i += 1
                i += 2
            else:
                result.append(ch)
                i += 1

    return "".join(result)


def check_balanced_delimiters(content: str) -> list[str]:
    """Verify braces and brackets are balanced outside string literals."""
    errors: list[str] = []
    stack: list[tuple[str, int]] = []
    pairs = {"{": "}", "[": "]"}
    closing = {"}": "{", "]": "["}
    in_string = False
    line = 1
    i = 0
    n = len(content)

    while i < n:
        ch = content[i]
        if ch == "\n":
            line += 1

        if in_string:
            if ch == "\\" and i + 1 < n:
                if content[i + 1] == "\n":
                    line += 1
                i += 2
                continue
            if ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
            elif ch in pairs:
                stack.append((ch, line))
            elif ch in closing:
                if not stack:
                    errors.append(f"Line {line}: unexpected closing '{ch}' with no matching '{closing[ch]}'.")
                else:
                    open_ch, open_line = stack.pop()
                    if pairs[open_ch] != ch:
                        errors.append(
                            f"Line {line}: mismatched '{ch}' closing '{open_ch}' opened on line {open_line}."
                        )
        i += 1

    if in_string:
        errors.append("Unterminated string literal.")
    for open_ch, open_line in stack:
        errors.append(f"Line {open_line}: unclosed '{open_ch}'.")

    return errors


def extract_modules(content: str) -> list[tuple[str, int, str]]:
    """Extract top-level module blocks as (module_type, start_line, body)."""
    modules: list[tuple[str, int, str]] = []
    idx = 0
    n = len(content)

    while idx < n:
        match = MODULE_HEADER_RE.search(content, idx)
        if not match:
            break

        module_type = match.group(1)
        brace_start = match.end() - 1
        start_line = content[: match.start()].count("\n") + 1

        depth = 0
        in_string = False
        pos = brace_start
        while pos < n:
            ch = content[pos]
            if in_string:
                if ch == "\\" and pos + 1 < n:
                    pos += 2
                    continue
                if ch == '"':
                    in_string = False
            else:
                if ch == '"':
                    in_string = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        body = content[brace_start + 1 : pos]
                        modules.append((module_type, start_line, body))
                        idx = pos + 1
                        break
            pos += 1
        else:
            break

    return modules


def extract_top_level_fields(body: str) -> dict[str, str]:
    """Parse top-level key: value fields inside a module body."""
    fields: dict[str, str] = {}
    depth = 0
    in_string = False
    i = 0
    n = len(body)
    current_lines: list[str] = []

    while i < n:
        ch = body[i]
        if in_string:
            current_lines.append(ch)
            if ch == "\\" and i + 1 < n:
                current_lines.append(body[i + 1])
                i += 2
                continue
            if ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
                current_lines.append(ch)
            elif ch in "{[":
                depth += 1
                current_lines.append(ch)
            elif ch in "}]":
                depth -= 1
                current_lines.append(ch)
            elif ch == "\n" and depth == 0:
                entry = "".join(current_lines).strip()
                if entry and ":" in entry:
                    key, val = entry.split(":", 1)
                    fields[key.strip()] = val.strip().rstrip(",")
                current_lines = []
            else:
                current_lines.append(ch)
        i += 1

    trailing = "".join(current_lines).strip()
    if trailing and ":" in trailing:
        key, val = trailing.split(":", 1)
        fields[key.strip()] = val.strip().rstrip(",")

    return fields


def validate_bp(bp_path: Path) -> int:
    if not bp_path.is_file():
        print(f"ERROR: Blueprint file not found: {bp_path}", file=sys.stderr)
        return 1

    raw = bp_path.read_text(encoding="utf-8")
    cleaned = strip_comments(raw)

    balance_errors = check_balanced_delimiters(cleaned)
    if balance_errors:
        for err in balance_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    modules = extract_modules(cleaned)
    if not modules:
        print(f"ERROR: No module blocks found in {bp_path}", file=sys.stderr)
        return 1

    errors: list[str] = []
    for index, (module_type, start_line, body) in enumerate(modules, start=1):
        fields = extract_top_level_fields(body)
        for req in REQUIRED_FIELDS:
            if req not in fields:
                errors.append(
                    f"Module #{index} ({module_type} at line {start_line}): missing required field '{req}'."
                )
            elif req == "name" and not re.match(r'^"[^"]+"$', fields["name"]):
                errors.append(
                    f"Module #{index} ({module_type} at line {start_line}): 'name' must be a non-empty quoted string."
                )
            elif req == "srcs" and not (
                fields["srcs"].startswith("[") and fields["srcs"].endswith("]") and '"' in fields["srcs"]
            ):
                errors.append(
                    f"Module #{index} ({module_type} at line {start_line}): 'srcs' must be a non-empty string list."
                )

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(f"OK: {bp_path} is valid ({len(modules)} module(s) verified).")
    return 0


def main(argv: list[str]) -> int:
    target = Path(argv[1]) if len(argv) > 1 else Path("Android.bp")
    return validate_bp(target)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
