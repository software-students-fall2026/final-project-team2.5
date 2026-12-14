import io
from unittest.mock import patch

import pytest

from app import create_app


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def post_image(client, data=b"input", font_size="16", spacing="8"):
    return client.post(
        "/convert",
        data={"file": (io.BytesIO(data), "photo.png"),
              "font_size": font_size, "spacing": spacing},
        content_type="multipart/form-data",
    )


def test_health(client):
    assert client.get("/health").json["status"] == "ok"


def test_missing_file(client):
    assert client.post("/convert").status_code == 400


def test_bad_file_type(client):
    response = client.post(
        "/convert", data={"file": (io.BytesIO(b"x"), "notes.txt")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 415


def test_bad_settings(client):
    assert post_image(client, font_size="large").status_code == 400
    assert post_image(client, spacing="0").status_code == 400


def test_empty_upload(client):
    assert post_image(client, data=b"").status_code == 400


def test_jpeg_response(client):
    with patch("app.convert_image", return_value=b"\xff\xd8\xffresult") as convert:
        response = post_image(client)
    assert response.status_code == 200
    assert response.mimetype == "image/jpeg"
    assert response.data == b"\xff\xd8\xffresult"
    convert.assert_called_once_with(b"input", 16, 8)


def test_png_response(client):
    with patch("app.convert_image", return_value=b"\x89PNG\r\n\x1a\nresult"):
        response = post_image(client)
    assert response.status_code == 200
    assert response.mimetype == "image/png"


def test_upstream_failure(client):
    with patch("app.convert_image", side_effect=RuntimeError("DNS failure")):
        response = post_image(client)
    assert response.status_code == 502
    assert b"DNS failure" not in response.data


def test_reject_nonimage_response(client):
    with patch("app.convert_image", return_value=b"<html>error</html>"):
        response = post_image(client)
    assert response.status_code == 502


def test_too_large(client):
    client.application.config["MAX_CONTENT_LENGTH"] = 10
    response = post_image(client, data=b"a" * 100)
    assert response.status_code == 413
