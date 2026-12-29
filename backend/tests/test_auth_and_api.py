"""Phase 3 tests for auth, ownership, CORS, security headers, errors, store, and uploads."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import BaseModel

from app.browser.run import BrowserError
from app.config import Settings, parse_origins
from app.deps import AuthContext, assert_owner, require_read_auth, require_write_auth
from app.errors import ApiErrorException
from app.main import create_app
from app.models import Audit, AuditCreateRequest, ScanJobStatus, ScanResponse
from app.security import RateLimiter, compute_owner_hash
from app.services.uploads import validate_code_files, validate_design_images, validate_image_upload
from app.store import MemoryStore


def _make_png_bytes(width: int = 8, height: int = 8) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), (212, 93, 71)).save(buf, format="PNG")
    return buf.getvalue()


class _EchoPayload(BaseModel):
    value: int


def _attach_test_probe_routes(app: FastAPI, store: MemoryStore) -> None:
    """Attach test-only probe routes to exercise Phase 3 dependencies without fake app routes."""

    @app.post("/_test/write")
    async def test_write(
        payload: _EchoPayload,
        auth: AuthContext = Depends(require_write_auth),
    ) -> dict[str, object]:
        return {"mode": auth.mode, "value": payload.value}

    @app.get("/_test/read/{run_id}")
    async def test_read(
        run_id: str,
        auth: AuthContext = Depends(require_read_auth),
    ) -> dict[str, str]:
        expected_owner = store.get_run_owner(run_id)
        if expected_owner is None:
            raise ApiErrorException(404, "scan_not_found", "Scan not found.")
        assert_owner(auth, expected_owner)
        return {"run_id": run_id, "mode": auth.mode}

    @app.get("/_test/empty-owner")
    async def test_empty_owner(auth: AuthContext = Depends(require_read_auth)) -> dict[str, str]:
        assert_owner(auth, "")
        return {"ok": "unreachable"}

    @app.get("/_test/boom")
    async def test_boom() -> None:
        raise RuntimeError("sensitive internal stack detail")


class _UnavailableBrowserStub:
    """Lightweight stub so Phase 3 auth/API unit tests do not spawn Chromium."""

    @property
    def is_ready(self) -> bool:
        return False

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None

    async def take_health_screenshot(self) -> bytes:
        raise BrowserError("browser_unavailable", "Browser stub unavailable.")


def test_security_headers_and_health_probe_honesty(tmp_path: Path) -> None:
    store = MemoryStore(base_dir=tmp_path)
    settings = Settings(frontend_origins=("https://app.example.com",))
    app = create_app(settings=settings, store=store, browser=_UnavailableBrowserStub())

    assert store.try_acquire_slot("job-1") is True
    with TestClient(app) as client:
        default_res = client.get("/health")
        probe_res = client.get("/health?probe=true")

    assert default_res.status_code == 200
    assert default_res.headers["x-content-type-options"] == "nosniff"
    assert default_res.headers["x-frame-options"] == "DENY"
    assert default_res.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "camera=()" in default_res.headers["permissions-policy"]
    assert (
        default_res.headers["content-security-policy"]
        == "default-src 'none'; frame-ancestors 'none'"
    )
    assert default_res.json()["browser_ready"] is False
    assert default_res.json()["screenshot_ok"] is None
    assert default_res.json()["busy"] is True

    assert probe_res.status_code == 503
    assert probe_res.json()["error"]["code"] == "browser_unavailable"
    store.release_slot("job-1")


def test_cors_restricts_origins_and_rejects_wildcard() -> None:
    with pytest.raises(ValueError, match="wildcard"):
        parse_origins("*")
    with pytest.raises(ValueError, match="wildcard"):
        Settings(frontend_origins=("*",))

    app = create_app(
        settings=Settings(frontend_origins=("https://ui.example.com",)),
        browser=_UnavailableBrowserStub(),
    )
    with TestClient(app) as client:
        allowed = client.options(
            "/health",
            headers={
                "Origin": "https://ui.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        blocked = client.options(
            "/health",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )

    assert allowed.headers.get("access-control-allow-origin") == "https://ui.example.com"
    assert allowed.headers.get("access-control-allow-credentials") != "true"
    assert "access-control-allow-origin" not in blocked.headers


def test_auth_code_legacy_alias_byok_and_secret_repr(tmp_path: Path) -> None:
    store = MemoryStore(base_dir=tmp_path)
    settings = Settings(access_code="correct-code")
    app = create_app(
        settings=settings, store=store, browser=_UnavailableBrowserStub()
    )
    _attach_test_probe_routes(app, store)

    ctx = AuthContext(mode="user_key", owner_hash="abc", gemma_key="super-secret-byok-key")
    assert "super-secret-byok-key" not in repr(ctx)

    with TestClient(app) as client:
        missing = client.post("/_test/write", json={"value": 1})
        assert missing.status_code == 401
        assert missing.json()["error"]["code"] == "wrong_code"

        wrong = client.post(
            "/_test/write", json={"value": 1}, headers={"X-Access-Code": "nope"}
        )
        assert wrong.status_code == 401
        assert wrong.json()["error"]["code"] == "wrong_code"

        ok_primary = client.post(
            "/_test/write", json={"value": 2}, headers={"X-Access-Code": "correct-code"}
        )
        assert ok_primary.status_code == 200
        assert ok_primary.json() == {"mode": "code", "value": 2}

        ok_legacy = client.post(
            "/_test/write",
            json={"value": 3},
            headers={"X-Access-Password": "correct-code"},
        )
        assert ok_legacy.status_code == 200
        assert ok_legacy.json() == {"mode": "code", "value": 3}

        bad_byok = client.post(
            "/_test/write",
            json={"value": 4},
            headers={"X-User-Gemma-Key": "too-short"},
        )
        assert bad_byok.status_code == 401
        assert bad_byok.json()["error"]["code"] == "invalid_key"

        # BYOK takes precedence even when an invalid access code is also sent.
        ok_byok = client.post(
            "/_test/write",
            json={"value": 5},
            headers={
                "X-Access-Code": "wrong",
                "X-User-Gemma-Key": "visitor-gemma-key-12345",
            },
        )
        assert ok_byok.status_code == 200
        assert ok_byok.json() == {"mode": "user_key", "value": 5}


def test_access_code_returns_503_when_server_unconfigured(tmp_path: Path) -> None:
    store = MemoryStore(base_dir=tmp_path)
    app = create_app(
        settings=Settings(access_code=""),
        store=store,
        browser=_UnavailableBrowserStub(),
    )
    _attach_test_probe_routes(app, store)

    with TestClient(app) as client:
        res = client.post(
            "/_test/write", json={"value": 1}, headers={"X-Access-Code": "anything"}
        )
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "server_misconfigured"


def test_byok_https_enforcement_and_proxy_proto(tmp_path: Path) -> None:
    store = MemoryStore(base_dir=tmp_path)
    settings = Settings(require_https_for_byok=True, trust_proxy_headers=True)
    app = create_app(
        settings=settings, store=store, browser=_UnavailableBrowserStub()
    )
    _attach_test_probe_routes(app, store)

    with TestClient(app, base_url="http://api.example.com") as http_client:
        plain = http_client.post(
            "/_test/write",
            json={"value": 1},
            headers={"X-User-Gemma-Key": "visitor-gemma-key-12345"},
        )
        assert plain.status_code == 400
        assert plain.json()["error"]["code"] == "insecure_transport"

        spoofed = http_client.post(
            "/_test/write",
            json={"value": 1},
            headers={
                "X-User-Gemma-Key": "visitor-gemma-key-12345",
                "X-Forwarded-Proto": "https, http",
            },
        )
        assert spoofed.status_code == 400

        proxied_https = http_client.post(
            "/_test/write",
            json={"value": 1},
            headers={
                "X-User-Gemma-Key": "visitor-gemma-key-12345",
                "X-Forwarded-Proto": "https",
            },
        )
        assert proxied_https.status_code == 200

    with TestClient(app, base_url="https://api.example.com") as https_client:
        direct_https = https_client.post(
            "/_test/write",
            json={"value": 1},
            headers={"X-User-Gemma-Key": "visitor-gemma-key-12345"},
        )
        assert direct_https.status_code == 200


def test_ownership_isolation_404_scan_not_found_and_error_envelopes(tmp_path: Path) -> None:
    store = MemoryStore(base_dir=tmp_path)
    settings = Settings(access_code="server-code")
    app = create_app(
        settings=settings, store=store, browser=_UnavailableBrowserStub()
    )
    _attach_test_probe_routes(app, store)

    owner_hash = compute_owner_hash(store.owner_secret, "code", "server-code")
    run_id = store.new_run_id()
    store.save_scan(
        ScanResponse(
            scan_id=run_id,
            url="https://example.com",
            screenshot_image="0123456789abcdef0123456789abcdef.png",
        ),
        owner_hash=owner_hash,
    )

    with TestClient(app, raise_server_exceptions=False) as client:
        # Owner succeeds
        ok = client.get(f"/_test/read/{run_id}", headers={"X-Access-Code": "server-code"})
        assert ok.status_code == 200

        # Different BYOK owner denied with 403 owner_mismatch
        denied = client.get(
            f"/_test/read/{run_id}",
            headers={"X-User-Gemma-Key": "different-visitor-key"},
        )
        assert denied.status_code == 403
        assert denied.json()["error"]["code"] == "owner_mismatch"

        # Fail-closed even when expected hash is empty
        empty_owner = client.get(
            "/_test/empty-owner", headers={"X-Access-Code": "server-code"}
        )
        assert empty_owner.status_code == 403
        assert empty_owner.json()["error"]["code"] == "owner_mismatch"

        # Phase 0 decision #3: scan_not_found standardized on HTTP 404
        missing = client.get(
            f"/_test/read/{store.new_run_id()}",
            headers={"X-Access-Code": "server-code"},
        )
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == "scan_not_found"

        # Validation error normalized
        invalid = client.post(
            "/_test/write",
            json={"value": "not-an-int"},
            headers={"X-Access-Code": "server-code"},
        )
        assert invalid.status_code == 422
        assert invalid.json()["error"]["code"] == "invalid_data"

        # Unhandled error never leaks internal details
        boom = client.get("/_test/boom")
        assert boom.status_code == 500
        assert boom.json() == {
            "error": {
                "code": "internal_error",
                "message": "An unexpected server error occurred.",
            }
        }
        assert "sensitive internal stack detail" not in boom.text


def test_rate_limiting_respects_trust_proxy_headers(tmp_path: Path) -> None:
    store = MemoryStore(base_dir=tmp_path)

    # Untrusted proxy headers: spoofed X-Forwarded-For cannot bypass limit
    untrusted_app = create_app(
        settings=Settings(access_code="code", trust_proxy_headers=False),
        store=store,
        browser=_UnavailableBrowserStub(),
        write_limiter=RateLimiter(max_requests=1, window_seconds=60),
    )
    _attach_test_probe_routes(untrusted_app, store)
    with TestClient(untrusted_app) as client:
        r1 = client.post(
            "/_test/write",
            json={"value": 1},
            headers={"X-Access-Code": "code", "X-Forwarded-For": "1.1.1.1"},
        )
        r2 = client.post(
            "/_test/write",
            json={"value": 2},
            headers={"X-Access-Code": "code", "X-Forwarded-For": "2.2.2.2"},
        )
    assert r1.status_code == 200
    assert r2.status_code == 429
    assert r2.json()["error"]["code"] == "rate_limited"

    # Trusted proxy headers: distinct rightmost client IPs get separate buckets
    trusted_app = create_app(
        settings=Settings(access_code="code", trust_proxy_headers=True),
        store=store,
        browser=_UnavailableBrowserStub(),
        write_limiter=RateLimiter(max_requests=1, window_seconds=60),
    )
    _attach_test_probe_routes(trusted_app, store)
    with TestClient(trusted_app) as client:
        a1 = client.post(
            "/_test/write",
            json={"value": 1},
            headers={"X-Access-Code": "code", "X-Forwarded-For": "9.9.9.9, 198.51.100.1"},
        )
        a2 = client.post(
            "/_test/write",
            json={"value": 2},
            headers={"X-Access-Code": "code", "X-Forwarded-For": "8.8.8.8, 198.51.100.1"},
        )
        b1 = client.post(
            "/_test/write",
            json={"value": 3},
            headers={"X-Access-Code": "code", "X-Forwarded-For": "198.51.100.2"},
        )
    assert a1.status_code == 200
    assert a2.status_code == 429
    assert b1.status_code == 200


def test_memory_store_slot_ttl_and_file_guards(tmp_path: Path) -> None:
    now = [1000.0]
    store = MemoryStore(base_dir=tmp_path, ttl_seconds=60, clock=lambda: now[0])
    run_id = store.new_run_id()
    audit_id = store.new_run_id()

    # Shared concurrency slot
    assert store.try_acquire_slot(audit_id) is True
    assert store.try_acquire_slot("other-job") is False
    store.release_slot("other-job")
    assert store.is_busy() is True

    # File save/read and traversal rejection
    saved_name = store.save_run_file(run_id, _make_png_bytes(), ext="png")
    path = store.get_run_file_path(run_id, saved_name)
    assert path is not None and path.is_file()
    assert store.get_run_file_path(run_id, "../../etc/passwd") is None
    assert store.get_run_file_path("../escape", saved_name) is None

    store.save_scan_job(ScanJobStatus(scan_id=run_id, state="running", progress=10), "owner-1")
    store.save_audit(Audit(id=audit_id, url="https://example.com", state="running"), run_id, "owner-1")

    # Active slot is exempt from expiry; inactive run_id expires cleanly.
    now[0] = 1070.0
    removed = store.cleanup_expired()
    assert removed == 1
    assert store.get_scan_job_with_owner(run_id) is None
    assert store.get_audit_record(audit_id) is not None

    # After slot release, expired audit cleans up on next sweep.
    store.release_slot(audit_id)
    assert store.is_busy() is False
    assert store.get_audit_record(audit_id) is None
    store.delete_run_files(run_id)
    assert store.get_run_file_path(run_id, saved_name) is None


def test_upload_validators_and_request_schemas() -> None:
    png = _make_png_bytes()
    img = validate_image_upload(png, "../design.png")
    assert img.filename == "design.png"
    assert img.format == "PNG"

    with pytest.raises(ApiErrorException) as empty_exc:
        validate_image_upload(b"", "empty.png")
    assert empty_exc.value.status_code == 400

    with pytest.raises(ApiErrorException) as big_exc:
        validate_image_upload(png, "big.png", max_bytes=10)
    assert big_exc.value.status_code == 413

    with pytest.raises(ApiErrorException) as bad_exc:
        validate_image_upload(b"not an image", "fake.png")
    assert bad_exc.value.status_code == 422

    with pytest.raises(ApiErrorException) as count_exc:
        validate_design_images([(f"{i}.png", png) for i in range(6)])
    assert count_exc.value.status_code == 422

    code_ok = validate_code_files([("../src/app.tsx", b"export const x = 1;")])
    assert code_ok[0].filename == "app.tsx"

    with pytest.raises(ApiErrorException) as ext_exc:
        validate_code_files([("payload.exe", b"MZ")])
    assert ext_exc.value.status_code == 422

    with pytest.raises(ApiErrorException) as utf_exc:
        validate_code_files([("bad.js", b"\xff\xfe")])
    assert utf_exc.value.status_code == 422

    req = AuditCreateRequest(scan_id="0123456789abcdef", control_ids=[1, 2])
    assert req.control_ids == [1, 2]
    with pytest.raises(Exception):
        AuditCreateRequest(scan_id="0123456789abcdef", control_ids=[])
