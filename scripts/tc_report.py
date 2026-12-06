"""Build the test-case execution record from a JUnit file (SE431 M3).

Every designed test case (TC-BB-xx, TC-WB-xx) is named in a test's parameter id,
its function name or its docstring. This script finds each id in the source,
looks up the matching results in junit.xml and writes one CSV row per id.

    pytest --junitxml=junit.xml
    python scripts/tc_report.py junit.xml docs/qa/test-execution/tc-execution.csv
"""

from __future__ import annotations

import ast
import csv
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

TC = re.compile(r"TC-(BB|WB)-(\d+)([ab]?)(?:\s*(?:to|-)\s*(\d+))?|tc_(bb|wb)_(\d+)")


def ids_in(text: str) -> set[str]:
    found = set()
    for m in TC.finditer(text):
        if m.group(5):
            found.add(f"TC-{m.group(5).upper()}-{int(m.group(6)):02d}")
            continue
        kind, first, letter, last = m.group(1), int(m.group(2)), m.group(3), m.group(4)
        if letter:
            found.add(f"TC-{kind}-{first:02d}{letter}")
        for i in range(first, int(last or first) + 1):
            if not letter:
                found.add(f"TC-{kind}-{i:02d}")
    return found


def results(junit: Path) -> dict[str, str]:
    out = {}
    for case in ET.parse(junit).iter("testcase"):  # noqa: S314 - our own pytest output
        if case.find("failure") is not None or case.find("error") is not None:
            status = "Fail"
        elif case.find("skipped") is not None:
            status = "Skipped"
        else:
            status = "Pass"
        out[f"{case.get('classname')}::{case.get('name')}"] = status
    return out


def main(junit: Path, out_csv: Path) -> None:
    run = results(junit)
    rows: dict[str, list[tuple[str, str]]] = {}
    # 1. ids in pytest parameter ids appear directly in the JUnit test name
    for name, status in run.items():
        for tc in ids_in(name.split("::", 1)[1]):
            rows.setdefault(tc, []).append((name, status))
    # 2. ids in a test function's name or docstring
    for path in sorted(Path("tests").rglob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        module = ".".join(path.with_suffix("").parts)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test"):
                for tc in ids_in(node.name + " " + (ast.get_docstring(node) or "")):
                    for name, status in run.items():
                        if name == f"{module}::{node.name}" or name.startswith(
                                f"{module}::{node.name}["):
                            rows.setdefault(tc, []).append((name, status))
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["test_case", "tests_run", "result", "automated_tests"])
        for tc in sorted(rows, key=lambda t: (t[3:5], int(re.sub(r"\D", "", t[6:])), t)):
            runs = sorted(set(rows[tc]))
            result = "Pass" if all(s == "Pass" for _, s in runs) else "Fail"
            w.writerow([tc, len(runs), result, "; ".join(n for n, _ in runs)])
    passed = sum(1 for r in rows.values() if all(s == "Pass" for _, s in r))
    print(f"{len(rows)} test cases, {passed} pass")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
