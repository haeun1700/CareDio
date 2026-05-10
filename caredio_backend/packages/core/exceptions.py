class IntegrityError(Exception):
    """Base error for storage and integrity failures."""


class FileNotFoundIntegrityError(IntegrityError):
    """Raised when a file required for integrity work does not exist."""


class StorageTypeError(IntegrityError):
    """Raised when an unknown storage type is requested."""
