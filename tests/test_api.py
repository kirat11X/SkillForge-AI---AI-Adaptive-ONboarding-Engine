from __future__ import annotations

import asyncio
import io
import json
import sys
import zipfile
from pathlib import Path
from typing import Dict, List, Tuple

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
WEBSITE_DIR = REPO_ROOT / "Website"
if str(WEBSITE_DIR) not in sys.path:
    sys.path.insert(0, str(WEBSITE_DIR))

from backend.main import app  # noqa: E402
from backend.routes import analyze as analyze_route  # noqa: E402


async def _call_asgi(
    method: str,
    path: str,
    headers: List[Tuple[bytes, bytes]] | None = None,
    body: bytes = b"",
) -> Tuple[int, Dict[str, str], bytes]:
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": headers or [],
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
    }
    sent = False
    response_status = 500
    response_headers: Dict[str, str] = {}
    response_chunks: List[bytes] = []

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        nonlocal response_status, response_headers
        if message["type"] == "http.response.start":
            response_status = message["status"]
            response_headers = {
                k.decode("latin-1").lower(): v.decode("latin-1")
                for k, v in message.get("headers", [])
            }
        elif message["type"] == "http.response.body":
            response_chunks.append(message.get("body", b""))

    await app(scope, receive, send)
    return response_status, response_headers, b"".join(response_chunks)


def _multipart_body(field_name: str, filename: str, content: bytes, content_type: str) -> Tuple[str, bytes]:
    boundary = "----SkillForgeTestBoundary"
    parts = [
        f"--{boundary}\r\n".encode(),
        f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode(),
        f"Content-Type: {content_type}\r\n\r\n".encode(),
        content,
        f"\r\n--{boundary}--\r\n".encode(),
    ]
    return f"multipart/form-data; boundary={boundary}", b"".join(parts)


def test_health_and_security_headers() -> None:
    status, headers, body = asyncio.run(_call_asgi("GET", "/health"))
    assert status == 200
    assert json.loads(body) == {"status": "ok"}
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert "x-request-id" in headers


def test_rejects_spoofed_pdf_magic_bytes() -> None:
    ctype, body = _multipart_body("file", "evil.pdf", b"#!/bin/sh\necho pwn\n", "application/pdf")
    status, _, resp = asyncio.run(
        _call_asgi(
            "POST",
            "/analyze",
            headers=[
                (b"content-type", ctype.encode()),
                (b"content-length", str(len(body)).encode()),
            ],
            body=body,
        )
    )
    assert status == 400
    assert "valid PDF" in json.loads(resp)["detail"]


def test_rejects_spoofed_docx_magic_bytes() -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("not_word.txt", "hello")
    ctype, body = _multipart_body(
        "file",
        "fake.docx",
        buf.getvalue(),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    status, _, resp = asyncio.run(
        _call_asgi(
            "POST",
            "/analyze",
            headers=[
                (b"content-type", ctype.encode()),
                (b"content-length", str(len(body)).encode()),
            ],
            body=body,
        )
    )
    assert status == 400
    assert "valid DOCX" in json.loads(resp)["detail"]


def _multipart_fields(
    file_field: Tuple[str, str, bytes, str] | None = None,
    text_fields: Dict[str, str] | None = None,
) -> Tuple[str, bytes]:
    boundary = "----SkillForgeTestBoundary"
    parts: List[bytes] = []
    if file_field is not None:
        field_name, filename, content, content_type = file_field
        parts.extend(
            [
                f"--{boundary}\r\n".encode(),
                f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode(),
                f"Content-Type: {content_type}\r\n\r\n".encode(),
                content,
                b"\r\n",
            ]
        )
    for key, val in (text_fields or {}).items():
        parts.extend(
            [
                f"--{boundary}\r\n".encode(),
                f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode(),
                val.encode("utf-8"),
                b"\r\n",
            ]
        )
    parts.append(f"--{boundary}--\r\n".encode())
    return f"multipart/form-data; boundary={boundary}", b"".join(parts)


def test_analyze_success_with_mocked_pipeline(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_analyze_resume(**kwargs):
        return {
            "fileName": kwargs["filename"],
            "jdText": kwargs.get("jd_text"),
            "overview": {"analysisMode": "jd_comparison" if kwargs.get("jd_text") else "resume_only"},
            "skills": {},
            "insights": {},
        }

    monkeypatch.setattr(analyze_route, "analyze_resume", fake_analyze_resume)
    ctype, body = _multipart_fields(
        file_field=("file", "../dir/resume.pdf", b"%PDF-1.4\n%fake\n", "application/pdf"),
        text_fields={"job_description_text": "Required: Python and FastAPI."},
    )
    status, _, resp = asyncio.run(
        _call_asgi(
            "POST",
            "/analyze",
            headers=[
                (b"content-type", ctype.encode()),
                (b"content-length", str(len(body)).encode()),
            ],
            body=body,
        )
    )
    assert status == 200
    payload = json.loads(resp)
    assert payload["fileName"] == "resume.pdf"
    assert payload["jdText"] == "Required: Python and FastAPI."
    assert payload["overview"]["analysisMode"] == "jd_comparison"


def test_analyze_resume_only_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_analyze_resume(**kwargs):
        return {
            "fileName": kwargs["filename"],
            "jdText": kwargs.get("jd_text"),
            "overview": {"analysisMode": "resume_only"},
            "skills": {},
            "insights": {},
        }

    monkeypatch.setattr(analyze_route, "analyze_resume", fake_analyze_resume)
    ctype, body = _multipart_fields(
        file_field=("file", "resume.pdf", b"%PDF-1.4\n%fake\n", "application/pdf"),
    )
    status, _, resp = asyncio.run(
        _call_asgi(
            "POST",
            "/analyze",
            headers=[
                (b"content-type", ctype.encode()),
                (b"content-length", str(len(body)).encode()),
            ],
            body=body,
        )
    )
    assert status == 200
    payload = json.loads(resp)
    assert payload["overview"]["analysisMode"] == "resume_only"


def test_rejects_oversized_upload_and_simultaneous_jd(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(analyze_route, "MAX_UPLOAD_BYTES", 64)
    ctype, body = _multipart_fields(
        file_field=("file", "big.pdf", b"%PDF-1.4\n" + (b"x" * 100), "application/pdf"),
    )
    status, _, _ = asyncio.run(
        _call_asgi(
            "POST",
            "/analyze",
            headers=[
                (b"content-type", ctype.encode()),
                (b"content-length", str(len(body)).encode()),
            ],
            body=body,
        )
    )
    assert status == 413

    monkeypatch.setattr(analyze_route, "MAX_UPLOAD_BYTES", 15 * 1024 * 1024)
    boundary = "----SkillForgeBothJD"
    both_body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="r.pdf"\r\n'
        f"Content-Type: application/pdf\r\n\r\n"
    ).encode() + b"%PDF-1.4\n" + (
        f"\r\n--{boundary}\r\n"
        f'Content-Disposition: form-data; name="job_description"; filename="j.pdf"\r\n'
        f"Content-Type: application/pdf\r\n\r\n"
    ).encode() + b"%PDF-1.4\n" + (
        f"\r\n--{boundary}\r\n"
        f'Content-Disposition: form-data; name="job_description_text"\r\n\r\nSome JD text\r\n'
        f"--{boundary}--\r\n"
    ).encode()
    status2, _, _ = asyncio.run(
        _call_asgi(
            "POST",
            "/analyze",
            headers=[
                (b"content-type", f"multipart/form-data; boundary={boundary}".encode()),
                (b"content-length", str(len(both_body)).encode()),
            ],
            body=both_body,
        )
    )
    assert status2 == 400


def test_live_unmocked_analyze_and_concurrent_requests() -> None:
    from concurrent.futures import ThreadPoolExecutor

    docx_bytes = (REPO_ROOT / "tests" / "corpus" / "resumes" / "mlops_data_engineer.docx").read_bytes()
    pdf_bytes = (REPO_ROOT / "pipeline" / "main_Resume-2.pdf").read_bytes()

    requests_spec = [
        ("mlops_a.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "Required: Python, Docker, Kubernetes, Terraform. 3+ years of experience."),
        ("intern_b.pdf", pdf_bytes, "application/pdf", None),
        ("mlops_c.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document", None),
        ("intern_d.pdf", pdf_bytes, "application/pdf", "Required: Python, Machine Learning, Computer Vision. 1+ years of experience."),
    ]

    def _run_one(spec_item):
        fname, fbytes, ftype, jd_txt = spec_item
        text_fields = {"job_description_text": jd_txt} if jd_txt else None
        ctype, body = _multipart_fields(
            file_field=("file", fname, fbytes, ftype),
            text_fields=text_fields,
        )
        return fname, jd_txt is not None, asyncio.run(
            _call_asgi(
                "POST",
                "/analyze",
                headers=[
                    (b"content-type", ctype.encode()),
                    (b"content-length", str(len(body)).encode()),
                ],
                body=body,
            )
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(_run_one, requests_spec))

    for fname, has_jd, (status, _, resp_bytes) in results:
        assert status == 200, f"{fname} failed with {status}: {resp_bytes[:200]}"
        data = json.loads(resp_bytes)
        assert data["fileName"] == fname
        assert data["overview"]["analysisMode"] == ("jd_comparison" if has_jd else "resume_only")
        assert "aiAdvisorSummary" in data and "summary" in data["aiAdvisorSummary"]
        assert "reasoningTrace" in data and "jdQualification" in data["reasoningTrace"]
        if data.get("insights", {}).get("roadmap"):
            first_rm = data["insights"]["roadmap"][0]
            assert "resourceDetails" in first_rm


def test_advisor_defaults_to_local_even_with_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    from backend.services.gemini_service import generate_gemini_summary

    monkeypatch.setenv("GEMINI_API_KEY", "fake-key-should-not-be-called")
    monkeypatch.delenv("AI_ADVISOR_PROVIDER", raising=False)
    out = generate_gemini_summary(
        target_role="DevOps Engineer",
        best_fit_role="DevOps Engineer",
        best_fit_score=0.75,
        verdict="qualified",
        critical_gaps=[{"name": "kubernetes"}],
        verified_prerequisites=[{"skill": "Docker", "implied_by": "Kubernetes"}],
        roadmap_steps=[{"skill": "kubernetes", "phase": "Phase 1"}],
        candidate_skills=[{"name": "python"}],
    )
    assert out["status"] == "local_mode"
    assert out["source"] == "local_engine"
    assert out["provenance"] == "local_heuristic"
    assert out["aiGenerated"] is False
    assert out["modelUsed"] == "SkillForge Heuristic Engine"
    assert "EU AI Act" in out["advisoryNotice"]
    assert "75.0%" in out["summary"]["bottom_line"]


def test_gemini_advisor_mocked_genai_client_and_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    import types as py_types
    from backend.services.gemini_service import CareerAdvisorBrief, generate_gemini_summary

    captured: dict = {}

    class FakeHttpRetryOptions:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class FakeHttpOptions:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class FakeGenerateContentConfig:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class FakeModels:
        def __init__(self, should_fail: bool = False):
            self.should_fail = should_fail

        def generate_content(self, **kwargs):
            captured["generate_kwargs"] = kwargs
            if self.should_fail:
                raise TimeoutError("simulated timeout")
            return py_types.SimpleNamespace(
                parsed=CareerAdvisorBrief(
                    bottom_line="Strong Python base; focus on Kubernetes.",
                    prerequisites_acknowledged="Docker foundations verified.",
                    immediate_focus=["Learn Kubernetes", "Practice Helm", "Deploy demo", "Extra ignored"],
                    interview_tip="Highlight containerization experience.",
                )
            )

    def make_client_cls(should_fail: bool = False):
        class FakeClient:
            def __init__(self, **kwargs):
                captured["client_kwargs"] = kwargs
                self.models = FakeModels(should_fail=should_fail)
        return FakeClient

    fake_types = py_types.SimpleNamespace(
        HttpOptions=FakeHttpOptions,
        HttpRetryOptions=FakeHttpRetryOptions,
        GenerateContentConfig=FakeGenerateContentConfig,
    )
    fake_genai = py_types.SimpleNamespace(Client=make_client_cls(False), types=fake_types)
    fake_google = py_types.SimpleNamespace(genai=fake_genai)

    monkeypatch.setitem(sys.modules, "google", fake_google)
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)
    monkeypatch.setitem(sys.modules, "google.genai.types", fake_types)
    monkeypatch.setenv("AI_ADVISOR_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-secret-key")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)

    res = generate_gemini_summary(
        target_role="Platform Engineer",
        best_fit_role="Backend Engineer",
        best_fit_score=0.8,
        verdict="qualified",
        critical_gaps=[{"name": "kubernetes"}],
        verified_prerequisites=[{"skill": "Docker", "implied_by": "Kubernetes"}],
        roadmap_steps=[{"skill": "kubernetes", "phase": "Phase 1"}],
        candidate_skills=[{"name": "python"}],
    )
    assert res["status"] == "success"
    assert res["provenance"] == "gemini"
    assert res["modelUsed"] == "gemini-3.5-flash-lite"
    assert res["aiGenerated"] is True
    assert "EU AI Act" in res["advisoryNotice"]
    assert len(res["summary"]["immediate_focus"]) == 3
    assert captured["generate_kwargs"]["model"] == "gemini-3.5-flash-lite"
    assert captured["client_kwargs"]["http_options"].kwargs["timeout"] == 15_000
    assert captured["client_kwargs"]["http_options"].kwargs["retry_options"].kwargs["attempts"] == 3

    # Timeout/exception falls back gracefully to local heuristic
    fake_genai.Client = make_client_cls(True)
    fallback = generate_gemini_summary(
        target_role="Platform Engineer",
        best_fit_role="Backend Engineer",
        best_fit_score=0.8,
        verdict="qualified",
        critical_gaps=[{"name": "kubernetes"}],
        verified_prerequisites=[],
        roadmap_steps=[],
        candidate_skills=[{"name": "python"}],
    )
    assert fallback["status"] == "local_fallback"
    assert fallback["provenance"] == "local_heuristic"
    assert fallback["aiGenerated"] is False


def test_live_analyze_excluded_prerequisites_and_enriched_resource_urls() -> None:
    from fastapi.testclient import TestClient

    client = TestClient(app)
    resume_pdf = (REPO_ROOT / "pipeline" / "main_Resume-2.pdf").read_bytes()

    # 1. infer_prerequisites=true with excluded_prerequisites=["pandas"]
    r1 = client.post(
        "/analyze",
        files={"file": ("main_Resume-2.pdf", resume_pdf, "application/pdf")},
        data={
            "job_description_text": "Required: Python, NumPy, Pandas, Docker, Kubernetes, HTML, SQL.",
            "infer_prerequisites": "true",
            "excluded_prerequisites": json.dumps(["pandas"]),
        },
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["overview"]["inferPrerequisites"] is True
    assert d1["overview"]["primaryTrackType"] == "jd_requirement"
    assert "jdRoadmapGraph" in d1["insights"]
    assert "professionRoadmaps" in d1["insights"]
    assert "pandas" in d1["overview"]["excludedPrerequisites"]
    assert all(p.get("raw_skill") != "pandas" for p in d1["verifiedPrerequisites"])
    all_details = [
        detail
        for item in d1["insights"]["roadmap"]
        for detail in item.get("resourceDetails", [])
    ]
    assert any(
        isinstance(det.get("url"), str)
        and det["url"].startswith("https://")
        and det.get("platform")
        and det.get("duration")
        and isinstance(det.get("free"), bool)
        for det in all_details
    )

    # 2. infer_prerequisites=false -> strictly explicit only
    r2 = client.post(
        "/analyze",
        files={"file": ("main_Resume-2.pdf", resume_pdf, "application/pdf")},
        data={
            "job_description_text": "Required: Python, NumPy, Pandas.",
            "infer_prerequisites": "false",
        },
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["overview"]["inferPrerequisites"] is False
    assert d2["verifiedPrerequisites"] == []
    assert d2["aiAdvisorSummary"]["summary"]["prerequisites_acknowledged"] == ""


def test_live_ubs_gto_style_jd_filters_noise_and_placeholders() -> None:
    from fastapi.testclient import TestClient

    client = TestClient(app)
    resume_pdf = (REPO_ROOT / "pipeline" / "main_Resume-2.pdf").read_bytes()
    jd_text = (
        "Job Title: 2027 Graduate Talent Program - Group Technology Office\n"
        "Collaborate with cross-functional teams in a global organization.\n"
        "Proficient in at least one programming language such as Java, C++, Python.\n"
        "Contribute to automation, process improvement, and reporting.\n"
        "Looking for someone who is curious with strong communication skills.\n"
    )
    resp = client.post(
        "/analyze",
        files={"file": ("main_Resume-2.pdf", resume_pdf, "application/pdf")},
        data={"job_description_text": jd_text, "infer_prerequisites": "true"},
    )
    assert resp.status_code == 200
    payload = resp.json()

    # (a) resumeHard is populated
    assert len(payload["skills"]["resumeHard"]) > 0

    # (b) & (c) no 'c', 'teams', 'organization', 'curiosity' in Hard Skill Gaps
    hard_gap_names = {item["name"] for item in payload["skills"]["hard"]}
    assert "c" not in hard_gap_names
    assert "teams" not in hard_gap_names
    assert "organization" not in hard_gap_names
    assert "curiosity" not in hard_gap_names

    # (g) no raw "Not_qualified" or "<Skill> Essentials" placeholders
    bottom_line = payload["aiAdvisorSummary"]["summary"]["bottom_line"]
    assert "Not_qualified" not in bottom_line
    assert "target role of Target Role" not in bottom_line
    for item in payload["insights"]["roadmap"]:
        for title in item.get("resources", []):
            assert not title.endswith(" Essentials")
            assert not title.endswith(" Guide")

    # (f) Target JD DAG contains no disconnected unrelated known skills (e.g. react/node.js)
    jd_nodes = {n["id"].lower() for n in payload["insights"]["jdRoadmapGraph"]["nodes"]}
    assert "react" not in jd_nodes
    assert "node.js" not in jd_nodes
