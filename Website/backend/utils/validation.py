"""Upload validation and filename sanitization utilities for FastAPI routes."""

from __future__ import annotations

import io
import json
import re
import zipfile
from pathlib import Path
from typing import FrozenSet

from fastapi import HTTPException, UploadFile


DEFAULT_ALLOWED_EXTENSIONS: FrozenSet[str] = frozenset({".pdf", ".docx"})
DEFAULT_MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB
DEFAULT_MAX_DOCX_UNCOMPRESSED_BYTES = 30 * 1024 * 1024  # 30 MB
DEFAULT_MAX_DOCX_COMPRESSION_RATIO = 100


class UploadValidator:
    """Validates uploaded PDF/DOCX files against extension, size, magic bytes, and ZIP safety rules."""

    def __init__(
        self,
        *,
        allowed_extensions: FrozenSet[str] = DEFAULT_ALLOWED_EXTENSIONS,
        max_docx_uncompressed_bytes: int = DEFAULT_MAX_DOCX_UNCOMPRESSED_BYTES,
        max_docx_compression_ratio: int = DEFAULT_MAX_DOCX_COMPRESSION_RATIO,
    ) -> None:
        self.allowed_extensions = allowed_extensions
        self.max_docx_uncompressed_bytes = max_docx_uncompressed_bytes
        self.max_docx_compression_ratio = max_docx_compression_ratio

    @staticmethod
    def get_extension(filename: str) -> str:
        """Return lowercase file extension including leading dot, or empty string."""
        return "." + filename.split(".")[-1].lower() if "." in filename else ""

    @staticmethod
    def sanitize_filename(filename: str) -> str:
        """Strip directory segments and replace unsafe filename characters."""
        base_name = Path(filename or "").name
        sanitized = re.sub(r"[^A-Za-z0-9._-]", "_", base_name).strip("._")
        return sanitized or "upload"

    def validate_file_magic(self, file_bytes: bytes, extension: str, label: str) -> None:
        """Validate PDF header magic bytes or DOCX archive integrity and Zip-Slip/bomb limits."""
        if extension == ".pdf":
            if not file_bytes.startswith(b"%PDF-"):
                raise HTTPException(
                    status_code=400,
                    detail=f"{label} does not appear to be a valid PDF file (missing %PDF- header).",
                )
            return

        if extension == ".docx":
            compressed_bytes = len(file_bytes)
            try:
                with zipfile.ZipFile(io.BytesIO(file_bytes)) as archive:
                    infos = archive.infolist()
                    for info in infos:
                        member_name = info.filename
                        parts = member_name.replace("\\", "/").split("/")
                        if member_name.startswith(("/", "\\")) or ".." in parts:
                            raise HTTPException(
                                status_code=400,
                                detail=f"{label} contains an unsafe archive path.",
                            )

                    total_uncompressed = sum(info.file_size for info in infos)
                    if total_uncompressed > self.max_docx_uncompressed_bytes:
                        limit_mb = self.max_docx_uncompressed_bytes // (1024 * 1024)
                        raise HTTPException(
                            status_code=400,
                            detail=f"{label} uncompressed DOCX content exceeds the {limit_mb} MB safety limit.",
                        )
                    if (total_uncompressed / max(compressed_bytes, 1)) > self.max_docx_compression_ratio:
                        raise HTTPException(
                            status_code=400,
                            detail=f"{label} exceeds the maximum allowed DOCX compression ratio.",
                        )

                    if "word/document.xml" not in {info.filename for info in infos}:
                        raise HTTPException(
                            status_code=400,
                            detail=f"{label} is not a valid DOCX archive (missing word/document.xml).",
                        )
            except zipfile.BadZipFile as exc:
                raise HTTPException(
                    status_code=400,
                    detail=f"{label} does not appear to be a valid DOCX file.",
                ) from exc

    def read_and_validate(
        self,
        upload: UploadFile,
        *,
        label: str,
        invalid_ext_msg: str,
        max_upload_bytes: int = DEFAULT_MAX_UPLOAD_BYTES,
    ) -> tuple[str, bytes]:
        """Sanitize name, check extension/size limits, validate magic bytes, and return ``(filename, bytes)``."""
        filename = self.sanitize_filename(upload.filename or "")
        extension = self.get_extension(filename)
        if extension not in self.allowed_extensions:
            raise HTTPException(status_code=400, detail=invalid_ext_msg)

        file_bytes = upload.file.read(max_upload_bytes + 1)
        if len(file_bytes) > max_upload_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"{label} exceeds the maximum allowed size of 15 MB.",
            )
        if not file_bytes:
            raise HTTPException(status_code=400, detail=f"{label} is empty.")

        self.validate_file_magic(file_bytes, extension, label)
        return filename, file_bytes

    @staticmethod
    def parse_excluded_prerequisites(raw_value: str | None) -> list[str]:
        """Parse comma-separated or JSON array string of user-excluded prerequisite skills."""
        if not raw_value or not raw_value.strip():
            return []
        text = raw_value.strip()
        if text.startswith("["):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, list):
                    return [str(item).strip().lower() for item in parsed if str(item).strip()]
            except json.JSONDecodeError as exc:
                raise HTTPException(
                    status_code=400,
                    detail="excluded_prerequisites must be valid JSON array or comma-separated list.",
                ) from exc
        return [part.strip().lower() for part in text.split(",") if part.strip()]
