"""Unit tests for the HTTP boundary between the two subsystems."""

from unittest.mock import Mock, patch

import pytest
import requests

from conversion_service import (
    ConversionError,
    ConversionRejected,
    ConversionResult,
    ConversionTimeout,
    convert_image,
)

JPEG = b"\xff\xd8\xffconverted"
PNG = b"\x89PNG\r\n\x1a\nconverted"


def make_response(data, status=200):
    """Create a mocked HTTP response with the requested status and body."""
    response = Mock(spec=requests.Response)
    response.content = data
    response.status_code = status
    if status >= 400:
        response.raise_for_status.side_effect = requests.HTTPError(str(status))
    return response


def convert():
    """Call the client with a representative upload."""
    return convert_image(
        b"source",
        16,
        8,
        base_url="http://api-client:5001/",
        filename="photo.webp",
        mimetype="image/webp",
    )


def test_forwards_multipart_request():
    with patch("conversion_service.requests.post", return_value=make_response(JPEG)) as post:
        result = convert()
    post.assert_called_once_with(
        "http://api-client:5001/convert",
        files={"file": ("photo.webp", b"source", "image/webp")},
        data={"font_size": "16", "spacing": "8"},
        timeout=(5, 75),
        allow_redirects=False,
    )
    assert result == ConversionResult(JPEG, "image/jpeg", "ascii.jpg")


def test_png_output():
    with patch("conversion_service.requests.post", return_value=make_response(PNG)):
        assert convert() == ConversionResult(PNG, "image/png", "ascii.png")


@pytest.mark.parametrize("data", [b"", b"<html>error</html>", b"not an image"])
def test_invalid_response(data):
    with patch("conversion_service.requests.post", return_value=make_response(data)):
        with pytest.raises(ConversionError, match="invalid image"):
            convert()


@pytest.mark.parametrize("status", [429, 500, 502])
def test_http_errors(status):
    with patch("conversion_service.requests.post", return_value=make_response(b"", status)):
        with pytest.raises(ConversionError, match="unavailable"):
            convert()


@pytest.mark.parametrize("status", [201, 204, 302])
def test_unexpected_status(status):
    with patch("conversion_service.requests.post", return_value=make_response(JPEG, status)):
        with pytest.raises(ConversionError, match="unexpected status"):
            convert()


def test_connection_error_does_not_expose_internal_details():
    with patch(
        "conversion_service.requests.post",
        side_effect=requests.ConnectionError("private-host:5001"),
    ):
        with pytest.raises(ConversionError) as error:
            convert()
    assert "private-host" not in str(error.value)


@pytest.mark.parametrize("error", [requests.ConnectTimeout, requests.ReadTimeout])
def test_timeout(error):
    with patch("conversion_service.requests.post", side_effect=error("timeout")):
        with pytest.raises(ConversionTimeout, match="timed out"):
            convert()

@pytest.mark.parametrize(
    "status, message",
    [
        (400, "The uploaded file is not a valid image."),
        (413, "Image dimensions are too large."),
        (415, "Unsupported image type."),
    ],
)
def test_validation_errors_preserve_status_and_message(status, message):
    response = make_response(b"", status)
    response.json.return_value = {"error": message}

    with patch(
        "conversion_service.requests.post",
        return_value=response,
    ):
        with pytest.raises(ConversionRejected) as error:
            convert()

    assert error.value.status_code == status
    assert str(error.value) == message


@pytest.mark.parametrize(
    "payload",
    [
        {"error": "private-host:5001"},
        {"error": ["bad"]},
        ["bad"],
        {},
        None,
    ],
)
def test_untrusted_validation_message_uses_fallback(payload):
    response = make_response(b"", 400)
    response.json.return_value = payload

    with patch(
        "conversion_service.requests.post",
        return_value=response,
    ):
        with pytest.raises(ConversionRejected) as error:
            convert()

    assert error.value.status_code == 400
    assert str(error.value) == (
        "The uploaded image or conversion settings are invalid."
    )


def test_non_json_validation_response_uses_fallback():
    response = make_response(b"<html>error</html>", 413)
    response.json.side_effect = ValueError("Invalid JSON")

    with patch(
        "conversion_service.requests.post",
        return_value=response,
    ):
        with pytest.raises(ConversionRejected) as error:
            convert()

    assert error.value.status_code == 413
    assert str(error.value) == "The uploaded image is too large."