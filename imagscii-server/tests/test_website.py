import io
from unittest.mock import patch

import website


def test_create_returns_image(tmp_path):
    image_path = tmp_path / "out.jpg"
    image_path.write_bytes(b"jpeg-bytes")

    with patch("website.create_ascii_image", return_value=str(image_path)):
        client = website.app.test_client()
        response = client.post(
            "/create/16/8",
            data={"file": (io.BytesIO(b"image-bytes"), "photo.png")},
            content_type="multipart/form-data",
        )

    assert response.status_code == 200
    assert response.data == b"jpeg-bytes"