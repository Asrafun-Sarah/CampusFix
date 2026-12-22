"""Validated image uploads with local and S3-compatible storage."""

from io import BytesIO
from pathlib import Path
from functools import lru_cache
import uuid

import boto3
from botocore.config import Config as BotoConfig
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


@lru_cache(maxsize=1)
def _s3_client():
    """Create a reusable S3-compatible client."""
    return boto3.client(
        "s3",
        endpoint_url=current_app.config["AWS_ENDPOINT_URL_S3"],
        region_name=current_app.config["AWS_REGION"],
        aws_access_key_id=current_app.config["AWS_ACCESS_KEY_ID"],
        aws_secret_access_key=current_app.config["AWS_SECRET_ACCESS_KEY"],
        config=BotoConfig(
            s3={"addressing_style": "path"},
            signature_version="s3v4",
        ),
    )


def _storage_backend() -> str:
    backend = current_app.config.get("UPLOAD_STORAGE", "local").lower()
    if backend not in {"local", "s3"}:
        raise RuntimeError(f"Unsupported upload storage backend: {backend}")
    return backend


def save_image_upload(file_obj: FileStorage | None) -> dict | None:
    """Validate and save an uploaded image.

    Returns attachment metadata or None when no file was supplied.
    """
    if file_obj is None or not file_obj.filename:
        return None

    original_name = Path(file_obj.filename).name.strip()

    if "." not in original_name:
        raise UploadError("Uploaded file must have a valid image extension.")

    ext = original_name.rsplit(".", 1)[1].lower()
    allowed_exts = current_app.config.get(
        "ALLOWED_IMAGE_EXTENSIONS", {"png", "jpg", "jpeg", "webp"}
    )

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
        raise UploadError(
            "File content does not match a valid PNG, JPEG, or WebP image."
        )

    stream.seek(0, 2)
    size_bytes = stream.tell()
    max_bytes = current_app.config.get(
        "MAX_CONTENT_LENGTH", 5 * 1024 * 1024
    )

    if size_bytes <= 0:
        raise UploadError("Uploaded file is empty.")

    if size_bytes > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise UploadError(f"Image must be smaller than {max_mb} MB.")

    stored_name = f"{uuid.uuid4().hex}.{detected}"
    final_mime = f"image/{'jpeg' if detected == 'jpg' else detected}"

    stream.seek(0)

    if _storage_backend() == "local":
        upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
        upload_dir.mkdir(parents=True, exist_ok=True)

        target_path = (upload_dir / stored_name).resolve()

        if upload_dir.resolve() not in target_path.parents:
            raise UploadError("Invalid upload path.")

        file_obj.save(target_path)

    else:
        bucket = current_app.config["NEON_STORAGE_BUCKET"]

        if not bucket:
            raise RuntimeError("NEON_STORAGE_BUCKET is not configured.")

        _s3_client().put_object(
            Bucket=bucket,
            Key=stored_name,
            Body=stream,
            ContentType=final_mime,
        )

    return {
        "original_filename": original_name[:255],
        "stored_filename": stored_name,
        "mime_type": final_mime,
        "file_size_bytes": size_bytes,
    }


def read_stored_image(stored_filename: str) -> BytesIO:
    """Read an image from the configured storage backend."""
    # Only UUID-generated basename keys are accepted.
    if not stored_filename or Path(stored_filename).name != stored_filename:
        raise FileNotFoundError("Invalid stored filename.")

    if _storage_backend() == "local":
        upload_dir = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
        target_path = (upload_dir / stored_filename).resolve()

        if upload_dir not in target_path.parents:
            raise FileNotFoundError("Invalid upload path.")

        return BytesIO(target_path.read_bytes())

    bucket = current_app.config["NEON_STORAGE_BUCKET"]

    if not bucket:
        raise RuntimeError("NEON_STORAGE_BUCKET is not configured.")

    response = _s3_client().get_object(
        Bucket=bucket,
        Key=stored_filename,
    )

    return BytesIO(response["Body"].read())
