import io
from unittest.mock import patch

import pytest

from app import create_app


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def test_index(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Turn a photo into ASCII art." in response.data


def test_convert_missing_file(client):
    response = client.post("/convert", data={})
    assert response.status_code == 400
    assert b"Choose an image" in response.data


def test_convert_rejects_text_file(client):
    response = client.post(
        "/convert",
        data={
            "file": (io.BytesIO(b"hello"), "notes.txt"),
            "font_size": "16",
            "spacing": "8",
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 415


def test_convert_rejects_non_numeric_settings(client):
    response = client.post(
        "/convert",
        data={
            "file": (io.BytesIO(b"fakepng"), "photo.png"),
            "font_size": "large",
            "spacing": "8",
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert b"whole numbers" in response.data


def test_convert_rejects_out_of_range_settings(client):
    response = client.post(
        "/convert",
        data={
            "file": (io.BytesIO(b"fakepng"), "photo.png"),
            "font_size": "4",
            "spacing": "8",
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert b"Character size must be 8-64" in response.data


def test_convert_rejects_empty_file(client):
    response = client.post(
        "/convert",
        data={
            "file": (io.BytesIO(b""), "photo.png"),
            "font_size": "16",
            "spacing": "8",
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert b"empty" in response.data


def test_convert_success(client):
    with patch("app.convert_image", return_value=b"jpeg-bytes") as mocked:
        response = client.post(
            "/convert",
            data={
                "file": (io.BytesIO(b"fakepng"), "photo.png"),
                "font_size": "16",
                "spacing": "8",
            },
            content_type="multipart/form-data",
        )
    assert response.status_code == 200
    assert response.data == b"jpeg-bytes"
    assert response.mimetype == "image/jpeg"
    mocked.assert_called_once_with(b"fakepng", 16, 8)


def test_convert_upstream_failure(client):
    with patch("app.convert_image", side_effect=RuntimeError("upstream down")):
        response = client.post(
            "/convert",
            data={
                "file": (io.BytesIO(b"fakepng"), "photo.png"),
                "font_size": "16",
                "spacing": "8",
            },
            content_type="multipart/form-data",
        )
    assert response.status_code == 502
    assert b"upstream down" in response.data