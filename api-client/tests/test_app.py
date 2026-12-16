import io
from unittest.mock import patch

import pytest
from PIL import Image

from app import create_app


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def make_image(image_format="PNG", mode="RGB"):
    buffer = io.BytesIO()

    Image.new(mode, (10, 10)).save(
        buffer,
        format=image_format,
    )

    return buffer.getvalue()


def post_image(
    client,
    data=None,
    font_size="16",
    spacing="8",
):
    if data is None:
        data = make_image()

    return client.post(
        "/convert",
        data={
            "file": (io.BytesIO(data), "photo.png"),
            "font_size": font_size,
            "spacing": spacing,
        },
        content_type="multipart/form-data",
    )


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json["status"] == "ok"


def test_missing_file(client):
    assert client.post("/convert").status_code == 400


def test_bad_file_type(client):
    response = client.post(
        "/convert",
        data={
            "file": (io.BytesIO(b"x"), "notes.txt"),
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 415


def test_bad_settings(client):
    assert (
        post_image(
            client,
            font_size="large",
        ).status_code
        == 400
    )

    assert (
        post_image(
            client,
            spacing="0",
        ).status_code
        == 400
    )


def test_empty_upload(client):
    assert (
        post_image(
            client,
            data=b"",
        ).status_code
        == 400
    )


def test_invalid_image(client):
    response = post_image(
        client,
        data=b"not an image",
    )

    assert response.status_code == 400


def test_jpeg_response(client):
    output = make_image("JPEG")

    with patch(
        "app.convert_image",
        return_value=output,
    ) as convert:

        response = post_image(client)

    assert response.status_code == 200
    assert response.mimetype == "image/jpeg"
    assert response.data == output

    convert.assert_called_once()


def test_png_response(client):
    output = make_image("PNG")

    with patch(
        "app.convert_image",
        return_value=output,
    ):
        response = post_image(client)

    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert response.data == output


def test_image_normalization(client):
    grayscale = make_image("PNG", mode="L")

    with patch(
        "app.convert_image",
        return_value=make_image(),
    ) as convert:

        response = post_image(
            client,
            data=grayscale,
        )

    assert response.status_code == 200

    image_bytes, font_size, spacing = convert.call_args.args

    with Image.open(io.BytesIO(image_bytes)) as image:
        assert image.format == "PNG"
        assert image.mode == "RGB"

    assert font_size == 16
    assert spacing == 8


def test_upstream_failure(client):
    with patch(
        "app.convert_image",
        side_effect=RuntimeError("DNS failure"),
    ):
        response = post_image(client)

    assert response.status_code == 502
    assert b"DNS failure" not in response.data


def test_reject_nonimage_response(client):
    with patch(
        "app.convert_image",
        return_value=b"<html>error</html>",
    ):
        response = post_image(client)

    assert response.status_code == 502


def test_too_large(client):
    client.application.config["MAX_CONTENT_LENGTH"] = 10

    response = post_image(
        client,
        data=b"a" * 100,
    )

    assert response.status_code == 413


def test_image_dimensions_too_large(client):
    with patch("app.MAX_IMAGE_PIXELS", 50):
        response = post_image(client)

    assert response.status_code == 413
