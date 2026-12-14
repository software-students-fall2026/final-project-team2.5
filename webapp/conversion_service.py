"""HTTP client for the internal image conversion service."""

from dataclasses import dataclass

import requests


class ConversionError(RuntimeError):
    """The conversion service failed to return a usable image."""


class ConversionTimeout(ConversionError):
    """The conversion service did not respond within the timeout."""


@dataclass(frozen=True)
class ConversionResult:
    """Converted image and its detected output format."""

    data: bytes
    mimetype: str
    filename: str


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
        response.raise_for_status()
    except requests.Timeout as exc:
        raise ConversionTimeout("Conversion timed out. Please try again.") from exc
    except requests.RequestException as exc:
        raise ConversionError("Conversion service is unavailable.") from exc

    if response.status_code != 200:
        raise ConversionError("Conversion service returned an unexpected status.")

    data = response.content
    if data.startswith(b"\xff\xd8\xff"):
        return ConversionResult(data, "image/jpeg", "ascii.jpg")
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ConversionResult(data, "image/png", "ascii.png")
    raise ConversionError("Conversion service returned an invalid image.")