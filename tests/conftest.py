from __future__ import annotations

import pytest

from drawmentor.config import get_settings


@pytest.fixture(autouse=True)
def force_mock_provider(monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "mock")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
