"""The packaged static demo must match the committed evaluation records."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _payload(name: str) -> object:
    text = (ROOT / "demo" / "data.js").read_text(encoding="utf-8")
    match = re.search(rf"window\.{name} = (.*?);\n(?=window\.|\Z)", text, re.S)
    assert match, f"window.{name} missing"
    return json.loads(match.group(1))


def test_demo_meta_matches_the_report() -> None:
    meta = _payload("META")
    assert meta["ran"] == 20
    assert meta["accepted"] == 8
    assert meta["safe_forced"] == 4
    assert meta["failed"] == 8
    assert meta["tasks"] == 12
    assert meta["tasks_accepted"] == 4
    assert meta["total_tokens"] == 1_212_585
    assert meta["accepted_tokens"] == 188_273


def test_demo_rows_are_complete_and_self_consistent() -> None:
    meta = _payload("META")
    runs = _payload("RUNS")
    assert isinstance(meta, dict) and isinstance(runs, list)
    assert len(runs) == meta["ran"]
    assert sum(1 for run in runs if run["accepted"]) == meta["accepted"]
    assert sum(1 for run in runs if run["safe_forced"]) == meta["safe_forced"]
    failed = sum(
        1 for run in runs if not run["accepted"] and not run["safe_forced"]
    )
    assert failed == meta["failed"]
    assert len({run["task"] for run in runs}) == meta["tasks"]


def test_demo_page_has_no_inline_script_or_html_sink() -> None:
    html = (ROOT / "demo" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "demo" / "app.js").read_text(encoding="utf-8")
    assert "<script>" not in html
    assert "innerHTML" not in app
    assert "textContent" in app