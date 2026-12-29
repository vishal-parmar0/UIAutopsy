"""Ephemeral in-memory run store with temp-disk file helpers, TTL sweep, and slot guard."""

from __future__ import annotations

import re
import secrets
import shutil
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from app.config import RUN_TTL_SECONDS
from app.models import Audit, ScanJobStatus, ScanResponse
from app.security import is_safe_image_name

_HEX_RUN_ID_RE = re.compile(r"^[a-f0-9]{16,64}$")
_ALLOWED_EXTS: frozenset[str] = frozenset({"png", "jpg", "jpeg", "webp"})


@dataclass
class ScanRecord:
    """Metadata-only scan record; raw screenshot bytes are not retained in RAM."""

    scan: ScanResponse
    owner_hash: str
    requirements: str = ""
    design_image_names: tuple[str, ...] = ()
    created_at: float = field(default_factory=time.time)


@dataclass
class AuditRecord:
    audit: Audit
    scan_id: str
    owner_hash: str
    created_at: float = field(default_factory=time.time)


@dataclass
class _ScanJobEntry:
    status: ScanJobStatus
    owner_hash: str
    created_at: float


class MemoryStore:
    """Thread-safe ephemeral store scoped to one FastAPI worker process."""

    def __init__(
        self,
        *,
        base_dir: str | Path | None = None,
        ttl_seconds: int = RUN_TTL_SECONDS,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.owner_secret: bytes = secrets.token_bytes(32)
        self.ttl_seconds = ttl_seconds
        self._clock = clock if clock is not None else time.time
        parent = Path(base_dir) if base_dir is not None else Path("/tmp")
        self.base_dir = (parent / "uiautopsy").resolve()
        self._lock = threading.Lock()
        self._scans: dict[str, ScanRecord] = {}
        self._scan_jobs: dict[str, _ScanJobEntry] = {}
        self._audits: dict[str, AuditRecord] = {}
        self._active_slot_id: str | None = None

    def new_run_id(self) -> str:
        return secrets.token_hex(16)

    @property
    def active_slot_id(self) -> str | None:
        with self._lock:
            return self._active_slot_id

    def is_busy(self) -> bool:
        with self._lock:
            return self._active_slot_id is not None

    def try_acquire_slot(self, job_id: str) -> bool:
        """Acquire the single shared concurrency slot across scans, audits, and retests."""
        if not job_id:
            raise ValueError("job_id must be non-empty.")
        with self._lock:
            if self._active_slot_id is not None:
                return False
            self._active_slot_id = job_id
            return True

    def release_slot(self, job_id: str) -> None:
        """Release the shared slot only if held by job_id."""
        with self._lock:
            if self._active_slot_id == job_id:
                self._active_slot_id = None

    def save_scan(
        self,
        scan: ScanResponse,
        owner_hash: str,
        *,
        requirements: str = "",
        design_image_names: tuple[str, ...] = (),
    ) -> None:
        with self._lock:
            self._cleanup_expired_locked()
            self._scans[scan.scan_id] = ScanRecord(
                scan=scan,
                owner_hash=owner_hash,
                requirements=requirements,
                design_image_names=design_image_names,
                created_at=self._clock(),
            )

    def get_scan_record(self, scan_id: str) -> ScanRecord | None:
        with self._lock:
            self._cleanup_expired_locked()
            return self._scans.get(scan_id)

    def save_scan_job(self, status: ScanJobStatus, owner_hash: str) -> None:
        with self._lock:
            self._cleanup_expired_locked()
            self._scan_jobs[status.scan_id] = _ScanJobEntry(
                status=status,
                owner_hash=owner_hash,
                created_at=self._clock(),
            )

    def get_scan_job_with_owner(self, scan_id: str) -> tuple[ScanJobStatus, str] | None:
        with self._lock:
            self._cleanup_expired_locked()
            entry = self._scan_jobs.get(scan_id)
            return (entry.status, entry.owner_hash) if entry is not None else None

    def save_audit(self, audit: Audit, scan_id: str, owner_hash: str) -> None:
        with self._lock:
            self._cleanup_expired_locked()
            self._audits[audit.id] = AuditRecord(
                audit=audit,
                scan_id=scan_id,
                owner_hash=owner_hash,
                created_at=self._clock(),
            )

    def get_audit_record(self, audit_id: str) -> AuditRecord | None:
        with self._lock:
            self._cleanup_expired_locked()
            return self._audits.get(audit_id)

    def get_run_owner(self, run_id: str) -> str | None:
        with self._lock:
            self._cleanup_expired_locked()
            if run_id in self._audits:
                return self._audits[run_id].owner_hash
            if run_id in self._scans:
                return self._scans[run_id].owner_hash
            if run_id in self._scan_jobs:
                return self._scan_jobs[run_id].owner_hash
            return None

    def _run_dir(self, run_id: str) -> Path | None:
        if not _HEX_RUN_ID_RE.fullmatch(run_id):
            return None
        candidate = (self.base_dir / run_id).resolve()
        if candidate.parent != self.base_dir:
            return None
        return candidate

    def save_run_file(self, run_id: str, data: bytes, ext: str = "png") -> str:
        """Persist bytes under <tmpdir>/uiautopsy/<run_id>/<hex>.<ext> safely."""
        normalized_ext = ext.lower().lstrip(".")
        if normalized_ext not in _ALLOWED_EXTS:
            raise ValueError(f"Unsupported image extension: {ext!r}")
        run_dir = self._run_dir(run_id)
        if run_dir is None:
            raise ValueError("Invalid run_id format.")
        run_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{secrets.token_hex(16)}.{normalized_ext}"
        target = (run_dir / filename).resolve()
        if target.parent != run_dir:
            raise ValueError("Resolved file path escapes run directory.")
        target.write_bytes(data)
        return filename

    def get_run_file_path(self, run_id: str, name: str) -> Path | None:
        """Return a safe resolved file path or None if invalid/missing."""
        if not is_safe_image_name(name):
            return None
        run_dir = self._run_dir(run_id)
        if run_dir is None:
            return None
        candidate = (run_dir / name).resolve()
        if candidate.parent != run_dir or not candidate.is_file():
            return None
        return candidate

    def delete_run_files(self, run_id: str) -> None:
        run_dir = self._run_dir(run_id)
        if run_dir is not None and run_dir.exists():
            shutil.rmtree(run_dir, ignore_errors=True)

    def cleanup_expired(self) -> int:
        with self._lock:
            return self._cleanup_expired_locked()

    def _cleanup_expired_locked(self) -> int:
        cutoff = self._clock() - self.ttl_seconds
        active = self._active_slot_id
        removed = 0

        for run_id, rec in list(self._scans.items()):
            if rec.created_at <= cutoff and run_id != active:
                del self._scans[run_id]
                self.delete_run_files(run_id)
                removed += 1

        for run_id, entry in list(self._scan_jobs.items()):
            if entry.created_at <= cutoff and run_id != active:
                del self._scan_jobs[run_id]
                removed += 1

        for run_id, rec in list(self._audits.items()):
            if rec.created_at <= cutoff and run_id != active:
                del self._audits[run_id]
                self.delete_run_files(run_id)
                removed += 1

        return removed
