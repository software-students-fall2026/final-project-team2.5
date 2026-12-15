"""HTTP client for the internal image conversion service."""

from dataclasses import dataclass

import requests


class ConversionError(RuntimeError):
    """The conversion service failed to return a usable image."""


class ConversionTimeout(ConversionError):
    """The conversion service did not respond within the timeout."""


class ConversionRejected(ConversionError):
    """The conversion service rejected the uploaded image or settings."""

    def __init__(self, message, status_code):
        super().__init__(message)
        self.status_code = status_code


VALIDATION_ERRORS = {
    400: "The uploaded image or conversion settings are invalid.",
    413: "The uploaded image is too large.",
    415: "Unsupported image type.",
}

SAFE_MESSAGES = {
    400: {
        "An image file is required.",
        "Settings must be whole numbers.",
        "Settings are out of range.",
        "The uploaded file is empty.",
        "The uploaded file is not a valid image.",
    },
    413: {
        "Maximum upload size is 8 MB.",
        "Image dimensions are too large.",
    },
    415: {
        "Unsupported image type.",
    },
}


@dataclass(frozen=True)
class ConversionResult:
    """Converted image and its detected output format."""

    data: bytes
    mimetype: str
    filename: str


def validation_message(response):
    """Return a known validation message without exposing internal details."""
    status = response.status_code
    fallback = VALIDATION_ERRORS[status]

    try:
        payload = response.json()
    except ValueError:
        return fallback

    if not isinstance(payload, dict):
        return fallback

    message = payload.get("error")
    if isinstance(message, str) and message in SAFE_MESSAGES[status]:
        return message

    return fallback


def convert_image(image_bytes, font_size, spacing, *, base_url, filename, mimetype):
    """Forward an upload to the API-client subsystem over HTTP."""
    url = f"{base_url.rstrip('/')}/convert"

    try:
        response = requests.post(
            url,
            files={"file": (filename, image_bytes, mimetype)},
            data={"font_size": str(font_size), "spacing": str(spacing)},
            timeout=(5, 75),
            allow_redirects=False,
        )

        if response.status_code in VALIDATION_ERRORS:
            raise ConversionRejected(
                validation_message(response),
                response.status_code,
            )

        response.raise_for_status()

    except requests.Timeout as exc:
        raise ConversionTimeout(
            "Conversion timed out. Please try again."
        ) from exc

    except requests.RequestException as exc:
        raise ConversionError(
            "Conversion service is unavailable."
        ) from exc

    if response.status_code != 200:
        raise ConversionError(
            "Conversion service returned an unexpected status."
        )

    data = response.content

    if data.startswith(b"\xff\xd8\xff"):
        return ConversionResult(data, "image/jpeg", "ascii.jpg")

    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ConversionResult(data, "image/png", "ascii.png")

    raise ConversionError(
        "Conversion service returned an invalid image."
    )