"""Product image upload helpers: validation, resize, persistence."""
from __future__ import annotations

import io
import os
import uuid
from typing import Final

import aiofiles
from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from core.config import get_settings

settings = get_settings()

PRODUCTS_SUBDIR: Final[str] = "products"
OUTPUT_FORMAT: Final[str] = "WEBP"
OUTPUT_EXT: Final[str] = "webp"


def _products_dir() -> str:
    return os.path.join(settings.UPLOAD_PATH, PRODUCTS_SUBDIR)


async def validate_and_process(upload: UploadFile) -> bytes:
    """Read upload, validate type and size, resize if needed, return WebP bytes.

    Raises HTTPException(415) for invalid format and HTTPException(413) for size.
    """
    if upload.content_type not in settings.ALLOWED_IMAGE_MIME:
        raise HTTPException(
            status_code=415,
            detail={
                "message": "Invalid image format. Allowed: JPEG, PNG, WebP.",
                "received": upload.content_type or "unknown",
            },
        )

    raw = await upload.read()
    if len(raw) == 0:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(raw) > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail={
                "message": "Image too large.",
                "max_bytes": settings.MAX_UPLOAD_SIZE,
                "received_bytes": len(raw),
            },
        )

    try:
        img = Image.open(io.BytesIO(raw))
        img.verify()  # signature check
        img = Image.open(io.BytesIO(raw))  # re-open for processing (verify exhausts)
    except (UnidentifiedImageError, OSError):
        raise HTTPException(status_code=415, detail="File is not a valid image")

    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
    else:
        img = img.convert("RGB")

    max_dim = settings.IMAGE_MAX_DIMENSION
    if img.width > max_dim or img.height > max_dim:
        img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

    out = io.BytesIO()
    save_kwargs = {"quality": 85, "method": 6}
    img.save(out, format=OUTPUT_FORMAT, **save_kwargs)
    return out.getvalue()


async def save_image(content: bytes) -> str:
    """Persist bytes to disk under <UPLOAD_PATH>/products/<uuid>.webp.

    Returns the relative path (e.g. "products/<uuid>.webp") to be stored in DB.
    """
    os.makedirs(_products_dir(), exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{OUTPUT_EXT}"
    rel_path = f"{PRODUCTS_SUBDIR}/{filename}"
    abs_path = os.path.join(settings.UPLOAD_PATH, rel_path)

    async with aiofiles.open(abs_path, "wb") as f:
        await f.write(content)

    return rel_path


async def delete_image(rel_path: str | None) -> None:
    """Idempotent removal of an image file."""
    if not rel_path:
        return
    abs_path = os.path.join(settings.UPLOAD_PATH, rel_path)
    try:
        os.remove(abs_path)
    except FileNotFoundError:
        pass


def to_url(rel_path: str | None) -> str | None:
    if not rel_path:
        return None
    return f"{settings.STATIC_URL_PREFIX}/{rel_path}"
