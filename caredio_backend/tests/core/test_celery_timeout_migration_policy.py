import ast
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _literal_set_from_assign(path: Path, name: str) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == name for target in node.targets):
            return set(ast.literal_eval(node.value))
    raise AssertionError(f"{name} not found in {path}")


def test_s3_retry_does_not_target_live_timeout_statuses():
    retry_statuses = _literal_set_from_assign(PROJECT_ROOT / "worker" / "tasks" / "retry_s3_migration.py", "MIGRATION_RECOVERY_STATUSES")
    stuck_statuses = _literal_set_from_assign(PROJECT_ROOT / "worker" / "tasks" / "auto_recovery.py", "STUCK_STATUSES")

    assert "TIMEOUT" not in retry_statuses
    assert "TIMEOUT_PROCESSING" not in retry_statuses
    assert "TIMEOUT" not in stuck_statuses
    assert "TIMEOUT_PROCESSING" not in stuck_statuses
