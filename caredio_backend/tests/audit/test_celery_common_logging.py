import ast
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CELERY_LOG_FILES = [
    *sorted((PROJECT_ROOT / "worker" / "tasks").glob("*.py")),
    PROJECT_ROOT / "worker" / "ai" / "main.py",
    PROJECT_ROOT / "packages" / "db" / "crud" / "s3_migration.py",
]


def _parse(path: Path) -> ast.AST:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def test_celery_logging_does_not_use_direct_log_calls():
    offenders = []
    for path in CELERY_LOG_FILES:
        tree = _parse(path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "log" and node.func.attr in {"debug", "info", "warning", "error", "exception"}:
                offenders.append(f"{path.relative_to(PROJECT_ROOT)}:{node.lineno}")

    assert offenders == []


def test_celery_step_calls_are_one_line():
    offenders = []
    for path in CELERY_LOG_FILES:
        tree = _parse(path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "celery_step" and node.end_lineno != node.lineno:
                offenders.append(f"{path.relative_to(PROJECT_ROOT)}:{node.lineno}")

    assert offenders == []
