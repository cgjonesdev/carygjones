"""Private job search inbox: Yin-Chen drops job links on the hidden GitHub Pages route,
Cary works them in Admin.

Only what she types is stored in GCS. Linked pages are never fetched.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import time
import uuid
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import gcs_apps

TOKEN_BLOB = f"{gcs_apps.STATE_PREFIX}/job_inbox_token.json"
LEADS_BLOB = f"{gcs_apps.STATE_PREFIX}/job_inbox.json"

_CACHE_TTL_S = 60.0
_token_cache: tuple[float, str] | None = None
_leads_cache: tuple[float, list[dict[str, Any]]] | None = None


def _clear_cache() -> None:
    global _token_cache, _leads_cache
    _token_cache = None
    _leads_cache = None

MAX_LEADS = 2000
URL_MAX = 2000
TITLE_MAX = 160
LOCATION_MAX = 80
NOTE_MAX = 1000
POST_TEXT_MAX = 5000
REPLY_MAX = 1000
_TOKEN_MAX = 128

STATUSES = {
    "new": "New",
    "reviewing": "Reviewing",
    "applied": "Applied",
    "interview": "Interview",
    "skipped": "Skipped",
}

SOURCES = {
    "linkedin": "LinkedIn",
    "indeed": "Indeed",
    "craigslist": "Craigslist",
    "glassdoor": "Glassdoor",
    "builtin": "Built In",
    "wellfound": "Wellfound",
    "company": "Company site",
    "referral": "Referral",
    "other": "Other",
}
DEFAULT_SOURCE = "linkedin"

# Host (or parent domain) -> source; any other valid host is "other".
# website/jobs/job-inbox.js keeps a copy for the form; change both together.
SOURCE_HOSTS = (
    ("linkedin.com", "linkedin"),
    ("lnkd.in", "linkedin"),
    ("indeed.com", "indeed"),
    ("craigslist.org", "craigslist"),
    ("glassdoor.com", "glassdoor"),
    ("builtin.com", "builtin"),
    ("builtinla.com", "builtin"),
    ("wellfound.com", "wellfound"),
    ("angel.co", "wellfound"),
)

_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.\-]*:", re.I)
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f\s]")


class DuplicateJobError(ValueError):
    """A submit or edit would point at a link another job already has."""

    def __init__(self, existing: dict[str, Any]):
        super().__init__("Already in the inbox.")
        self.existing = existing


# —— Link token ——


def current_token() -> str:
    global _token_cache
    env_token = os.environ.get("JOB_INBOX_TOKEN", "").strip()
    if env_token:
        return env_token
    now = time.monotonic()
    if _token_cache is not None and (now - _token_cache[0]) < _CACHE_TTL_S:
        return _token_cache[1]
    raw = gcs_apps.download_text(TOKEN_BLOB)
    if not raw:
        return ""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return ""
    token = str(data.get("token") or "").strip()
    if token:
        _token_cache = (now, token)
    return token


def ensure_token() -> str:
    token = current_token()
    if token:
        return token
    return regenerate_token()


def regenerate_token() -> str:
    global _token_cache
    token = secrets.token_urlsafe(24)
    gcs_apps.upload_json(
        TOKEN_BLOB,
        {
            "token": token,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    _token_cache = (time.monotonic(), token)
    return token


def token_valid(token: Any) -> bool:
    token_str = str(token or "")
    if not token_str or len(token_str) > _TOKEN_MAX:
        return False
    stored = current_token()
    return bool(stored) and secrets.compare_digest(stored.encode(), token_str.encode())


# —— Validation ——


def _clean_line(value: Any, limit: int) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def _clean_text(value: Any, limit: int) -> str:
    text = str(value or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text)
    return re.sub(r"\n{3,}", "\n\n", text)[:limit]


def normalize_url(raw: Any) -> str:
    """A safe http(s) link, or ValueError. Bare hosts get https://."""
    value = str(raw or "").strip()
    if not value:
        raise ValueError("Paste the link to the job post.")
    if len(value) > URL_MAX:
        raise ValueError(f"That link is too long (max {URL_MAX} characters).")
    if _CONTROL_RE.search(value):
        raise ValueError("That link has spaces in it. Copy it straight from the address bar.")
    if not _SCHEME_RE.match(value):
        value = f"https://{value.lstrip('/')}"
    parts = urlsplit(value)
    if parts.scheme.lower() not in ("http", "https"):
        raise ValueError("Links must start with http:// or https://.")
    host = (parts.hostname or "").lower()
    if not host or "." not in host or parts.username or parts.password:
        raise ValueError("That doesn't look like a web link.")
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path, parts.query, parts.fragment))


def url_key(url: str) -> str:
    """Duplicate check: same host and path, ignoring http/https, `www.`, trailing slash, and #fragment."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    path = parts.path.rstrip("/")
    return f"{host}{path}?{parts.query}" if parts.query else f"{host}{path}"


def url_host(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def infer_source(raw: Any) -> str:
    """Source for a link by its host, or '' when the link isn't valid."""
    try:
        host = urlsplit(normalize_url(raw)).hostname or ""
    except ValueError:
        return ""
    for domain, source in SOURCE_HOSTS:
        if host == domain or host.endswith(f".{domain}"):
            return source
    return "other"


def _resolve_source(values: dict[str, Any], url: str) -> str:
    source = str(values.get("source") or "").strip().lower()
    source_auto = str(values.get("source_auto") or "").strip()
    if source_auto == "1" or not source or source not in SOURCES:
        inferred = infer_source(url)
        if inferred:
            return inferred
    return source if source in SOURCES else DEFAULT_SOURCE


# —— Storage ——


def _load_leads() -> list[dict[str, Any]]:
    global _leads_cache
    now = time.monotonic()
    if _leads_cache is not None and (now - _leads_cache[0]) < _CACHE_TTL_S:
        return [dict(item) for item in _leads_cache[1]]
    raw = gcs_apps.download_text(LEADS_BLOB)
    if not raw:
        _leads_cache = (now, [])
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    leads = data.get("leads") if isinstance(data, dict) else data
    result = leads if isinstance(leads, list) else []
    _leads_cache = (now, [dict(item) for item in result])
    return result


def _save_leads(leads: list[dict[str, Any]]) -> None:
    global _leads_cache
    trimmed = leads[:MAX_LEADS]
    gcs_apps.upload_json(
        LEADS_BLOB,
        {
            "leads": trimmed,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    _leads_cache = (time.monotonic(), [dict(item) for item in trimmed])


def _format_date(iso_str: str) -> str:
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime("%b %-d")
    except ValueError:
        return ""


def public_lead(lead: dict[str, Any]) -> dict[str, Any]:
    url = str(lead.get("url") or "")
    title = str(lead.get("title") or "").strip()
    location = str(lead.get("location") or "").strip()
    source = str(lead.get("source") or DEFAULT_SOURCE)
    status = str(lead.get("status") or "new")
    source_label = SOURCES.get(source, "Other")
    status_label = STATUSES.get(status, "New")
    date_label = _format_date(str(lead.get("created_at") or ""))
    meta_parts = [p for p in (source_label, location, date_label) if p]
    return {
        "id": str(lead.get("id") or ""),
        "url": url,
        "title": title,
        "display_title": title or url_host(url) or "Job link",
        "location": location,
        "source": source,
        "source_label": source_label,
        "note": str(lead.get("note") or ""),
        "post_text": str(lead.get("post_text") or ""),
        "status": status,
        "status_label": status_label,
        "reply": str(lead.get("reply") or ""),
        "meta_label": " · ".join(meta_parts),
        "created_at": str(lead.get("created_at") or ""),
        "updated_at": str(lead.get("updated_at") or ""),
    }


def list_leads() -> list[dict[str, Any]]:
    leads = _load_leads()
    leads.sort(key=lambda item: str(item.get("created_at") or ""), reverse=True)
    return leads


def public_leads() -> list[dict[str, Any]]:
    return [public_lead(item) for item in list_leads()]


def submit_lead(values: dict[str, Any]) -> dict[str, Any]:
    url = normalize_url(values.get("url"))
    key = url_key(url)
    leads = _load_leads()
    for existing in leads:
        if url_key(str(existing.get("url") or "")) == key:
            raise DuplicateJobError(public_lead(existing))

    now = datetime.now(timezone.utc).isoformat()
    lead: dict[str, Any] = {
        "id": uuid.uuid4().hex[:12],
        "url": url,
        "title": _clean_line(values.get("title"), TITLE_MAX),
        "location": _clean_line(values.get("location"), LOCATION_MAX),
        "source": _resolve_source(values, url),
        "note": _clean_text(values.get("note"), NOTE_MAX),
        "post_text": _clean_text(values.get("post_text"), POST_TEXT_MAX),
        "status": "new",
        "reply": "",
        "created_at": now,
        "updated_at": now,
    }
    leads.insert(0, lead)
    _save_leads(leads)
    return public_lead(lead)


def edit_lead(lead_id: str, values: dict[str, Any]) -> dict[str, Any] | None:
    leads = _load_leads()
    target = next((item for item in leads if str(item.get("id")) == str(lead_id)), None)
    if not target:
        return None

    url = normalize_url(values.get("url"))
    key = url_key(url)
    for other in leads:
        if str(other.get("id")) != str(lead_id) and url_key(str(other.get("url") or "")) == key:
            raise DuplicateJobError(public_lead(other))

    target["url"] = url
    target["title"] = _clean_line(values.get("title"), TITLE_MAX)
    target["location"] = _clean_line(values.get("location"), LOCATION_MAX)
    target["source"] = _resolve_source(values, url)
    target["note"] = _clean_text(values.get("note"), NOTE_MAX)
    target["post_text"] = _clean_text(values.get("post_text"), POST_TEXT_MAX)
    target["updated_at"] = datetime.now(timezone.utc).isoformat()
    _save_leads(leads)
    return public_lead(target)


def admin_update_lead(lead_id: str, *, status: str | None = None, reply: str | None = None) -> dict[str, Any] | None:
    leads = _load_leads()
    target = next((item for item in leads if str(item.get("id")) == str(lead_id)), None)
    if not target:
        return None

    if status is not None:
        clean_status = str(status).strip().lower()
        if clean_status not in STATUSES:
            raise ValueError(f"Invalid status: {status}")
        target["status"] = clean_status
    if reply is not None:
        target["reply"] = _clean_text(reply, REPLY_MAX)
    target["updated_at"] = datetime.now(timezone.utc).isoformat()
    _save_leads(leads)
    return public_lead(target)


def delete_lead(lead_id: str) -> bool:
    leads = _load_leads()
    remaining = [item for item in leads if str(item.get("id")) != str(lead_id)]
    if len(remaining) == len(leads):
        return False
    _save_leads(remaining)
    return True


def limits_dict() -> dict[str, int]:
    return {
        "url": URL_MAX,
        "title": TITLE_MAX,
        "location": LOCATION_MAX,
        "note": NOTE_MAX,
        "post_text": POST_TEXT_MAX,
        "reply": REPLY_MAX,
    }
