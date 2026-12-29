"""Security checks and sanitization helpers for untrusted resume uploads."""

from __future__ import annotations

import hashlib
import io
import re
import zipfile
from pathlib import Path, PurePosixPath

from resume_screener.config import AppSettings, get_settings
from resume_screener.exceptions import FileValidationError
from resume_screener.models import SourceFormat

ALLOWED_EXTENSIONS: dict[str, SourceFormat] = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".txt": "txt",
    ".md": "md",
}

PDF_MAGIC = b"%PDF-"
ZIP_MAGIC = b"PK\x03\x04"

_UNSAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(filename: str) -> str:
    """Return a safe display/storage basename stripped of path components and control chars."""
    if "\x00" in filename:
        raise FileValidationError("Filename contains null byte.")
    normalized = filename.replace("\\", "/")
    parts = [part for part in normalized.split("/") if part not in ("", ".")]
    if not parts:
        raise FileValidationError("Filename must not be empty.")
    if ".." in parts:
        raise FileValidationError("Path traversal sequence detected in filename.")
    basename = parts[-1]
    cleaned = _UNSAFE_FILENAME_RE.sub("_", basename).strip("._")
    if not cleaned:
        raise FileValidationError("Filename contains no valid characters.")
    if "." not in cleaned and Path(basename).suffix:
        cleaned = f"document{Path(basename).suffix.lower()}"
    return cleaned[:120]


def validate_safe_file_path(file_path: Path, allowed_root: Path) -> Path:
    """Verify a local path resolves inside an allowed root directory."""
    resolved_root = allowed_root.resolve()
    resolved_file = file_path.resolve()
    if not resolved_file.is_relative_to(resolved_root):
        raise FileValidationError(
            f"Access denied: '{file_path.name}' resolves outside allowed directory."
        )
    if not resolved_file.is_file():
        raise FileValidationError(f"File not found: '{file_path.name}'.")
    return resolved_file


def sha256_hex(content: bytes) -> str:
    """Compute a stable SHA-256 hex digest for deduplication and warehouse keys."""
    return hashlib.sha256(content).hexdigest()


def detect_and_validate_file(
    filename: str,
    content: bytes,
    settings: AppSettings | None = None,
) -> tuple[str, SourceFormat]:
    """Validate extension, byte size, and magic header of an uploaded file.

    Args:
        filename: Original uploaded filename.
        content: Raw file bytes.
        settings: Optional application settings override.

    Returns:
        Tuple of ``(safe_filename, source_format)``.

    Raises:
        FileValidationError: If extension, size, or content signature is invalid.
    """
    cfg = settings or get_settings()
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()

    if ext not in ALLOWED_EXTENSIONS:
        allowed_list = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise FileValidationError(
            f"Unsupported file type '{ext or 'none'}'. Allowed: {allowed_list}."
        )

    if not content:
        raise FileValidationError(f"File '{safe_name}' is empty.")

    if len(content) > cfg.max_file_size_bytes:
        raise FileValidationError(
            f"File '{safe_name}' exceeds maximum allowed size of {cfg.max_file_size_mb} MB."
        )

    source_format = ALLOWED_EXTENSIONS[ext]
    if source_format == "pdf" and not content.lstrip()[:16].startswith(PDF_MAGIC):
        raise FileValidationError(f"File '{safe_name}' is not a valid PDF document.")
    if source_format == "docx":
        validate_docx_archive(content, safe_name, cfg)
    if source_format in ("txt", "md") and b"\x00" in content[:4096]:
        raise FileValidationError(
            f"Text file '{safe_name}' appears to contain binary data (null bytes)."
        )

    return safe_name, source_format


def validate_docx_archive(content: bytes, safe_name: str, settings: AppSettings) -> None:
    """Inspect a DOCX ZIP archive for zip bombs and path-traversal entries."""
    if not content.startswith(ZIP_MAGIC):
        raise FileValidationError(f"File '{safe_name}' is not a valid DOCX archive.")

    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            infos = archive.infolist()
            if len(infos) > settings.max_docx_entries:
                raise FileValidationError(
                    f"DOCX '{safe_name}' has too many archive entries ({len(infos)})."
                )

            total_uncompressed = 0
            total_compressed = max(len(content), 1)
            names: set[str] = set()

            for info in infos:
                member_name = info.filename.replace("\\", "/")
                names.add(member_name)
                pure_path = PurePosixPath(member_name)
                if pure_path.is_absolute() or ".." in pure_path.parts:
                    raise FileValidationError(
                        f"DOCX '{safe_name}' contains unsafe path entry '{member_name}'."
                    )
                if info.file_size < 0:
                    raise FileValidationError(f"DOCX '{safe_name}' contains invalid entry size.")
                total_uncompressed += info.file_size
                if total_uncompressed > settings.max_docx_uncompressed_bytes:
                    raise FileValidationError(
                        f"DOCX '{safe_name}' exceeds uncompressed size limit "
                        f"({settings.max_docx_uncompressed_mb} MB)."
                    )

            ratio = total_uncompressed / total_compressed
            if ratio > settings.max_docx_compression_ratio:
                raise FileValidationError(
                    f"DOCX '{safe_name}' exceeds safe compression ratio ({ratio:.1f}x)."
                )

            if "word/document.xml" not in names:
                raise FileValidationError(
                    f"DOCX '{safe_name}' is missing required 'word/document.xml' content."
                )
    except zipfile.BadZipFile as exc:
        raise FileValidationError(f"DOCX '{safe_name}' is corrupted or unreadable.") from exc
