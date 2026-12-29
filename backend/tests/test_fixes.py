from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.gemma.client import GemmaClient, GemmaUnavailableError
from app.gemma.parse import parse_fix_reply
from app.main import create_app
from app.models import Audit, AuditTotals, Control, FixGroup, FixResponse, Plan, Result
from app.store import AuditRecord, MemoryStore


class FakeGemma(GemmaClient):
    def __init__(self, *, configured: bool = True, fail: bool = False) -> None:
        super().__init__(api_key="", model="gemma-4-26b-a4b-it")
        self._configured = configured
        self._fail = fail
        self.calls: list[dict] = []

    @property
    def configured(self) -> bool:
        return self._configured

    async def suggest_fix(self, **kwargs) -> FixResponse:
        self.calls.append(kwargs)
        if self._fail:
            raise GemmaUnavailableError("Gemma 4 unavailable: test error")
        has_code = len(kwargs.get("code_snippets") or []) > 0
        return FixResponse(
            likely_cause="Event handler missing." if has_code else "Guess (no source code attached): Handler may be missing.",
            suggested_change="Attach an onClick handler that updates state.",
            copy_prompt="Fix the Search and Clear completed controls so clicks update the list.",
            grouped_issues=[
                FixGroup(group_title="Dead handlers", control_ids=[1, 2], summary="No response after clicking.")
            ],
            cause_is_guess=not has_code,
            model=self.model,
        )


def _make_client(tmp_path: Path, gemma: FakeGemma) -> tuple[TestClient, MemoryStore]:
    cfg = Settings(
        gemini_api_key="",
        gemma_model="gemma-4-26b-a4b-it",
        access_password="secret",
        frontend_origin="http://localhost:3000",
        allow_local=True,
        temp_dir=tmp_path,
    )
    store = MemoryStore(base_dir=tmp_path)
    app = create_app(cfg, gemma_client=gemma, store=store)
    return TestClient(app), store


def _seed_audit(store: MemoryStore) -> str:
    aid = store.new_id()
    c1 = Control(id=1, role="button", name="Search", box={"x": 0, "y": 0, "w": 80, "h": 30}, locator="button:has-text('Search')")
    c2 = Control(id=2, role="button", name="Clear completed", box={"x": 0, "y": 40, "w": 120, "h": 30}, locator="button:has-text('Clear completed')")
    audit = Audit(
        id=aid,
        url="http://localhost:5000",
        state="done",
        done=2,
        total=2,
        message="0 of 2 tested controls passed.",
        controls=[c1, c2],
        plans=[Plan(control_id=1, expected_change="Filters list"), Plan(control_id=2, expected_change="Removes done items")],
        results=[
            Result(control_id=1, status="broken", decided_by="code", reason="No response", control_name="Search", control_role="button"),
            Result(control_id=2, status="broken", decided_by="code", reason="No response", control_name="Clear completed", control_role="button"),
        ],
        totals=AuditTotals(found=2, tested=2, skipped=0, works=0, broken=2, unclear=0, missing=0),
    )
    store.save_audit(AuditRecord(audit=audit, scan_id=store.new_id()))
    return aid


def test_parse_fix_reply_enforces_guess_and_filters_ids():
    raw = json.dumps({
        "likely_cause": "The button handler is unbound.",
        "suggested_change": "Wire up click handler.",
        "copy_prompt": "Please wire the button click handler.",
        "grouped_issues": [
            {"group_title": "Unbound buttons", "control_ids": [1, 999], "summary": "No DOM change"}
        ],
    })
    likely, suggested, prompt, groups, is_guess = parse_fix_reply(raw, {1, 2}, has_source_code=False)
    assert is_guess is True
    assert "guess" in likely.lower()
    assert groups[0].control_ids == [1]
    assert prompt == "Please wire the button click handler."


def test_parse_fix_reply_with_code_is_not_guess():
    raw = json.dumps({
        "likely_cause": "Line 14 forgets to call setFilter().",
        "suggested_change": "Call setFilter(query).",
        "copy_prompt": "Update handleSearch to call setFilter(query).",
        "grouped_issues": [],
    })
    likely, _, _, _, is_guess = parse_fix_reply(raw, {1}, has_source_code=True)
    assert is_guess is False
    assert "guess" not in likely.lower()


def test_fixes_requires_auth(tmp_path: Path):
    client, _ = _make_client(tmp_path, FakeGemma())
    r = client.post("/fixes", data={"mode": "general", "note": "check login"})
    assert r.status_code == 401


def test_fixes_all_broken_without_code_marks_guess(tmp_path: Path):
    fake = FakeGemma()
    client, store = _make_client(tmp_path, fake)
    aid = _seed_audit(store)
    r = client.post(
        "/fixes",
        headers={"X-Access-Password": "secret"},
        data={"mode": "all_broken", "audit_id": aid, "note": "Please group them"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["cause_is_guess"] is True
    assert "guess" in body["likely_cause"].lower()
    assert len(body["grouped_issues"]) == 1
    assert len(fake.calls[0]["issues"]) == 2


def test_fixes_with_code_file_and_invalid_extension(tmp_path: Path):
    fake = FakeGemma()
    client, store = _make_client(tmp_path, fake)
    aid = _seed_audit(store)

    bad = client.post(
        "/fixes",
        headers={"X-Access-Password": "secret"},
        data={"mode": "single", "audit_id": aid, "control_ids": "[1]"},
        files={"code_files": ("evil.exe", b"MZ", "application/octet-stream")},
    )
    assert bad.status_code == 422

    ok = client.post(
        "/fixes",
        headers={"X-Access-Password": "secret"},
        data={"mode": "single", "audit_id": aid, "control_ids": "[1]", "note": "Button does nothing"},
        files={"code_files": ("app.tsx", b"export function App(){ return <button>Search</button>; }", "text/plain")},
    )
    assert ok.status_code == 200
    assert ok.json()["cause_is_guess"] is False
    assert fake.calls[-1]["code_snippets"][0][0] == "app.tsx"


def test_fixes_unavailable_returns_503(tmp_path: Path):
    client, _ = _make_client(tmp_path, FakeGemma(fail=True))
    r = client.post(
        "/fixes",
        headers={"X-Access-Password": "secret"},
        data={"mode": "general", "note": "Why did button fail?"},
    )
    assert r.status_code == 503


def test_fixes_single_unclear_forwards_click_proof_and_locator(tmp_path: Path):
    fake = FakeGemma()
    client, store = _make_client(tmp_path, fake)
    aid = store.new_id()
    c_file = Control(id=2, role="button", name="File", box={"x": 10, "y": 10, "w": 60, "h": 28}, locator="#file-menu")
    audit = Audit(
        id=aid,
        url="https://example.com",
        state="done",
        done=1,
        total=1,
        message="0 of 1 tested controls passed.",
        controls=[c_file],
        plans=[Plan(control_id=2, expected_change="Opens File dropdown menu")],
        results=[
            Result(
                control_id=2,
                status="unclear",
                decided_by="ai",
                reason="Dropdown flickered open and closed immediately.",
                tries=1,
                control_name="File",
                control_role="button",
                actions_log=["Clicked button 'File'"],
                diffs=["aria-expanded changed: false -> true -> false"],
            )
        ],
        totals=AuditTotals(found=1, tested=1, skipped=0, works=0, broken=0, unclear=1, missing=0),
    )
    store.save_audit(AuditRecord(audit=audit, scan_id=store.new_id()))

    r = client.post(
        "/fixes",
        headers={"X-Access-Password": "secret"},
        data={"mode": "single", "audit_id": aid, "control_ids": "[2]"},
    )
    assert r.status_code == 200
    issue = fake.calls[0]["issues"][0]
    assert issue["control_id"] == 2
    assert issue["status"] == "unclear"
    assert issue["locator"] == "#file-menu"
    assert issue["clicked_real_control"] is True
    assert issue["tries"] == 1
    assert issue["actions_log"] == ["Clicked button 'File'"]
    assert issue["diffs"] == ["aria-expanded changed: false -> true -> false"]
