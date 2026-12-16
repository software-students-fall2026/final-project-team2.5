import pytest
from unittest.mock import MagicMock


# makes sure db can be tested w out faulty test (pull_request) error
# aka, tests don't touch real database
@pytest.fixture(autouse=True)
def mock_db(monkeypatch):
    monkeypatch.setattr("app.images", MagicMock())
    monkeypatch.setattr("app.fs", MagicMock())
    monkeypatch.setattr("app.users", MagicMock())
