from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from drawmentor.config import get_settings
from drawmentor.schemas.assessment import ImageReference


class ImageStorageService:
    async def save(self, *, content: bytes, filename: str, mime_type: str) -> ImageReference:
        raise NotImplementedError

    def load_path(self, image_id: str) -> Path:
        raise NotImplementedError


class LocalImageStorageService(ImageStorageService):
    def __init__(self, root: Path | None = None, public_base_url: str | None = None) -> None:
        settings = get_settings()
        self.root = root or settings.image_storage_path
        self.public_base_url = public_base_url or settings.public_storage_base_url
        self.root.mkdir(parents=True, exist_ok=True)

    async def save(self, *, content: bytes, filename: str, mime_type: str) -> ImageReference:
        suffix = Path(filename).suffix or ".bin"
        image_id = f"img_{uuid4().hex}"
        path = self.root / f"{image_id}{suffix}"
        path.write_bytes(content)
        return ImageReference(
            image_id=image_id,
            storage_url=f"{self.public_base_url.rstrip('/')}/{path.name}",
            mime_type=mime_type,
        )

    def load_path(self, image_id: str) -> Path:
        matches = list(self.root.glob(f"{image_id}.*"))
        if not matches:
            raise FileNotFoundError(image_id)
        return matches[0]
