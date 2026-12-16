import os

import requests

DEFAULT_BASE_URL = "http://localhost:5002"


def convert_image(image_bytes, font_size, spacing, base_url=None):
    """Send an image to an Imagscii-compatible API and return JPEG bytes."""
    base = (base_url or os.environ.get("IMAGSCII_BASE_URL") or DEFAULT_BASE_URL).rstrip(
        "/"
    )
    url = f"{base}/create/{font_size}/{spacing}"
    try:
        response = requests.post(
            url,
            files={"file": ("upload.png", image_bytes, "image/png")},
            timeout=60,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(f"Imagscii request failed: {exc}") from exc
    if not response.content:
        raise RuntimeError("Imagscii returned an empty image.")
    return response.content
