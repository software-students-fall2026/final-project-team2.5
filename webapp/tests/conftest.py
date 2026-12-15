import pytest
from unittest.mock import MagicMock


# makes sure db can be tested w out faulty test (pull_request) error
@pytest.fixture(autouse=True)
def mock_db(monkeypatch):
    monkeypatch.setattr("app.images", MagicMock())
    monkeypatch.setattr("app.fs", MagicMock())
