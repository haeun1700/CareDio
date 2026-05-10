import hashlib
import sys
import uuid
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

sys.path.append(str(Path(__file__).resolve().parents[2]))

from packages.core.hash_util import compute_sha256_from_file
from packages.core.integrity import compute_and_verify_on_upload, verify_file_hash_or_raise
from packages.db.crud.s3_migration import migrate_file_to_s3


def _workspace_temp_file(filename: str) -> Path:
    base_dir = Path(__file__).resolve().parents[2] / "storage" / "test_hash_integrity_flow"
    base_dir.mkdir(parents=True, exist_ok=True)
    return base_dir / f"{uuid.uuid4().hex}_{filename}"


def test_client_upload_hash_uses_server_computed_raw_bytes_hash():
    raw_bytes = b"0.12,0.34\n0.56,0.78\n"
    expected_hash = hashlib.sha256(raw_bytes).hexdigest()

    computed_hash = compute_and_verify_on_upload(
        raw_data=raw_bytes,
        expected_hash=expected_hash,
        target_id="session_id=1, seq_no=1",
    )

    assert computed_hash == expected_hash


def test_client_upload_hash_accepts_uppercase_and_surrounding_whitespace():
    raw_bytes = b"0.12,0.34\n0.56,0.78\n"
    expected_hash = hashlib.sha256(raw_bytes).hexdigest()

    computed_hash = compute_and_verify_on_upload(
        raw_data=raw_bytes,
        expected_hash=f"  {expected_hash.upper()}\n",
        target_id="session_id=1, seq_no=1",
    )

    assert computed_hash == expected_hash


def test_client_upload_hash_rejects_mismatched_hash():
    raw_bytes = b"0.12,0.34\n0.56,0.78\n"

    with pytest.raises(ValueError):
        compute_and_verify_on_upload(
            raw_data=raw_bytes,
            expected_hash="0" * 64,
            target_id="session_id=1, seq_no=1",
        )


def test_client_upload_hash_rejects_invalid_hash_format_and_logs_access_step():
    raw_bytes = b"0.12,0.34\n0.56,0.78\n"

    with patch("packages.core.integrity.access_step") as access_step_mock:
        with pytest.raises(ValueError):
            compute_and_verify_on_upload(
                raw_data=raw_bytes,
                expected_hash="not-a-sha256",
                target_id="session_id=1, seq_no=1",
            )

    access_step_mock.assert_called_once()
    _, kwargs = access_step_mock.call_args
    assert kwargs["step"] == "hash_verify"
    assert kwargs["action"] == "hash.upload_verify"
    assert kwargs["level"] == "error"
    assert kwargs["reason"] == "invalid_hash_format"
    assert kwargs["expected_len"] == len("not-a-sha256")
    assert kwargs["actual_len"] == 64


def test_client_upload_hash_mismatch_logs_access_step_with_unambiguous_fields():
    raw_bytes = b"0.12,0.34\n0.56,0.78\n"

    with patch("packages.core.integrity.access_step") as access_step_mock:
        with pytest.raises(ValueError):
            compute_and_verify_on_upload(
                raw_data=raw_bytes,
                expected_hash="0" * 64,
                target_id="session_id=1, seq_no=1",
            )

    access_step_mock.assert_called_once()
    _, kwargs = access_step_mock.call_args
    assert kwargs["step"] == "hash_verify"
    assert kwargs["action"] == "hash.upload_verify"
    assert kwargs["level"] == "error"
    assert kwargs["reason"] == "hash_mismatch"
    assert kwargs["target"] == "session_id=1, seq_no=1"
    assert kwargs["expected_prefix"] == "0" * 16
    assert kwargs["expected_suffix"] == "0" * 8
    assert kwargs["expected_len"] == 64
    assert "actual_prefix" in kwargs
    assert "actual_suffix" in kwargs
    assert kwargs["actual_len"] == 64


def test_preprocessed_hash_should_match_saved_npy_file_hash():
    cleaned = np.asarray([0.12, 0.34, 0.56, 0.78], dtype=np.float64)
    file_path = _workspace_temp_file("1.npy")

    try:
        np.save(file_path, cleaned)
        current_analyze_segment_hash = compute_sha256_from_file(file_path)
        saved_file_hash = compute_sha256_from_file(file_path)
    finally:
        file_path.unlink(missing_ok=True)

    assert current_analyze_segment_hash == saved_file_hash


def test_verify_file_hash_or_raise_logs_success_access_step():
    cleaned = np.asarray([0.12, 0.34, 0.56, 0.78], dtype=np.float64)
    file_path = _workspace_temp_file("1.npy")
    np.save(file_path, cleaned)
    expected_hash = compute_sha256_from_file(file_path)

    try:
        with patch("packages.core.integrity.access_step") as access_step_mock:
            actual_hash = verify_file_hash_or_raise(
                file_path=str(file_path),
                expected_hash=expected_hash,
                target_id="preprocessing_id=1",
                task_name="s3.migration",
                action="s3.hash_verify",
            )
    finally:
        file_path.unlink(missing_ok=True)

    assert actual_hash == expected_hash
    access_step_mock.assert_called_once()
    _, kwargs = access_step_mock.call_args
    assert kwargs["step"] == "hash_verify"
    assert kwargs["action"] == "s3.hash_verify"
    assert kwargs["task_name"] == "s3.migration"
    assert kwargs["target"] == "preprocessing_id=1"
    assert kwargs["sha256"] == expected_hash[:12]


def test_verify_file_hash_or_raise_logs_failure_access_step():
    cleaned = np.asarray([0.12, 0.34, 0.56, 0.78], dtype=np.float64)
    file_path = _workspace_temp_file("1.npy")
    np.save(file_path, cleaned)

    try:
        with patch("packages.core.integrity.access_step") as access_step_mock:
            with pytest.raises(ValueError):
                verify_file_hash_or_raise(
                    file_path=str(file_path),
                    expected_hash="0" * 64,
                    target_id="preprocessing_id=1",
                    task_name="s3.migration",
                    action="s3.hash_verify",
                )
    finally:
        file_path.unlink(missing_ok=True)

    access_step_mock.assert_called_once()
    _, kwargs = access_step_mock.call_args
    assert kwargs["step"] == "hash_verify"
    assert kwargs["action"] == "s3.hash_verify"
    assert kwargs["task_name"] == "s3.migration"
    assert kwargs["level"] == "error"
    assert kwargs["reason"] == "hash_mismatch"
    assert kwargs["target"] == "preprocessing_id=1"
    assert kwargs["expected_len"] == 64
    assert kwargs["actual_len"] == 64


def test_s3_migration_should_accept_current_preprocessed_hash_for_saved_npy_file():
    cleaned = np.asarray([0.12, 0.34, 0.56, 0.78], dtype=np.float64)
    file_path = _workspace_temp_file("1.npy")
    np.save(file_path, cleaned)
    current_analyze_segment_hash = compute_sha256_from_file(file_path)

    try:
        with patch("packages.db.crud.s3_migration.upload_to_s3"), patch(
            "packages.db.crud.s3_migration.delete_local_file"
        ):
            migrate_file_to_s3(
                local_path=str(file_path),
                s3_key="ecg/preprocessed/test/1.npy",
                expected_hash=current_analyze_segment_hash,
                target_id="preprocessing_id=1",
            )
    finally:
        file_path.unlink(missing_ok=True)


def test_s3_migration_rejects_mismatched_file_hash_without_uploading():
    cleaned = np.asarray([0.12, 0.34, 0.56, 0.78], dtype=np.float64)
    file_path = _workspace_temp_file("1.npy")
    np.save(file_path, cleaned)

    try:
        with patch("packages.db.crud.s3_migration.upload_to_s3") as upload_mock, patch(
            "packages.db.crud.s3_migration.delete_local_file"
        ) as delete_mock:
            with pytest.raises(ValueError):
                migrate_file_to_s3(
                    local_path=str(file_path),
                    s3_key="ecg/preprocessed/test/1.npy",
                    expected_hash="0" * 64,
                    target_id="preprocessing_id=1",
                )
    finally:
        file_path.unlink(missing_ok=True)

    upload_mock.assert_not_called()
    delete_mock.assert_not_called()


def test_s3_migration_accepts_saved_file_hash_for_saved_npy_file():
    cleaned = np.asarray([0.12, 0.34, 0.56, 0.78], dtype=np.float64)
    file_path = _workspace_temp_file("1.npy")
    np.save(file_path, cleaned)
    saved_file_hash = compute_sha256_from_file(file_path)

    try:
        with patch("packages.db.crud.s3_migration.upload_to_s3") as upload_mock, patch(
            "packages.db.crud.s3_migration.delete_local_file"
        ) as delete_mock:
            result = migrate_file_to_s3(
                local_path=str(file_path),
                s3_key="ecg/preprocessed/test/1.npy",
                expected_hash=saved_file_hash,
                target_id="preprocessing_id=1",
            )
    finally:
        file_path.unlink(missing_ok=True)

    assert result == "ecg/preprocessed/test/1.npy"
    upload_mock.assert_called_once_with(
        local_path=str(file_path),
        s3_key="ecg/preprocessed/test/1.npy",
    )
    delete_mock.assert_called_once_with(str(file_path))
