from __future__ import annotations

from drawmentor.dependencies import get_model_provider
from drawmentor.model_provider import MockModelProvider


def test_model_provider_defaults_to_mock() -> None:
    assert isinstance(get_model_provider(), MockModelProvider)
