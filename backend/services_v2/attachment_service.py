"""Safe attachment validation, EXIF metadata stripping, and randomized storage."""

from __future__ import annotations

import io
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image

from backend.core.config import ALLOWED_UPLOAD_EXTENSIONS, ALLOWED_UPLOAD_MIME_TYPES, MAX_UPLOAD_BYTES, UPLOADS_DIR


async def validate_and_store_image(file: UploadFile) -> tuple[str, str, str, int]:
    """Validate uploaded image, strip EXIF/metadata via Pillow, and store under a UUID filename."""
    orig_name = Path(file.filename or "upload.jpg").name
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported file type '{ext}'. Allowed: JPEG, PNG, WEBP.",
        )

    content_type = (file.content_type or "").lower()
    if content_type and content_type not in ALLOWED_UPLOAD_MIME_TYPES:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported MIME type '{content_type}'. Allowed: image/jpeg, image/png, image/webp.",
        )

    raw_bytes = await file.read()
    if len(raw_bytes) == 0:
        raise HTTPException(status_code=422, detail="Uploaded file is empty.")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=422, detail="Uploaded image exceeds the 5 MB limit.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw_bytes)) as clean_img:
            # Strip EXIF metadata by copying pixel data into a clean image and compress moderately
            rgb_img = clean_img.convert("RGB") if clean_img.mode in {"RGBA", "P"} and ext in {".jpg", ".jpeg"} else clean_img
            rgb_img.thumbnail((1600, 1600))
            out_buf = io.BytesIO()
            fmt = "PNG" if ext == ".png" else ("WEBP" if ext == ".webp" else "JPEG")
            save_kwargs = {"optimize": True}
            if fmt in {"JPEG", "WEBP"}:
                save_kwargs["quality"] = 85
            rgb_img.save(out_buf, format=fmt, **save_kwargs)
            clean_bytes = out_buf.getvalue()
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=422, detail="Uploaded file is not a valid image.")

    stored_name = f"{uuid.uuid4().hex}{ext}"
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    target_path = UPLOADS_DIR / stored_name
    target_path.write_bytes(clean_bytes)

    final_mime = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
    return orig_name, stored_name, final_mime, len(clean_bytes)
