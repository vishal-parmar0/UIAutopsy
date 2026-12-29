"""Validated image and code-file upload helpers (no disk persistence)."""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from app.config import (
    ALLOWED_CODE_EXTENSIONS,
    ALLOWED_IMAGE_FORMATS,
    MAX_CODE_FILE_BYTES,
    MAX_CODE_FILES,
    MAX_DESIGN_IMAGES,
    MAX_DESIGN_TOTAL_BYTES,
    MAX_IMAGE_BYTES,
)
from app.errors import ApiErrorException
from app.security import sanitize_filename


@dataclass(frozen=True)
class ValidatedImage:
    filename: str
    format: str
    width: int
    height: int
    data: bytes


@dataclass(frozen=True)
class ValidatedCodeFile:
    filename: str
    content: str


def validate_image_upload(
    data: bytes,
    filename: str | None,
    *,
    max_bytes: int = MAX_IMAGE_BYTES,
) -> ValidatedImage:
    """Verify upload byte size and actual PNG/JPEG integrity via Pillow."""
    safe_name = sanitize_filename(filename)
    if not data:
        raise ApiErrorException(400, "bad_input", f"Uploaded image {safe_name!r} is empty.")
    if len(data) > max_bytes:
        limit_mb = max_bytes // (1024 * 1024)
        raise ApiErrorException(
            413,
            "file_too_large",
            f"Image {safe_name!r} exceeds the {limit_mb} MB limit.",
        )

    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt = (img.format or "").upper()
            width, height = img.size
            img.verify()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ApiErrorException(
            422,
            "invalid_data",
            f"Image {safe_name!r} is corrupted or not a valid PNG/JPEG file.",
        ) from exc

    if fmt not in ALLOWED_IMAGE_FORMATS:
        raise ApiErrorException(
            422,
            "invalid_data",
            f"Image {safe_name!r} must be PNG or JPEG (got {fmt or 'unknown'}).",
        )

    return ValidatedImage(
        filename=safe_name,
        format=fmt,
        width=width,
        height=height,
        data=data,
    )


def validate_design_images(
    files: list[tuple[str | None, bytes]],
    *,
    max_count: int = MAX_DESIGN_IMAGES,
    max_each_bytes: int = MAX_IMAGE_BYTES,
    max_total_bytes: int = MAX_DESIGN_TOTAL_BYTES,
) -> list[ValidatedImage]:
    """Validate 1-5 design reference PNG/JPEG images and combined size cap."""
    if not files:
        raise ApiErrorException(
            400,
            "bad_input",
            "At least one design reference image (PNG or JPEG) is required.",
        )
    if len(files) > max_count:
        raise ApiErrorException(
            422,
            "invalid_data",
            f"At most {max_count} design reference images are allowed.",
        )

    total_bytes = sum(len(data) for _, data in files)
    if total_bytes > max_total_bytes:
        limit_mb = max_total_bytes // (1024 * 1024)
        raise ApiErrorException(
            413,
            "file_too_large",
            f"Combined design images exceed the {limit_mb} MB limit.",
        )

    return [
        validate_image_upload(data, name, max_bytes=max_each_bytes)
        for name, data in files
    ]


def validate_code_files(
    files: list[tuple[str | None, bytes]],
    *,
    max_count: int = MAX_CODE_FILES,
    max_each_bytes: int = MAX_CODE_FILE_BYTES,
) -> list[ValidatedCodeFile]:
    """Validate optional source code attachments by count, size, extension, and UTF-8."""
    if len(files) > max_count:
        raise ApiErrorException(
            422,
            "invalid_data",
            f"At most {max_count} code files are allowed.",
        )

    validated: list[ValidatedCodeFile] = []
    for raw_name, data in files:
        safe_name = sanitize_filename(raw_name)
        ext = Path(safe_name).suffix.lower()
        if ext not in ALLOWED_CODE_EXTENSIONS:
            raise ApiErrorException(
                422,
                "invalid_data",
                f"Code file {safe_name!r} uses unsupported extension {ext or '(none)'}.",
            )
        if len(data) > max_each_bytes:
            limit_kb = max_each_bytes // 1024
            raise ApiErrorException(
                413,
                "file_too_large",
                f"Code file {safe_name!r} exceeds the {limit_kb} KB limit.",
            )
        try:
            content = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ApiErrorException(
                422,
                "invalid_data",
                f"Code file {safe_name!r} must be valid UTF-8 text.",
            ) from exc
        validated.append(ValidatedCodeFile(filename=safe_name, content=content))

    return validated
