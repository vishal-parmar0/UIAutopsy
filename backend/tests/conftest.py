"""Shared pytest fixtures for the UIAutopsy backend test suite."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def default_settings() -> Settings:
    """Return isolated default settings without reading environment secrets."""
    return Settings()


@pytest.fixture
def client(default_settings: Settings) -> Iterator[TestClient]:
    """Provide a FastAPI TestClient wired to default Phase 1 settings."""
    app = create_app(settings=default_settings)
    with TestClient(app) as test_client:
        yield test_client
