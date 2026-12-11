"""HTTP API for admin dashboard — protocol runs, manual JD, application browsing."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from location_score import display_match_score  # noqa: E402
from app_settings import apply_settings_update, settings_from_meta  # noqa: E402
import gcs_apps  # noqa: E402
from orchestrator import (  # noqa: E402
    run_all,
    run_craigslist,
    run_freelancer,
    run_generate,
    run_gmail,
    run_indeed,
    run_linkedin,
    run_phases,
)
from phases.gmail_draft import run_gmail_draft  # noqa: E402
from phases.generate_slug import run_generate_for_slug  # noqa: E402
from phases.manual_jd import run_manual_jd  # noqa: E402
from interview_llm import run_interview_chat  # noqa: E402
import job_inbox  # noqa: E402
import prep_assets  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
ADMIN_STATIC = Path(
    os.environ.get("ADMIN_STATIC_DIR", REPO_ROOT / "website" / "admin")
)
JOBS_STATIC = Path(
    os.environ.get("JOBS_STATIC_DIR", ADMIN_STATIC.parent / "jobs")
)
ALLOWED_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "ADMIN_CORS_ORIGINS",
        "https://cgjonesdev.github.io,http://localhost:8080,http://127.0.0.1:8080",
    ).split(",")
    if o.strip()
]


class ManualJdRequest(BaseModel):
    jd_text: str = Field(..., min_length=80)
    apply_url: str | None = None
    subject: str = "Manual JD entry"
    force: bool = False


class RunRequest(BaseModel):
    parallel: bool = False


class GcsSyncRequest(BaseModel):
    inbox: bool = True
    applications: bool = True
    rebuild_admin_data: bool = True


class ApplicationSettingsUpdate(BaseModel):
    recruiter_email: str | None = None
    recruiter_name: str | None = None
    apply_url: str | None = None
    gmail_message_id: str | None = None
    email_subject: str | None = None
    status: str | None = None
    notes: str | None = None
    interview_notes: str | None = None


class GmailDraftRequest(BaseModel):
    regenerate: bool = False
    force: bool = False
    dry_run: bool = False


class GenerateSlugRequest(BaseModel):
    force: bool = False


class InterviewLlmRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=12000)
    mode: str = Field(default="assistant")


class JobInboxSubmitRequest(BaseModel):
    url: str = ""
    title: str = ""
    location: str = ""
    source: str = ""
    source_auto: str = "1"
    note: str = ""
    post_text: str = ""


class JobInboxAdminUpdateRequest(BaseModel):
    status: str | None = None
    reply: str | None = None


def _require_admin_key(x_admin_key: str | None = Header(default=None)) -> None:
    expected = os.environ.get("ADMIN_API_KEY", "").strip()
    if not expected:
        return
    if x_admin_key != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing X-Admin-Key")


def _gmail_url(meta: dict[str, Any]) -> str | None:
    se = meta.get("source_email") or {}
    if isinstance(se, dict):
        mid = se.get("message_id")
        if mid:
            return f"https://mail.google.com/mail/u/0/#inbox/{mid}"
    return None


def _application_row(slug: str, meta: dict[str, Any]) -> dict[str, Any]:
    apply_url = meta.get("apply_url")
    interview_url = meta.get("interview_url")
    gmail_url = _gmail_url(meta)
    app_base = f"app.html?slug={slug}"
    links = []
    if apply_url:
        links.append({"label": "Apply", "url": apply_url})
    if interview_url:
        links.append({"label": "Interview", "url": interview_url})
    if gmail_url:
        links.append({"label": "Gmail", "url": gmail_url})
    links.extend(
        [
            {"label": "Resume", "url": f"{app_base}&doc=resume"},
            {"label": "Cover", "url": f"{app_base}&doc=cover"},
            {"label": "JD", "url": f"{app_base}&doc=jd"},
            {"label": "Prep", "url": f"{app_base}#interview-prep"},
            {"label": "Settings", "url": app_base},
        ]
    )
    row = {
        "slug": slug,
        "company": meta.get("company"),
        "role": meta.get("role"),
        "location": meta.get("location"),
        "match_score": display_match_score(meta),
        "status": meta.get("status"),
        "updated": meta.get("updated"),
        "apply_url": apply_url,
        "apply_method": meta.get("apply_method"),
        "gmail_draft_id": meta.get("gmail_draft_id"),
        "interview_url": interview_url,
        "interview_prep": prep_assets.ensure_prep_in_gcs(slug, meta),
        "gmail_url": gmail_url,
        "links": links,
    }
    return row


app = FastAPI(title="Job Search Admin API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "mode": "cloud",
        "gcs_bucket": os.environ.get("GCS_BUCKET") or None,
        "llm": bool(os.environ.get("OPENAI_API_KEY", "").strip()),
        "protocols": {
            "freelancer": True,
            "craigslist": True,
            "indeed": True,
        },
    }


@app.get("/api/applications")
def list_applications(_: None = Depends(_require_admin_key)) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for slug in sorted(gcs_apps.list_application_slugs()):
        meta = gcs_apps.load_app_meta(slug)
        if not meta:
            continue
        rows.append(_application_row(slug, meta))
    rows.sort(
        key=lambda r: (
            r.get("match_score") if r.get("match_score") is not None else -1,
            r.get("updated") or "",
            r.get("slug") or "",
        ),
        reverse=True,
    )
    return {"applications": rows, "count": len(rows)}


@app.get("/api/applications/{slug}")
def get_application(slug: str, _: None = Depends(_require_admin_key)) -> dict[str, Any]:
    meta = gcs_apps.load_app_meta(slug)
    if not meta:
        raise HTTPException(status_code=404, detail="Application not found")
    row = _application_row(slug, meta)
    row["settings"] = settings_from_meta(meta)
    return row


@app.patch("/api/applications/{slug}")
def update_application(
    slug: str,
    body: ApplicationSettingsUpdate,
    _: None = Depends(_require_admin_key),
) -> dict[str, Any]:
    meta = gcs_apps.load_app_meta(slug)
    if not meta:
        raise HTTPException(status_code=404, detail="Application not found")
    try:
        updated = apply_settings_update(meta, body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    gcs_apps.save_app_meta(slug, updated)
    row = _application_row(slug, updated)
    row["settings"] = settings_from_meta(updated)
    row["saved_to_gcs"] = True
    return row


@app.post("/api/applications/{slug}/generate")
def generate_application_files(
    slug: str,
    body: GenerateSlugRequest,
    _: None = Depends(_require_admin_key),
) -> dict[str, Any]:
    os.environ.setdefault("JOB_MODE", "cloud")
    result = run_generate_for_slug(slug, force=body.force)
    if result.get("error"):
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@app.post("/api/applications/{slug}/llm")
def interview_llm(
    slug: str,
    body: InterviewLlmRequest,
    _: None = Depends(_require_admin_key),
) -> dict[str, Any]:
    result = run_interview_chat(slug, body.message, mode=body.mode)
    if result.get("error"):
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@app.post("/api/applications/{slug}/gmail-draft")
def create_gmail_draft(
    slug: str,
    body: GmailDraftRequest,
    _: None = Depends(_require_admin_key),
) -> dict[str, Any]:
    try:
        result = run_gmail_draft(
            slug,
            regenerate=body.regenerate,
            force=body.force,
            dry_run=body.dry_run,
        )
    except Exception as exc:  # noqa: BLE001 — return JSON instead of crashing the worker
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if result.get("error"):
        detail = result["error"]
        status = 503 if "Gmail token" in detail or "OAuth" in detail else 400
        raise HTTPException(status_code=status, detail=detail)
    if result.get("outcome") == "skipped":
        raise HTTPException(status_code=400, detail=result.get("detail") or "Draft skipped")
    return result


@app.get("/api/applications/{slug}/{filename}")
def get_application_file(
    slug: str,
    filename: str,
    _: None = Depends(_require_admin_key),
):
    allowed = {
        "meta.json": "application/json",
        "jd.txt": "text/plain; charset=utf-8",
        "resume.html": "text/html; charset=utf-8",
        "cover_letter.html": "text/html; charset=utf-8",
        "reply_email.txt": "text/plain; charset=utf-8",
        "freelancer_bid.txt": "text/plain; charset=utf-8",
        "craigslist_reply.txt": "text/plain; charset=utf-8",
        "resume.pdf": "application/pdf",
        "cover_letter.pdf": "application/pdf",
        "resume.docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "cover_letter.docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "prep.html": "text/html; charset=utf-8",
        "prep_cram.html": "text/html; charset=utf-8",
        "interview_cheat_sheet.html": "text/html; charset=utf-8",
    }
    if filename not in allowed:
        raise HTTPException(status_code=404, detail="File not found")

    if filename in {"prep.html", "prep_cram.html", "interview_cheat_sheet.html"}:
        meta = gcs_apps.load_app_meta(slug)
        if not meta:
            raise HTTPException(status_code=404, detail="Application not found")
        text = prep_assets.read_prep_file(slug, filename, meta)
        if not text:
            raise HTTPException(status_code=404, detail="Prep file not found")
        return HTMLResponse(content=text, media_type=allowed[filename])

    path = f"applications/{slug}/{filename}"
    media = allowed[filename]
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}

    if filename.endswith((".pdf", ".docx")):
        raw = gcs_apps.download_bytes(path)
        if raw is None:
            raise HTTPException(status_code=404, detail="File not found")
        return Response(content=raw, media_type=media, headers=headers)

    text = gcs_apps.download_text(path)
    if text is None:
        raise HTTPException(status_code=404, detail="File not found")
    if filename == "meta.json":
        return JSONResponse(content=json.loads(text))
    if filename.endswith(".html"):
        return HTMLResponse(content=text, media_type=media)
    return Response(content=text, media_type=media)


@app.get("/api/protocols/latest")
def latest_protocols(_: None = Depends(_require_admin_key)) -> dict[str, Any]:
    raw = gcs_apps.download_text(f"{gcs_apps.STATE_PREFIX}/latest_protocol_run.json")
    if not raw:
        return {"phases": [], "empty": True}
    return json.loads(raw)


@app.post("/api/run/gmail")
def api_run_gmail(_: None = Depends(_require_admin_key)) -> dict[str, Any]:
    result = run_phases([("gmail_scan", run_gmail)])
    return result


@app.post("/api/run/generate")
def api_run_generate(_: None = Depends(_require_admin_key)) -> dict[str, Any]:
    result = run_phases([("triage_generate", run_generate)])
    return result


@app.post("/api/run/linkedin")
def api_run_linkedin(_: None = Depends(_require_admin_key)) -> dict[str, Any]:
    result = run_phases([("linkedin", run_linkedin)])
    return result


@app.post("/api/run/freelancer")
def api_run_freelancer(_: None = Depends(_require_admin_key)) -> dict[str, Any]:
    result = run_phases([("freelancer_scan", run_freelancer)])
    return result


@app.post("/api/run/craigslist")
def api_run_craigslist(_: None = Depends(_require_admin_key)) -> dict[str, Any]:
    result = run_phases([("craigslist_scan", run_craigslist)])
    return result


@app.post("/api/run/indeed")
def api_run_indeed(_: None = Depends(_require_admin_key)) -> dict[str, Any]:
    result = run_phases([("indeed_scan", run_indeed)])
    return result


@app.post("/api/run/all")
def api_run_all(body: RunRequest, _: None = Depends(_require_admin_key)) -> dict[str, Any]:
    return run_all(parallel=body.parallel)


@app.post("/api/sync")
def api_sync(body: GcsSyncRequest, _: None = Depends(_require_admin_key)) -> dict[str, Any]:
    scripts_dir = REPO_ROOT / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    from local_sync_server import run_gcs_sync

    try:
        return run_gcs_sync(
            applications=body.applications,
            inbox=body.inbox,
            do_rebuild_admin_data=body.rebuild_admin_data,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/jd/manual")
def api_manual_jd(body: ManualJdRequest, _: None = Depends(_require_admin_key)) -> dict[str, Any]:
    return run_manual_jd(
        body.jd_text,
        apply_url=body.apply_url,
        subject=body.subject,
        force=body.force,
    )


# —— Private Job Search Inbox (Yin-Chen) ——


def _require_job_inbox_token(token: str) -> None:
    if not job_inbox.token_valid(token):
        raise HTTPException(status_code=404, detail="Invalid or expired job inbox link.")


@app.get("/api/job-inbox/{token}")
def api_job_inbox_list(token: str) -> dict[str, Any]:
    _require_job_inbox_token(token)
    return {
        "leads": job_inbox.public_leads(),
        "sources": job_inbox.SOURCES,
        "default_source": job_inbox.DEFAULT_SOURCE,
        "limits": job_inbox.limits_dict(),
    }


@app.post("/api/job-inbox/{token}", status_code=201)
def api_job_inbox_add(token: str, body: JobInboxSubmitRequest):
    _require_job_inbox_token(token)
    try:
        lead = job_inbox.submit_lead(body.model_dump())
    except job_inbox.DuplicateJobError as exc:
        return JSONResponse(
            status_code=409,
            content={"error": str(exc), "lead": exc.existing},
        )
    except ValueError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    return JSONResponse(status_code=201, content={"lead": lead})


@app.put("/api/job-inbox/{token}/{lead_id}")
def api_job_inbox_edit(token: str, lead_id: str, body: JobInboxSubmitRequest):
    _require_job_inbox_token(token)
    try:
        lead = job_inbox.edit_lead(lead_id, body.model_dump())
    except job_inbox.DuplicateJobError as exc:
        return JSONResponse(
            status_code=409,
            content={"error": str(exc), "lead": exc.existing},
        )
    except ValueError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    if not lead:
        return JSONResponse(status_code=404, content={"error": "Job not found."})
    return {"lead": lead}


@app.delete("/api/job-inbox/{token}/{lead_id}")
def api_job_inbox_delete(token: str, lead_id: str):
    _require_job_inbox_token(token)
    if not job_inbox.delete_lead(lead_id):
        return JSONResponse(status_code=404, content={"error": "Job not found."})
    return {"ok": True}


@app.get("/api/admin/job-inbox")
def api_admin_job_inbox(_: None = Depends(_require_admin_key)) -> dict[str, Any]:
    token = job_inbox.ensure_token()
    leads = job_inbox.public_leads()
    return {
        "token": token,
        "leads": leads,
        "count": len(leads),
        "statuses": job_inbox.STATUSES,
    }


@app.post("/api/admin/job-inbox/regenerate-token")
def api_admin_job_inbox_regenerate(_: None = Depends(_require_admin_key)) -> dict[str, Any]:
    return {"token": job_inbox.regenerate_token()}


@app.patch("/api/admin/job-inbox/{lead_id}")
def api_admin_job_inbox_update(
    lead_id: str,
    body: JobInboxAdminUpdateRequest,
    _: None = Depends(_require_admin_key),
) -> dict[str, Any]:
    try:
        lead = job_inbox.admin_update_lead(lead_id, status=body.status, reply=body.reply)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not lead:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"lead": lead}


@app.delete("/api/admin/job-inbox/{lead_id}")
def api_admin_job_inbox_delete(
    lead_id: str,
    _: None = Depends(_require_admin_key),
) -> dict[str, Any]:
    if not job_inbox.delete_lead(lead_id):
        raise HTTPException(status_code=404, detail="Job not found")
    return {"ok": True}


if ADMIN_STATIC.is_dir():
    app.mount("/admin", StaticFiles(directory=str(ADMIN_STATIC), html=True), name="admin")
if JOBS_STATIC.is_dir():
    app.mount("/jobs", StaticFiles(directory=str(JOBS_STATIC), html=True), name="jobs")


@app.get("/")
def root_redirect() -> HTMLResponse:
    return HTMLResponse('<meta http-equiv="refresh" content="0;url=/admin/">')
