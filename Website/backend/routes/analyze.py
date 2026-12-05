"""Multipart resume and job-description analysis endpoint."""

from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ..services.pipeline_service import analyze_resume
from ..utils.validation import (
    DEFAULT_ALLOWED_EXTENSIONS,
    DEFAULT_MAX_UPLOAD_BYTES,
    UploadValidator,
)


router = APIRouter()

ALLOWED_EXTENSIONS = DEFAULT_ALLOWED_EXTENSIONS
MAX_UPLOAD_BYTES = DEFAULT_MAX_UPLOAD_BYTES
MAX_JD_TEXT_CHARS = 100_000

_validator = UploadValidator(allowed_extensions=ALLOWED_EXTENSIONS)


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
    """Validate uploaded documents and execute SkillForge resume analysis."""
    filename, file_bytes = _validator.read_and_validate(
        file,
        label="Uploaded resume",
        invalid_ext_msg="Only PDF and DOCX files are allowed.",
        max_upload_bytes=MAX_UPLOAD_BYTES,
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
        jd_filename, jd_file_bytes = _validator.read_and_validate(
            job_description,
            label="Uploaded job description",
            invalid_ext_msg="Job description must be PDF or DOCX.",
            max_upload_bytes=MAX_UPLOAD_BYTES,
        )

    try:
        return analyze_resume(
            filename=filename,
            file_bytes=file_bytes,
            jd_filename=jd_filename,
            jd_file_bytes=jd_file_bytes,
            jd_text=cleaned_jd_text or None,
            infer_prerequisites=infer_prerequisites,
            excluded_prerequisites=_validator.parse_excluded_prerequisites(excluded_prerequisites),
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
