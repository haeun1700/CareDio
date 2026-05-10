from packages.core.audit.log_helper import access_step
from packages.core.hash_util import (
    compute_sha256_from_bytes,
    compute_sha256_from_file,
    verify_hash_bytes,
)
from packages.core.storage import StorageType, read_file_bytes


def _normalize_hash(value: str) -> str:
    return value.strip().lower()


def _is_sha256_hex(value: str) -> bool:
    return len(value) == 64 and all(char in "0123456789abcdef" for char in value)


def _hash_log_fields(expected_hash: str, actual_hash: str) -> dict:
    expected = _normalize_hash(expected_hash)
    actual = _normalize_hash(actual_hash)
    return {
        "expected_prefix": expected[:16],
        "expected_suffix": expected[-8:],
        "expected_len": len(expected),
        "actual_prefix": actual[:16],
        "actual_suffix": actual[-8:],
        "actual_len": len(actual),
    }


def _hash_mismatch_error(target_id: str, expected_hash: str, actual_hash: str) -> ValueError:
    expected = _normalize_hash(expected_hash)
    actual = _normalize_hash(actual_hash)
    return ValueError(
        f"Hash mismatch for {target_id}: "
        f"expected={expected[:16]}...{expected[-8:]}, "
        f"actual={actual[:16]}...{actual[-8:]}"
    )


def compute_and_verify_on_upload(
    raw_data: bytes,
    expected_hash: str,
    target_id: str = "",
) -> str:
    computed_hash = compute_sha256_from_bytes(raw_data)
    normalized_expected_hash = _normalize_hash(expected_hash)

    if not _is_sha256_hex(normalized_expected_hash):
        access_step(
            "hash_invalid_on_upload",
            step="hash_verify",
            action="hash.upload_verify",
            task_name="integrity.upload_hash_verify",
            level="error",
            target=target_id,
            reason="invalid_hash_format",
            expected_len=len(normalized_expected_hash),
            actual_len=len(computed_hash),
        )
        raise ValueError(f"Invalid SHA-256 hash for {target_id}")

    if computed_hash.lower() != normalized_expected_hash:
        access_step(
            "hash_mismatch_on_upload",
            step="hash_verify",
            action="hash.upload_verify",
            task_name="integrity.upload_hash_verify",
            level="error",
            target=target_id,
            reason="hash_mismatch",
            **_hash_log_fields(normalized_expected_hash, computed_hash),
        )
        raise _hash_mismatch_error(target_id, normalized_expected_hash, computed_hash)

    access_step(
        "hash_verified_on_upload",
        step="hash_verify",
        action="hash.upload_verify",
        task_name="integrity.upload_hash_verify",
        target=target_id,
        sha256=computed_hash[:12],
    )
    return computed_hash


def verify_on_read(
    file_path: str,
    expected_hash: str,
    storage_type: StorageType = "LOCAL",
    target_id: str = "",
) -> bytes:
    file_bytes = read_file_bytes(file_path, storage_type)
    normalized_expected_hash = _normalize_hash(expected_hash)

    if not _is_sha256_hex(normalized_expected_hash):
        actual_hash = compute_sha256_from_bytes(file_bytes)
        access_step(
            "hash_invalid_on_read",
            step="hash_verify",
            action="hash.read_verify",
            task_name="integrity.read_hash_verify",
            level="error",
            target=target_id,
            file_path=file_path,
            storage_type=storage_type,
            reason="invalid_hash_format",
            expected_len=len(normalized_expected_hash),
            actual_len=len(actual_hash),
        )
        raise ValueError(f"Invalid SHA-256 hash for {target_id}")

    if not verify_hash_bytes(normalized_expected_hash, file_bytes):
        actual_hash = compute_sha256_from_bytes(file_bytes)
        access_step(
            "hash_mismatch_on_read",
            step="hash_verify",
            action="hash.read_verify",
            task_name="integrity.read_hash_verify",
            level="error",
            target=target_id,
            file_path=file_path,
            storage_type=storage_type,
            reason="hash_mismatch",
            **_hash_log_fields(normalized_expected_hash, actual_hash),
        )
        raise _hash_mismatch_error(target_id, normalized_expected_hash, actual_hash)

    access_step(
        "hash_verified_on_read",
        step="hash_verify",
        action="hash.read_verify",
        task_name="integrity.read_hash_verify",
        target=target_id,
        file_path=file_path,
        storage_type=storage_type,
    )
    return file_bytes


def verify_file_hash_or_raise(
    file_path: str,
    expected_hash: str,
    target_id: str = "",
    task_name: str = "integrity.file_hash_verify",
    action: str = "hash.verify",
) -> str:
    actual_hash = compute_sha256_from_file(file_path)
    normalized_expected_hash = _normalize_hash(expected_hash)

    if not _is_sha256_hex(normalized_expected_hash):
        access_step(
            "hash_verify_failed",
            step="hash_verify",
            action=action,
            task_name=task_name,
            level="error",
            target=target_id,
            file_path=file_path,
            reason="invalid_hash_format",
            expected_len=len(normalized_expected_hash),
            actual_len=len(actual_hash),
        )
        raise ValueError(f"Invalid SHA-256 hash for {target_id}")

    if actual_hash.lower() != normalized_expected_hash:
        access_step(
            "hash_verify_failed",
            step="hash_verify",
            action=action,
            task_name=task_name,
            level="error",
            target=target_id,
            file_path=file_path,
            reason="hash_mismatch",
            **_hash_log_fields(normalized_expected_hash, actual_hash),
        )
        raise _hash_mismatch_error(target_id, normalized_expected_hash, actual_hash)

    access_step(
        "hash_verify_success",
        step="hash_verify",
        action=action,
        task_name=task_name,
        target=target_id,
        file_path=file_path,
        sha256=actual_hash[:12],
    )
    return actual_hash
