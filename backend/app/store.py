from __future__ import annotations

import secrets
import shutil
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from app.config import RUN_TTL_SECONDS, TEMP_DIR
from app.models import Audit, Control, Plan, ScanJobStatus
from app.security import is_safe_image_name


@dataclass
class ScanRecord:
    scan_id: str
    url: str
    page_title: str
    screenshot_bytes: bytes | None
    screenshot_image: str | None
    design_image_bytes: bytes
    requirements: str
    viewport_width: int
    viewport_height: int
    controls: list[Control]
    omitted_controls: int
    plans: list[Plan]
    missing: list[str]
    gemma_available: bool
    warning: str | None
    controls_note: str | None
    owner_hash: str = ""
    design_images_bytes: list[bytes] = field(default_factory=list)
    slice_images: list[dict] = field(default_factory=list)
    section: str = "full"
    batch_offset: int = 0
    created_at: float = field(default_factory=time.time)


@dataclass
class AuditRecord:
    audit: Audit
    scan_id: str
    owner_hash: str = ""
    created_at: float = field(default_factory=time.time)


class MemoryStore:
    """In-memory run state + temp-disk screenshots with 1-hour TTL."""

    def __init__(self, base_dir: Path = TEMP_DIR, ttl_seconds: int = RUN_TTL_SECONDS) -> None:
        self.base_dir = base_dir
        self.ttl_seconds = ttl_seconds
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self.owner_secret: bytes = secrets.token_bytes(32)
        self._scans: dict[str, ScanRecord] = {}
        self._scan_jobs: dict[str, tuple[ScanJobStatus, str, float]] = {}
        self._audits: dict[str, AuditRecord] = {}
        self._audit_lock = threading.Lock()
        self._active_audit_id: str | None = None

    def new_id(self) -> str:
        return secrets.token_hex(16)

    def _run_dir(self, run_id: str) -> Path:
        safe_id = secrets.token_hex(0) + "".join(c for c in run_id if c in "0123456789abcdef")
        path = (self.base_dir / safe_id).resolve()
        if self.base_dir.resolve() not in path.parents:
            raise ValueError("Invalid run directory.")
        path.mkdir(parents=True, exist_ok=True)
        return path

    def save_image(self, run_id: str, data: bytes, ext: str = "png") -> str:
        clean_ext = ext.lower().lstrip(".")
        if clean_ext not in {"png", "jpg", "jpeg", "webp"}:
            clean_ext = "png"
        filename = f"{secrets.token_hex(16)}.{clean_ext}"
        target = self._run_dir(run_id) / filename
        target.write_bytes(data)
        return filename

    def get_image_path(self, run_id: str, filename: str) -> Path | None:
        if not is_safe_image_name(filename):
            return None
        if not all(c in "0123456789abcdef" for c in run_id) or len(run_id) < 16:
            return None
        base = (self.base_dir / run_id).resolve()
        target = (base / filename).resolve()
        if base not in target.parents or not target.is_file():
            return None
        return target

    def save_scan(self, record: ScanRecord) -> None:
        self.cleanup_expired()
        with self._lock:
            self._scans[record.scan_id] = record

    def get_scan(self, scan_id: str) -> ScanRecord | None:
        self.cleanup_expired()
        with self._lock:
            return self._scans.get(scan_id)

    def save_scan_job(self, status: ScanJobStatus, owner_hash: str = "") -> None:
        self.cleanup_expired()
        with self._lock:
            self._scan_jobs[status.scan_id] = (status.model_copy(deep=True), owner_hash, time.time())

    def get_scan_job(self, scan_id: str) -> ScanJobStatus | None:
        self.cleanup_expired()
        with self._lock:
            item = self._scan_jobs.get(scan_id)
            return item[0].model_copy(deep=True) if item else None

    def get_scan_job_with_owner(self, scan_id: str) -> tuple[ScanJobStatus, str] | None:
        self.cleanup_expired()
        with self._lock:
            item = self._scan_jobs.get(scan_id)
            return (item[0].model_copy(deep=True), item[1]) if item else None

    def update_scan_job(self, scan_id: str, updater) -> ScanJobStatus | None:
        with self._lock:
            item = self._scan_jobs.get(scan_id)
            if item is None:
                return None
            status, owner_hash, created_at = item
            updater(status)
            self._scan_jobs[scan_id] = (status, owner_hash, created_at)
            return status.model_copy(deep=True)

    def try_acquire_audit_slot(self, audit_id: str) -> bool:
        with self._audit_lock:
            if self._active_audit_id is not None:
                return False
            self._active_audit_id = audit_id
            return True

    def release_audit_slot(self, audit_id: str) -> None:
        with self._audit_lock:
            if self._active_audit_id == audit_id:
                self._active_audit_id = None

    def get_active_audit_id(self) -> str | None:
        with self._audit_lock:
            return self._active_audit_id

    def save_audit(self, record: AuditRecord) -> None:
        with self._lock:
            self._audits[record.audit.id] = record

    def get_audit(self, audit_id: str) -> Audit | None:
        self.cleanup_expired()
        with self._lock:
            rec = self._audits.get(audit_id)
            return rec.audit.model_copy(deep=True) if rec else None

    def get_audit_record(self, audit_id: str) -> AuditRecord | None:
        self.cleanup_expired()
        with self._lock:
            rec = self._audits.get(audit_id)
            if rec is None:
                return None
            return AuditRecord(
                audit=rec.audit.model_copy(deep=True),
                scan_id=rec.scan_id,
                owner_hash=rec.owner_hash,
                created_at=rec.created_at,
            )

    def get_run_owner_hash(self, run_id: str) -> str | None:
        with self._lock:
            srec = self._scans.get(run_id)
            if srec is not None:
                return srec.owner_hash
            arec = self._audits.get(run_id)
            if arec is not None:
                return arec.owner_hash
            return None

    def update_audit(self, audit_id: str, updater) -> Audit | None:
        with self._lock:
            rec = self._audits.get(audit_id)
            if rec is None:
                return None
            updater(rec.audit)
            return rec.audit.model_copy(deep=True)

    def cleanup_expired(self) -> None:
        cutoff = time.time() - self.ttl_seconds
        expired_ids: list[str] = []
        with self._lock:
            for sid, srec in list(self._scans.items()):
                if srec.created_at < cutoff:
                    expired_ids.append(sid)
                    self._scans.pop(sid, None)
            for jid, (_st, _oh, created_at) in list(self._scan_jobs.items()):
                if created_at < cutoff:
                    self._scan_jobs.pop(jid, None)
            for aid, arec in list(self._audits.items()):
                if arec.created_at < cutoff and aid != self._active_audit_id:
                    expired_ids.append(aid)
                    self._audits.pop(aid, None)
        for rid in expired_ids:
            self.delete_run_files(rid)

    def delete_run_files(self, run_id: str) -> None:
        if all(c in "0123456789abcdef" for c in run_id) and len(run_id) >= 16:
            path = (self.base_dir / run_id).resolve()
            if self.base_dir.resolve() in path.parents and path.exists():
                shutil.rmtree(path, ignore_errors=True)
