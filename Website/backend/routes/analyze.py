import io
import json
import re
import zipfile
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ..services.pipeline_service import analyze_resume


router = APIRouter()

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB
MAX_JD_TEXT_CHARS = 100_000


def _get_extension(filename: str) -> str:
    return "." + filename.split(".")[-1].lower() if "." in filename else ""


def _sanitize_filename(filename: str) -> str:
    base_name = Path(filename or "").name
    sanitized = re.sub(r"[^A-Za-z0-9._-]", "_", base_name).strip("._")
    return sanitized or "upload"


def _validate_file_magic(file_bytes: bytes, extension: str, label: str) -> None:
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
                if total_uncompressed > 30 * 1024 * 1024:
                    raise HTTPException(
                        status_code=400,
                        detail=f"{label} uncompressed DOCX content exceeds the 30 MB safety limit.",
                    )
                if (total_uncompressed / max(compressed_bytes, 1)) > 100:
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


def _read_and_validate_upload(upload: UploadFile, label: str, invalid_ext_msg: str) -> tuple[str, bytes]:
    filename = _sanitize_filename(upload.filename or "")
    extension = _get_extension(filename)
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=invalid_ext_msg)

    file_bytes = upload.file.read(MAX_UPLOAD_BYTES + 1)
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"{label} exceeds the maximum allowed size of 15 MB.",
        )
    if not file_bytes:
        raise HTTPException(status_code=400, detail=f"{label} is empty.")

    _validate_file_magic(file_bytes, extension, label)
    return filename, file_bytes


def _parse_excluded_prerequisites(raw_value: str | None) -> list[str]:
    if not raw_value or not raw_value.strip():
        return []
    text = raw_value.strip()
    if text.startswith("["):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(item).strip().lower() for item in parsed if str(item).strip()]
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=400, detail="excluded_prerequisites must be valid JSON array or comma-separated list.") from exc
    return [part.strip().lower() for part in text.split(",") if part.strip()]


# A plain `def` so FastAPI runs the (minutes-long, blocking) pipeline in its threadpool instead of
# on the event loop, which would freeze /health and every other request.
@router.post("/analyze")
def analyze(
    file: UploadFile = File(...),
    job_description: UploadFile | None = File(None),
    job_description_text: str | None = Form(None),
    infer_prerequisites: bool = Form(True),
    excluded_prerequisites: str | None = Form(None),
) -> dict:
    filename, file_bytes = _read_and_validate_upload(
        file,
        label="Uploaded resume",
        invalid_ext_msg="Only PDF and DOCX files are allowed.",
    )

    cleaned_jd_text = job_description_text.strip() if job_description_text else ""
    if len(cleaned_jd_text) > MAX_JD_TEXT_CHARS:
        raise HTTPException(
            status_code=413,
            detail=f"Job description text exceeds the maximum allowed length of {MAX_JD_TEXT_CHARS:,} characters.",
        )

    if job_description is not None and cleaned_jd_text:
        raise HTTPException(
            status_code=400,
            detail="Provide either a job description file or job description text, not both.",
        )

    jd_filename: str | None = None
    jd_file_bytes: bytes | None = None
    if job_description is not None:
        jd_filename, jd_file_bytes = _read_and_validate_upload(
            job_description,
            label="Uploaded job description",
            invalid_ext_msg="Job description must be PDF or DOCX.",
        )

    try:
        return analyze_resume(
            filename=filename,
            file_bytes=file_bytes,
            jd_filename=jd_filename,
            jd_file_bytes=jd_file_bytes,
            jd_text=cleaned_jd_text or None,
            infer_prerequisites=infer_prerequisites,
            excluded_prerequisites=_parse_excluded_prerequisites(excluded_prerequisites),
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
