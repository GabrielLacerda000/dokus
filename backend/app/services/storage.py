import uuid
from pathlib import Path


class FileStorage:
    """Stores uploads on local disk under server-generated names.

    Callers keep only the file name; it is resolved against the current storage root.
    """

    def __init__(self, root: Path) -> None:
        self._directory = root / "uploads"

    def save(self, document_id: uuid.UUID, extension: str, data: bytes) -> str:
        self._directory.mkdir(parents=True, exist_ok=True)
        name = f"{document_id}.{extension}"
        (self._directory / name).write_bytes(data)
        return name

    def read(self, name: str) -> bytes:
        return (self._directory / name).read_bytes()

    def delete(self, name: str) -> None:
        (self._directory / name).unlink(missing_ok=True)
