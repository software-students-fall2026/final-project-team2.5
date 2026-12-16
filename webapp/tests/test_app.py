import io
from unittest.mock import Mock, patch, MagicMock

import pytest
import requests

from app import create_app
from conversion_service import ConversionError, ConversionResult, ConversionTimeout
from werkzeug.security import generate_password_hash
from pymongo.errors import DuplicateKeyError

JPEG = b"\xff\xd8\xffresult"
PNG = b"\x89PNG\r\n\x1a\nresult"


@pytest.fixture
def client():
    app = create_app()
    app.config.update(TESTING=True, API_CLIENT_URL="http://api-client:5001")
    return app.test_client()


def post_image(
    client, data=b"fakepng", filename="photo.png", font_size="16", spacing="8"
):
    return client.post(
        "/convert",
        data={
            "file": (io.BytesIO(data), filename),
            "font_size": font_size,
            "spacing": spacing,
        },
        content_type="multipart/form-data",
    )


def test_index(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Turn a photo into ASCII art." in response.data


def test_health(client):
    assert client.get("/health").json == {"status": "ok", "service": "webapp"}


def test_service_url_from_environment(monkeypatch):
    monkeypatch.setenv("API_CLIENT_URL", "http://internal:5001")
    assert create_app().config["API_CLIENT_URL"] == "http://internal:5001"


def test_convert_missing_file(client):
    response = client.post("/convert", data={})
    assert response.status_code == 400
    assert b"Choose an image" in response.data


def test_convert_empty_filename(client):
    assert post_image(client, filename="").status_code == 400


def test_convert_rejects_text_file(client):
    response = post_image(client, data=b"hello", filename="notes.txt")
    assert response.status_code == 415


def test_convert_rejects_non_numeric_settings(client):
    response = post_image(client, font_size="large")
    assert response.status_code == 400
    assert b"whole numbers" in response.data


@pytest.mark.parametrize(
    "font_size, spacing", [("4", "8"), ("65", "8"), ("16", "0"), ("16", "33")]
)
def test_convert_rejects_out_of_range_settings(client, font_size, spacing):
    response = post_image(client, font_size=font_size, spacing=spacing)
    assert response.status_code == 400
    assert b"Character size must be 8-64" in response.data


def test_convert_rejects_empty_file(client):
    response = post_image(client, data=b"")
    assert response.status_code == 400
    assert b"empty" in response.data


@pytest.mark.parametrize(
    "data, mime, name",
    [(JPEG, "image/jpeg", "ascii.jpg"), (PNG, "image/png", "ascii.png")],
)
def test_convert_success(client, data, mime, name):
    result = ConversionResult(data, mime, name)
    with patch("app.convert_image", return_value=result) as mocked:
        response = post_image(client)
    assert response.status_code == 200
    assert response.data == data
    assert response.mimetype == mime
    assert name in response.headers["Content-Disposition"]
    mocked.assert_called_once_with(
        b"fakepng",
        16,
        8,
        base_url="http://api-client:5001",
        filename="photo.png",
        mimetype="image/png",
    )


def test_convert_upstream_failure(client):
    with patch(
        "app.convert_image",
        side_effect=ConversionError("Conversion service is unavailable."),
    ):
        response = post_image(client)
    assert response.status_code == 502
    assert response.json["error"] == "Conversion service is unavailable."


def test_convert_timeout(client):
    with patch(
        "app.convert_image",
        side_effect=ConversionTimeout("Conversion timed out. Please try again."),
    ):
        response = post_image(client)
    assert response.status_code == 504
    assert "timed out" in response.json["error"]


def test_upload_too_large(client):
    client.application.config["MAX_CONTENT_LENGTH"] = 32
    with patch("app.convert_image") as mocked:
        response = post_image(client, data=b"a" * 100)
    assert response.status_code == 413
    assert "8 MB" in response.json["error"]
    mocked.assert_not_called()


def test_route_uses_http_client(client):
    response = Mock(spec=requests.Response)
    response.status_code = 200
    response.content = PNG
    with patch("conversion_service.requests.post", return_value=response) as post:
        result = post_image(client, filename="source.jpg", font_size="12", spacing="4")
    assert result.status_code == 200
    assert result.data == PNG
    assert post.call_args.args[0] == "http://api-client:5001/convert"
    assert post.call_args.kwargs["files"]["file"] == (
        "source.jpg",
        b"fakepng",
        "image/jpeg",
    )
    assert post.call_args.kwargs["data"] == {"font_size": "12", "spacing": "4"}


@pytest.mark.parametrize(
    "status_code, message",
    [
        (400, "The uploaded file is not a valid image."),
        (413, "Image dimensions are too large."),
        (415, "Unsupported image type."),
    ],
)
def test_convert_preserves_upstream_validation_error(client, status_code, message):
    upstream = Mock(spec=requests.Response)
    upstream.status_code = status_code
    upstream.json.return_value = {"error": message}

    with patch(
        "conversion_service.requests.post",
        return_value=upstream,
    ):
        response = post_image(client)

    assert response.status_code == status_code
    assert response.json == {"error": message}


def test_convert_hides_untrusted_upstream_error(client):
    upstream = Mock(spec=requests.Response)
    upstream.status_code = 400
    upstream.json.return_value = {"error": "Internal exception at private-host:5001"}

    with patch(
        "conversion_service.requests.post",
        return_value=upstream,
    ):
        response = post_image(client)

    assert response.status_code == 400
    assert b"private-host" not in response.data
    assert response.json["error"] == (
        "The uploaded image or conversion settings are invalid."
    )


def test_convert_handles_non_json_upstream_error(client):
    upstream = Mock(spec=requests.Response)
    upstream.status_code = 413
    upstream.json.side_effect = ValueError("Invalid JSON")

    with patch(
        "conversion_service.requests.post",
        return_value=upstream,
    ):
        response = post_image(client)

    assert response.status_code == 413
    assert response.json["error"] == ("The uploaded image is too large.")


def make_client(monkeypatch, user=None, insert_error=None):
    users = MagicMock()
    users.find_one.return_value = user
    users.insert_one.return_value = MagicMock(inserted_id="abc123")
    if insert_error:
        users.insert_one.side_effect = insert_error
    monkeypatch.setattr("app.users", users)
    app = create_app()
    app.testing = True
    return app.test_client()


def test_login_page_loads(monkeypatch):
    assert make_client(monkeypatch).get("/login").status_code == 200


def test_login_missing_fields(monkeypatch):
    r = make_client(monkeypatch).post("/login", data={"username": "", "password": ""})
    assert r.status_code == 400


def test_login_creates_new_account(monkeypatch):
    r = make_client(monkeypatch).post(
        "/login", data={"username": "sam", "password": "x"}
    )
    assert r.status_code == 302


def test_login_duplicate_username(monkeypatch):
    c = make_client(monkeypatch, insert_error=DuplicateKeyError("dup"))
    r = c.post("/login", data={"username": "sam", "password": "x"})
    assert r.status_code == 400


def test_login_existing_user_correct_password(monkeypatch):
    user = {"_id": "u1", "password_hash": generate_password_hash("pw")}
    r = make_client(monkeypatch, user=user).post(
        "/login", data={"username": "sam", "password": "pw"}
    )
    assert r.status_code == 302


def test_login_existing_user_wrong_password(monkeypatch):
    user = {"_id": "u1", "password_hash": generate_password_hash("pw")}
    r = make_client(monkeypatch, user=user).post(
        "/login", data={"username": "sam", "password": "nope"}
    )
    assert r.status_code == 401


def test_logout_redirects(monkeypatch):
    assert make_client(monkeypatch).post("/logout").status_code == 302


# history page tests
def test_history_requires_login(monkeypatch):
    c = make_client(monkeypatch)
    assert c.get("/history").status_code == 302


def test_history_lists_items(monkeypatch):
    c = make_client(monkeypatch)
    with c.session_transaction() as s:
        s["user_id"] = "u1"
    monkeypatch.setattr("app.images", MagicMock())
    assert c.get("/history").status_code == 200


def test_file_requires_login(monkeypatch):
    c = make_client(monkeypatch)
    assert c.get("/files/507f1f77bcf86cd799439011").status_code == 401


def test_delete_requires_login(monkeypatch):
    c = make_client(monkeypatch)
    r = c.post("/history/507f1f77bcf86cd799439011/delete")
    assert r.status_code == 302


# history delete items
def test_delete_removes_item_and_files(monkeypatch):
    c = make_client(monkeypatch)
    with c.session_transaction() as s:
        s["user_id"] = "u1"
    images, fs = MagicMock(), MagicMock()
    images.find_one_and_delete.return_value = {
        "original_file_id": "a",
        "result_file_id": "b",
    }
    monkeypatch.setattr("app.images", images)
    monkeypatch.setattr("app.fs", fs)
    r = c.post("/history/507f1f77bcf86cd799439011/delete")
    assert r.status_code == 302
    assert fs.delete.call_count == 2


def test_delete_invalid_id(monkeypatch):
    c = make_client(monkeypatch)
    with c.session_transaction() as s:
        s["user_id"] = "u1"
    assert c.post("/history/not-an-id/delete").status_code == 302
