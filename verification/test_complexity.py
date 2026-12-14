"""Regression tests for the active-Python cyclomatic-complexity guard."""

from __future__ import annotations

import ast
import pathlib
import tempfile

from complexity import CEILING, _ComplexityVisitor, format_report, scan

ROOT = pathlib.Path(__file__).resolve().parent.parent


def metric(source: str, name: str) -> int:
    tree = ast.parse(source)
    function = next(node for node in ast.walk(tree)
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and node.name == name)
    visitor = _ComplexityVisitor(function)
    visitor.visit(function)
    return visitor.score


def nested_ifs(name: str, count: int) -> str:
    return f"def {name}(x):\n" + "".join(
        f"{'    ' * (index + 1)}if x:\n" for index in range(count)
    ) + f"{'    ' * (count + 1)}pass\n"


def check(label: str, condition: bool) -> None:
    if not condition:
        raise AssertionError(label)
    print(f"[ok ] {label}")


def main() -> int:
    fixture = """
def outer(value, rows):
    def inner(flag):
        if flag:
            return 1
        return 0
    assert value
    if value and (value > 1 or value < -1):
        result = [row for row in rows if row]
    else:
        result = (row for row in rows)
    for row in result:
        while row:
            break
    try:
        match value:
            case 0:
                pass
            case _:
                raise ValueError
    except ValueError:
        return lambda x: x or value
    return result

"""
    # 12 with every branch form counted once; folding in `inner` or the lambda would raise it
    check("all AST branch forms are counted, nested functions and lambdas apart", metric(fixture, "outer") == 12)
    check("nested function score is independent", metric(fixture, "inner") == 2)
    check("the ceiling is ten", CEILING == 10)

    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        (root / "scripts").mkdir()
        (root / "verification").mkdir()
        (root / "verification" / "archive").mkdir()
        (root / "verification" / "passes").mkdir()
        (root / "verification" / "evidence").mkdir()
        (root / "verification" / "photo_inbox" / "docker").mkdir(parents=True)
        (root / "verification" / "photo_inbox" / "docker" / "smoke.py").write_text(
            nested_ifs("inbox", 10), encoding="utf-8", newline="\n"
        )
        (root / "verification" / "photo_inbox" / "test_inbox.py").write_text(
            nested_ifs("test_inbox", 20), encoding="utf-8", newline="\n"
        )
        (root / "verification" / "evidence" / "tool.py").write_text(
            nested_ifs("retained", 20), encoding="utf-8", newline="\n"
        )
        (root / "scripts" / "active.py").write_text(
            nested_ifs("eleven", 10), encoding="utf-8", newline="\n"
        )
        (root / "verification" / "test_excluded.py").write_text(
            nested_ifs("test_bad", 20), encoding="utf-8", newline="\n"
        )
        (root / "verification" / "archive" / "old.py").write_text(
            nested_ifs("old", 20), encoding="utf-8", newline="\n"
        )
        (root / "verification" / "passes" / "old.py").write_text(
            nested_ifs("old", 20), encoding="utf-8", newline="\n"
        )

        (root / "verification" / "helper.py").write_text(
            nested_ifs("ten", 9), encoding="utf-8", newline="\n"
        )
        metrics, failures = scan(root)
        check("active scripts, verification modules and inbox code are measured",
              [(value.key, value.complexity) for value in metrics] == [
                  ("scripts/active.py::eleven", 11),
                  ("verification/helper.py::ten", 10),
                  ("verification/photo_inbox/docker/smoke.py::inbox", 11),
              ])
        check("CC 10 passes and CC 11 fails, including in the inbox",
              failures == ["scripts/active.py::eleven CC 11 exceeds 10",
                           "verification/photo_inbox/docker/smoke.py::inbox CC 11 exceeds 10"])

    metrics, failures = scan(ROOT)
    for line in format_report(metrics, failures):
        print(line)
    check("active functions meet the complexity ceiling", not failures)
    print("complexity guard fixtures passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
