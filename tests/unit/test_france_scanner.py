"""Regression tests for France protocol Indeed helpers."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_FRANCE_SCANNER_PATH = Path(__file__).resolve().parents[2] / "tools" / "france" / "scanner.py"
_spec = importlib.util.spec_from_file_location("france_scanner", _FRANCE_SCANNER_PATH)
assert _spec and _spec.loader
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

classify_work = _mod.classify_work
heuristic_score = _mod.heuristic_score
is_esn = _mod.is_esn
strip_html = _mod.strip_html


def test_strip_html():
    assert strip_html("<p>Hello <b>world</b></p>") == "Hello world"


def test_heuristic_score_python_backend():
    score = heuristic_score(
        "Senior Python Backend Engineer",
        "Django FastAPI PostgreSQL AWS microservices",
    )
    assert score >= 80


def test_heuristic_score_skip_keyword():
    score = heuristic_score("Warehouse associate", "Forklift and warehouse duties")
    assert score == 25


def test_classify_onsite():
    assert classify_work("Software Engineer", "Office in Paris 5 days a week", "Paris (75)", []) == "onsite"


def test_classify_hybrid():
    assert classify_work("Backend", "Hybrid 3 days remote", "Paris", []) == "hybrid"


def test_classify_remote_france():
    mode = classify_work(
        "Senior Backend",
        "Full remote from France only. Must be based in France.",
        "Télétravail",
        ["Télétravail"],
    )
    assert mode == "remote-france"


def test_classify_worldwide():
    mode = classify_work("SRE", "Work from anywhere worldwide", "Télétravail", [])
    assert mode == "remote-worldwide"


def test_is_esn_company():
    assert is_esn("Sopra Steria") is True
    assert is_esn("Alan") is False
