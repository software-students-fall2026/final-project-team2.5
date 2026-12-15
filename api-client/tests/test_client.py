from unittest.mock import MagicMock, patch

import pytest
import requests

from imagscii_client import convert_image


def make_response(content):
    response = MagicMock()
    response.content = content
    return response


def test_successful_conversion():
    with patch(
        "imagscii_client.requests.post",
        return_value=make_response(b"converted"),
    ) as mock_post:

        result = convert_image(b"image", 16, 8)

    assert result == b"converted"
    mock_post.assert_called_once()


def test_custom_base_url():
    with patch(
        "imagscii_client.requests.post",
        return_value=make_response(b"converted"),
    ) as mock_post:

        convert_image(
            b"image",
            16,
            8,
            base_url="http://localhost:5002",
        )

    assert mock_post.call_args.args[0] == (
        "http://localhost:5002/create/16/8"
    )


def test_environment_base_url(monkeypatch):
    monkeypatch.setenv(
        "IMAGSCII_BASE_URL",
        "https://example.test",
    )

    with patch(
        "imagscii_client.requests.post",
        return_value=make_response(b"converted"),
    ) as mock_post:

        convert_image(b"image", 16, 8)

    assert mock_post.call_args.args[0] == (
        "https://example.test/create/16/8"
    )


def test_empty_response():
    with patch(
        "imagscii_client.requests.post",
        return_value=make_response(b""),
    ):
        with pytest.raises(RuntimeError):
            convert_image(b"image", 16, 8)


def test_connection_error():
    with patch(
        "imagscii_client.requests.post",
        side_effect=requests.ConnectionError(
            "Connection failed"
        ),
    ):
        with pytest.raises(
            RuntimeError,
            match="Imagscii request failed",
        ):
            convert_image(b"image", 16, 8)


def test_http_error():
    response = make_response(b"")
    response.raise_for_status.side_effect = (
        requests.HTTPError("500 Server Error")
    )

    with patch(
        "imagscii_client.requests.post",
        return_value=response,
    ):
        with pytest.raises(RuntimeError):
            convert_image(b"image", 16, 8)