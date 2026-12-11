"""Unit tests for tools/cloud_run/job_inbox.py."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

CLOUD_RUN_ROOT = Path(__file__).resolve().parents[2] / "tools" / "cloud_run"
if str(CLOUD_RUN_ROOT) not in sys.path:
    sys.path.insert(0, str(CLOUD_RUN_ROOT))

import job_inbox  # noqa: E402


@pytest.fixture
def fake_gcs(monkeypatch):
    store: dict[str, str] = {}

    def download_text(path: str) -> str | None:
        return store.get(path)

    def upload_json(path: str, payload: dict) -> str:
        store[path] = json.dumps(payload)
        return f"gs://test-bucket/{path}"

    monkeypatch.delenv("JOB_INBOX_TOKEN", raising=False)
    monkeypatch.setattr(job_inbox.gcs_apps, "download_text", download_text)
    monkeypatch.setattr(job_inbox.gcs_apps, "upload_json", upload_json)
    job_inbox._clear_cache()
    return store


def test_normalize_url_and_key():
    assert job_inbox.normalize_url("linkedin.com/jobs/view/123/") == "https://linkedin.com/jobs/view/123/"
    assert job_inbox.url_key("https://www.linkedin.com/jobs/view/123/#top") == "linkedin.com/jobs/view/123"
    with pytest.raises(ValueError):
        job_inbox.normalize_url("")
    with pytest.raises(ValueError):
        job_inbox.normalize_url("not a url")
    with pytest.raises(ValueError):
        job_inbox.normalize_url("javascript:alert(1)")


def test_infer_source():
    assert job_inbox.infer_source("https://www.linkedin.com/jobs/view/42") == "linkedin"
    assert job_inbox.infer_source("https://www.indeed.com/viewjob?jk=abc") == "indeed"
    assert job_inbox.infer_source("https://losangeles.craigslist.org/wst/sof/d/123.html") == "craigslist"
    assert job_inbox.infer_source("https://boards.greenhouse.io/acme/jobs/1") == "other"


def test_token_lifecycle(fake_gcs):
    assert job_inbox.current_token() == ""
    assert not job_inbox.token_valid("anything")

    tok1 = job_inbox.ensure_token()
    assert len(tok1) >= 24
    assert job_inbox.token_valid(tok1)
    assert not job_inbox.token_valid("wrong-token")
    assert job_inbox.ensure_token() == tok1

    tok2 = job_inbox.regenerate_token()
    assert tok2 != tok1
    assert job_inbox.token_valid(tok2)
    assert not job_inbox.token_valid(tok1)


def test_submit_dedup_edit_admin_and_delete(fake_gcs):
    created = job_inbox.submit_lead(
        {
            "url": "https://www.linkedin.com/jobs/view/999",
            "title": "Senior Python Engineer",
            "location": "Remote",
            "note": "Strong AWS + Python match",
            "post_text": "We are hiring a Senior Python Engineer...",
            "source_auto": "1",
        }
    )
    assert created["source"] == "linkedin"
    assert created["status"] == "new"
    assert created["display_title"] == "Senior Python Engineer"

    with pytest.raises(job_inbox.DuplicateJobError) as exc_info:
        job_inbox.submit_lead({"url": "http://linkedin.com/jobs/view/999/#section"})
    assert exc_info.value.existing["id"] == created["id"]

    edited = job_inbox.edit_lead(
        created["id"],
        {
            "url": "https://www.indeed.com/viewjob?jk=abc",
            "title": "Staff Python Engineer",
            "location": "Santa Monica",
            "source_auto": "1",
        },
    )
    assert edited is not None
    assert edited["source"] == "indeed"
    assert edited["title"] == "Staff Python Engineer"

    updated = job_inbox.admin_update_lead(created["id"], status="applied", reply="Applied today, thanks!")
    assert updated is not None
    assert updated["status"] == "applied"
    assert updated["status_label"] == "Applied"
    assert updated["reply"] == "Applied today, thanks!"

    assert job_inbox.delete_lead(created["id"]) is True
    assert job_inbox.delete_lead(created["id"]) is False
    assert job_inbox.public_leads() == []
