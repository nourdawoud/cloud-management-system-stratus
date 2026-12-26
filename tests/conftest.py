import pytest
from cms.config import Config


@pytest.fixture(autouse=True)
def no_sampler(monkeypatch):
    monkeypatch.setattr(Config, "START_SAMPLER", False)
