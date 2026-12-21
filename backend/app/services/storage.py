import uuid
from pathlib import Path


class FileStorage:
    """Stores uploads on local disk under server-generated names."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def save(self, document_id: uuid.UUID, extension: str, data: bytes) -> Path:
        directory = self._root / "uploads"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{document_id}.{extension}"
        path.write_bytes(data)
        return path
