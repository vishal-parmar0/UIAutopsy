"""Phase 10 mocked tests for POST /fixes and POST /chat endpoints."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from PIL import Image

from app.config import MAX_CODE_FILE_BYTES, Settings
from app.gemma import GemmaClient, parse_fix_reply
from app.main import create_app
from app.models import Audit, AuditResult, AuditTotals, Box, Control, DeterministicVerdict, ScanResponse
from app.security import compute_owner_hash


def _png_bytes(color: tuple[int, int, int] = (50, 100, 150)) -> bytes:
    img = Image.new("RGB", (64, 48), color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _seed_audit(app, code: str = "owner-code"):
    store = app.state.store
    owner_hash = compute_owner_hash(store.owner_secret, "code", code)
    scan_id = store.new_run_id()
    audit_id = store.new_run_id()
    snap = store.save_run_file(scan_id, _png_bytes(), ext="png")
    before = store.save_run_file(audit_id, _png_bytes((20, 20, 20)), ext="png")
    after = store.save_run_file(audit_id, _png_bytes((200, 60, 40)), ext="png")
    ctrl = Control(
        id=1,
        role="button",
        name="Toggle dark mode",
        box=Box(x=10, y=10, w=80, h=30),
        locator="#theme-toggle",
        tag="button",
    )
    scan = ScanResponse(
        scan_id=scan_id,
        url="https://example.com/app",
        screenshot_image=snap,
        controls=[ctrl],
    )
    store.save_scan(scan, owner_hash)
    det = DeterministicVerdict(status="broken", reason="Zero change across 2 tries.")
    audit = Audit(
        id=audit_id,
        url="https://example.com/app",
        state="done",
        done=1,
        total=1,
        message="0 of 1 tested controls passed.",
        results=[
            AuditResult(
                control_id=1,
                status="broken",
                decided_by="code",
                reason=det.reason,
                deterministic_verdict=det,
                before_image=before,
                after_image=after,
                tries=2,
            )
        ],
        totals=AuditTotals(found=1, tested=1, broken=1),
        controls=[ctrl],
    )
    store.save_audit(audit, scan_id, owner_hash)
    return scan_id, audit_id


def test_parse_fix_reply_strips_hallucinated_ids_and_forces_guess_without_code() -> None:
    raw = json.dumps(
        {
            "likely_cause": "Missing event listener.",
            "suggested_change": "Bind click handler to toggle data-theme.",
            "copy_prompt": "Fix #theme-toggle click handler.",
            "grouped_issues": [
                {"group_title": "Theme", "control_ids": [1, 999, 1], "summary": "Broken toggle"}
            ],
            "cause_is_guess": False,
        }
    )
    no_code = parse_fix_reply(
        raw,
        valid_control_ids={1},
        has_code_snippets=False,
        model="gemma-4-26b-a4b-it",
    )
    assert no_code.cause_is_guess is True
    assert no_code.grouped_issues[0].control_ids == [1]

    with_code = parse_fix_reply(
        raw,
        valid_control_ids={1},
        has_code_snippets=True,
        model="gemma-4-26b-a4b-it",
    )
    assert with_code.cause_is_guess is False


def test_fixes_endpoint_modes_ownership_validation_and_unavailable(tmp_path: Path) -> None:
    seen_calls: list[tuple[str, int]] = []

    async def fake_gen(model: str, contents: list[Any], max_tokens: int) -> str:
        seen_calls.append((model, len(contents)))
        return json.dumps(
            {
                "likely_cause": "Handler appears unbound.",
                "suggested_change": "Attach listener toggling data-theme.",
                "copy_prompt": "Fix Toggle dark mode button.",
                "grouped_issues": [
                    {"group_title": "Dead controls", "control_ids": [1, 42], "summary": "No DOM diff"}
                ],
                "cause_is_guess": False,
            }
        )

    settings = Settings(access_code="owner-code", allow_local=True, tmpdir=str(tmp_path))
    app = create_app(
        settings,
        gemma_factory=lambda _a, s: GemmaClient(
            api_key="test-key-1234567890", model=s.gemma_model, retry_delay_s=0, generate_fn=fake_gen
        ),
    )
    _, audit_id = _seed_audit(app)
    png = _png_bytes()

    with TestClient(app) as client:
        # Single mode with attached evidence images + user image (capped <= 4 model images)
        ok = client.post(
            "/fixes",
            headers={"X-Access-Code": "owner-code"},
            data={"mode": "single", "audit_id": audit_id, "control_ids": "[1]", "note": "Check theme"},
            files=[("images", ("extra.png", png, "image/png"))],
        )
        assert ok.status_code == 200, ok.text
        body = ok.json()
        assert body["cause_is_guess"] is True  # No code attached
        assert body["grouped_issues"][0]["control_ids"] == [1]  # Stripped hallucinated 42

        # All-broken with code file allows non-guess
        with_code = client.post(
            "/fixes",
            headers={"X-Access-Code": "owner-code", "X-Gemma-Model": "gemma-4-31b-it"},
            data={"mode": "all_broken", "audit_id": audit_id},
            files=[("code_files", ("app.js", b"btn.onclick = () => {};", "text/javascript"))],
        )
        assert with_code.status_code == 200
        assert with_code.json()["model"] == "gemma-4-31b-it"
        assert with_code.json()["cause_is_guess"] is False

        # Cross-owner blocked with 403
        cross = client.post(
            "/fixes",
            headers={"X-User-Gemma-Key": "other-visitor-key-999"},
            data={"mode": "general", "audit_id": audit_id},
        )
        assert cross.status_code == 403
        assert cross.json()["error"]["code"] == "owner_mismatch"

        # Invalid extension rejected 422
        bad_ext = client.post(
            "/fixes",
            headers={"X-Access-Code": "owner-code"},
            data={"mode": "general"},
            files=[("code_files", ("malware.exe", b"MZ", "application/octet-stream"))],
        )
        assert bad_ext.status_code == 422

        # Oversized code file rejected 413
        big_code = client.post(
            "/fixes",
            headers={"X-Access-Code": "owner-code"},
            data={"mode": "general"},
            files=[("code_files", ("big.js", b"a" * (MAX_CODE_FILE_BYTES + 10), "text/javascript"))],
        )
        assert big_code.status_code == 413


def test_chat_endpoint_history_validation_ownership_and_caps(tmp_path: Path) -> None:
    captured_prompt: list[str] = []

    async def fake_gen(model: str, contents: list[Any], max_tokens: int) -> str:
        captured_prompt.append(str(contents[0]))
        return "Z" * 4500  # Confirm server trims to 4000 chars

    settings = Settings(access_code="owner-code", allow_local=True, tmpdir=str(tmp_path))
    app = create_app(
        settings,
        gemma_factory=lambda _a, s: GemmaClient(
            api_key="test-key-1234567890", model=s.gemma_model, retry_delay_s=0, generate_fn=fake_gen
        ),
    )
    scan_id, audit_id = _seed_audit(app)

    with TestClient(app) as client:
        # Invalid history entry (non-dict) -> 422
        bad_hist = client.post(
            "/chat",
            headers={"X-Access-Code": "owner-code"},
            data={"message": "Hi", "history": '["not-a-dict"]'},
        )
        assert bad_hist.status_code == 422

        # Cross-owner scan_id -> 403
        cross_scan = client.post(
            "/chat",
            headers={"X-User-Gemma-Key": "other-visitor-key-999"},
            data={"message": "Hi", "scan_id": scan_id},
        )
        assert cross_scan.status_code == 403

        # Valid audit chat with 10 history entries keeps last 8 and trims reply to 4000
        history_10 = [{"role": "user" if i % 2 == 0 else "assistant", "text": f"turn-{i}"} for i in range(10)]
        ok = client.post(
            "/chat",
            headers={"X-Access-Code": "owner-code"},
            data={
                "message": "Why did it fail?",
                "history": json.dumps(history_10),
                "audit_id": audit_id,
                "selected_control_id": "1",
            },
        )
        assert ok.status_code == 200, ok.text
        data = ok.json()
        assert data["used_context"] is True
        assert len(data["reply"]) == 4000
        assert "turn-0" not in captured_prompt[0]
        assert "turn-9" in captured_prompt[0]
        assert "selected_control_id" in captured_prompt[0]
