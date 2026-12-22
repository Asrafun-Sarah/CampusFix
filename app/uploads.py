"""Safe image upload validation and UUID-based local storage."""

from pathlib import Path
import uuid
from flask import current_app
from werkzeug.datastructures import FileStorage

ALLOWED_MIME_TYPES = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
}

MAGIC_SIGNATURES = {
    "png": (b"\x89PNG\r\n\x1a\n",),
    "jpg": (b"\xff\xd8\xff",),
    "webp": (b"RIFF",),
}


class UploadError(ValueError):
    """Raised when an uploaded image fails validation."""


def _detect_image_ext(header: bytes) -> str | None:
    if header.startswith(MAGIC_SIGNATURES["png"][0]):
        return "png"
    if header.startswith(MAGIC_SIGNATURES["jpg"][0]):
        return "jpg"
    if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return "webp"
    return None


def save_image_upload(file_obj: FileStorage | None) -> dict | None:
    """Validate and save an uploaded image outside static assets.

    Returns attachment metadata dict or None if no file was supplied.
    """
    if file_obj is None or not file_obj.filename:
        return None

    original_name = Path(file_obj.filename).name.strip()
    if "." not in original_name:
        raise UploadError("Uploaded file must have a valid image extension.")

    ext = original_name.rsplit(".", 1)[1].lower()
    allowed_exts = current_app.config.get("ALLOWED_IMAGE_EXTENSIONS", {"png", "jpg", "jpeg", "webp"})
    if ext not in allowed_exts:
        raise UploadError("Only PNG, JPG, JPEG, and WebP images are allowed.")

    mime_type = (file_obj.mimetype or "").lower()
    if mime_type not in ALLOWED_MIME_TYPES:
        raise UploadError("Invalid image MIME type.")

    stream = file_obj.stream
    stream.seek(0)
    header = stream.read(16)
    detected = _detect_image_ext(header)
    if detected is None:
        raise UploadError("File content does not match a valid PNG, JPEG, or WebP image.")

    stream.seek(0, 2)
    size_bytes = stream.tell()
    max_bytes = current_app.config.get("MAX_CONTENT_LENGTH", 5 * 1024 * 1024)
    if size_bytes <= 0:
        raise UploadError("Uploaded file is empty.")
    if size_bytes > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise UploadError(f"Image must be smaller than {max_mb} MB.")

    stream.seek(0)
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}.{detected}"
    target_path = (upload_dir / stored_name).resolve()
    if upload_dir.resolve() not in target_path.parents:
        raise UploadError("Invalid upload path.")

    file_obj.save(target_path)
    return {
        "original_filename": original_name[:255],
        "stored_filename": stored_name,
        "mime_type": f"image/{'jpeg' if detected == 'jpg' else detected}",
        "file_size_bytes": size_bytes,
    }
