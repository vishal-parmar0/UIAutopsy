"""Phase 8 security hardening & production-readiness regression tests."""

from __future__ import annotations

import io
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.config import MAX_IMAGE_BYTES, Settings
from app.main import create_app
from app.models import Box, Control, ScanResponse
from app.store import MemoryStore


def _png_bytes() -> bytes:
    img = Image.new("RGB", (40, 30), (20, 20, 20))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_security_headers_cache_control_and_hsts_over_trusted_https(tmp_path: Path) -> None:
    settings = Settings(
        access_code="code-123",
        allow_local=False,
        trust_proxy_headers=True,
        tmpdir=str(tmp_path),
    )
    app = create_app(settings, gemma_factory=None)
    with TestClient(app) as client:
        plain = client.get("/health")
        assert plain.status_code == 200
        assert plain.headers["x-content-type-options"] == "nosniff"
        assert plain.headers["x-frame-options"] == "DENY"
        assert plain.headers["referrer-policy"] == "strict-origin-when-cross-origin"
        assert "camera=()" in plain.headers["permissions-policy"]
        assert "frame-ancestors 'none'" in plain.headers["content-security-policy"]
        assert plain.headers["cache-control"] == "no-store"
        assert "strict-transport-security" not in plain.headers

        secure = client.get("/health", headers={"X-Forwarded-Proto": "https"})
        assert secure.status_code == 200
        assert "max-age=31536000" in secure.headers["strict-transport-security"]


def test_oversized_upload_rejected_with_bounded_read(tmp_path: Path) -> None:
    settings = Settings(access_code="code-123", allow_local=True, tmpdir=str(tmp_path))
    app = create_app(settings, gemma_factory=None)
    oversized = b"\x89PNG" + (b"0" * (MAX_IMAGE_BYTES + 16))
    with TestClient(app) as client:
        resp = client.post(
            "/scan",
            headers={"X-Access-Code": "code-123"},
            data={"url": "http://127.0.0.1:9999/"},
            files=[("image", ("huge.png", oversized, "image/png"))],
        )
        assert resp.status_code == 413
        assert resp.json()["error"]["code"] == "file_too_large"


def test_unknown_run_image_fails_closed_404_and_model_header_validated(tmp_path: Path) -> None:
    seen_models: list[str] = []

    def tracking_factory(_auth, s: Settings):
        seen_models.append(s.gemma_model)
        return None

    settings = Settings(access_code="code-123", allow_local=True, tmpdir=str(tmp_path))
    app = create_app(settings, gemma_factory=tracking_factory)
    png = _png_bytes()

    with TestClient(app) as client:
        # Unknown run_id immediately returns 404 before touching disk
        missing_img = client.get(
            "/audits/deadbeefdeadbeefdeadbeefdeadbeef/images/0123456789abcdef0123456789abcdef.png",
            headers={"X-Access-Code": "code-123"},
        )
        assert missing_img.status_code == 404

        # Path traversal in run_id
        trav = client.get(
            "/audits/..%2F..%2Fetc/images/passwd",
            headers={"X-Access-Code": "code-123"},
        )
        assert trav.status_code == 404

        # Non-Gemma-4 model header rejected strictly with 422
        bad_model = client.post(
            "/scan",
            headers={"X-Access-Code": "code-123", "X-Gemma-Model": "gemini-2.5-flash"},
            data={"url": "http://127.0.0.1:1/"},
            files=[("image", ("d.png", png, "image/png"))],
        )
        assert bad_model.status_code == 422
        assert bad_model.json()["error"]["code"] == "invalid_data"
        assert seen_models == []


def test_store_ttl_cleanup_deletes_disk_files_and_ram_entries(tmp_path: Path) -> None:
    now = [1000.0]
    store = MemoryStore(base_dir=tmp_path, ttl_seconds=60, clock=lambda: now[0])
    scan_id = store.new_run_id()
    fname = store.save_run_file(scan_id, _png_bytes(), ext="png")
    saved_path = store.get_run_file_path(scan_id, fname)
    assert saved_path is not None and saved_path.is_file()

    scan = ScanResponse(
        scan_id=scan_id,
        url="https://example.com",
        screenshot_image=fname,
        controls=[
            Control(
                id=1,
                role="button",
                name="OK",
                box=Box(x=0, y=0, w=20, h=20),
                locator="#ok",
                tag="button",
            )
        ],
    )
    store.save_scan(scan, owner_hash="f" * 64)

    now[0] = 1061.0
    removed = store.cleanup_expired()
    assert removed == 1
    assert store.get_scan_record(scan_id) is None
    assert not saved_path.exists()


def test_dockerfile_single_worker_and_pinned_playwright_image() -> None:
    dockerfile = (Path(__file__).resolve().parents[2] / "backend" / "Dockerfile").read_text(
        encoding="utf-8"
    )
    assert "FROM mcr.microsoft.com/playwright/python:v1.66.1-noble" in dockerfile
    assert "--workers 1" in dockerfile
