"""The checkers must not be able to pass silently.

A check whose arguments are the wrong way round can never fail: the message
string lands in the condition slot, and a non-empty string is always true.
Sixteen checks in the package checker were written that way and had never
run; they were repaired on 14 December 2026, and the gate carried three of
the same shape. These tests read both checker scripts and refuse any call
that puts a message where the condition belongs, so the mistake cannot come
back unnoticed.
"""

from __future__ import annotations

import ast
from pathlib import Path

PACKAGE_CHECKER = Path("scripts/check_plco_cdas_package.py")
GATE = Path("scripts/verify_report_consistency.py")


def _is_string(node: ast.expr) -> bool:
    return isinstance(node, ast.JoinedStr) or (
        isinstance(node, ast.Constant) and isinstance(node.value, str)
    )


def _is_boolean(node: ast.expr) -> bool:
    return isinstance(node, ast.Compare | ast.BoolOp | ast.UnaryOp) or (
        isinstance(node, ast.Constant) and isinstance(node.value, bool)
    )


def _calls(path: Path, name: str) -> list[ast.Call]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == name
        and len(node.args) >= 2
    ]


def _signature(path: Path, name: str) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return [argument.arg for argument in node.args.args]
    raise AssertionError(f"{path} does not define {name}")


def test_the_checkers_keep_the_signatures_the_guard_reads() -> None:
    assert _signature(PACKAGE_CHECKER, "check")[:2] == ["condition", "message"]
    assert _signature(GATE, "chk")[:2] == ["name", "condition"]


def test_the_package_checker_takes_the_condition_first() -> None:
    """`check(condition, message)`: a string in the first slot can never fail."""
    offenders = [
        (call.lineno, ast.unparse(call.args[0]))
        for call in _calls(PACKAGE_CHECKER, "check")
        if _is_string(call.args[0])
    ]
    assert not offenders, offenders


def test_the_gate_takes_the_name_first_and_the_condition_second() -> None:
    """`chk(name, condition, detail="")`: neither slot may hold the other's."""
    offenders = [
        (call.lineno, ast.unparse(call))
        for call in _calls(GATE, "chk")
        if _is_boolean(call.args[0]) or _is_string(call.args[1])
    ]
    assert not offenders, offenders


def test_the_guard_is_not_passing_because_the_checks_went_away() -> None:
    """A guard that passes because the calls were deleted is no guard."""
    assert len(_calls(PACKAGE_CHECKER, "check")) >= 50
    assert len(_calls(GATE, "chk")) >= 600
