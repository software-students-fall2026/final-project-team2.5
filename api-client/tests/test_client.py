from unittest.mock import MagicMock, patch

import pytest
import requests

from imagscii_client import convert_image


def _response(content):
    fake = MagicMock()
    fake.content = content
    fake.raise_for_status = MagicMock()
    return fake


def test_convert_image_posts_to_given_base_url():
    with patch("imagscii_client.requests.post", return_value=_response(b"img")) as post:
        result = convert_image(b"raw", 16, 8, base_url="https://example.test/")
    assert result == b"img"
    assert post.call_args.args[0] == "https://example.test/create/16/8"
    assert post.call_args.kwargs["files"]["file"][1] == b"raw"
    assert post.call_args.kwargs["timeout"] == 60


def test_convert_image_uses_env_base_url(monkeypatch):
    monkeypatch.setenv("IMAGSCII_BASE_URL", "https://env.test/")
    with patch("imagscii_client.requests.post", return_value=_response(b"ok")) as post:
        convert_image(b"raw", 12, 4)
    assert post.call_args.args[0] == "https://env.test/create/12/4"


def test_convert_image_uses_default_base_url(monkeypatch):
    monkeypatch.delenv("IMAGSCII_BASE_URL", raising=False)
    with patch("imagscii_client.requests.post", return_value=_response(b"ok")) as post:
        convert_image(b"raw", 16, 8)
    assert post.call_args.args[0] == "https://imagscii.com/create/16/8"


def test_convert_image_rejects_empty_body():
    with patch("imagscii_client.requests.post", return_value=_response(b"")):
        with pytest.raises(RuntimeError, match="empty image"):
            convert_image(b"raw", 16, 8, base_url="https://example.test")


def test_convert_image_wraps_http_errors():
    fake = MagicMock()
    fake.raise_for_status.side_effect = requests.HTTPError("500 Server Error")
    with patch("imagscii_client.requests.post", return_value=fake):
        with pytest.raises(RuntimeError, match="Imagscii request failed"):
            convert_image(b"raw", 16, 8, base_url="https://example.test")