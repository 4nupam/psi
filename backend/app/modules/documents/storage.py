"""Private tenant-scoped file storage abstraction and local disk backend."""

from pathlib import Path
from typing import Protocol
from uuid import UUID


class FileStorage(Protocol):
    """Storage interface allowing local disk or cloud object storage."""

    def build_key(self, organization_id: UUID, document_id: UUID) -> str: ...
    def save_bytes(self, storage_key: str, data: bytes) -> None: ...
    def read_bytes(self, storage_key: str) -> bytes: ...
    def delete_file(self, storage_key: str) -> None: ...


class LocalFileStorage:
    """Stores private PDFs outside public static paths using UUID-only keys."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir.resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, storage_key: str) -> Path:
        candidate = (self.base_dir / storage_key).resolve()
        if self.base_dir not in candidate.parents and candidate != self.base_dir:
            raise ValueError("Unsafe storage key outside base storage directory.")
        return candidate

    def build_key(self, organization_id: UUID, document_id: UUID) -> str:
        return f"org_{organization_id}/{document_id}.pdf"

    def save_bytes(self, storage_key: str, data: bytes) -> None:
        path = self._resolve_safe_path(storage_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def read_bytes(self, storage_key: str) -> bytes:
        path = self._resolve_safe_path(storage_key)
        return path.read_bytes()

    def delete_file(self, storage_key: str) -> None:
        path = self._resolve_safe_path(storage_key)
        if path.exists():
            path.unlink()
