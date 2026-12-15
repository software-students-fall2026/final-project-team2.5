
import io
import os

from flask import Flask, jsonify, request, send_file
from PIL import Image, UnidentifiedImageError

from imagscii_client import convert_image


ALLOWED_TYPES = {
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/webp",
    "image/gif",
    "application/octet-stream",
}

ALLOWED_FORMATS = ("PNG", "JPEG", "WEBP", "GIF")

MAX_IMAGE_PIXELS = 4_000_000


def create_app():
    app = Flask(__name__)

    app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024

    @app.get("/health")
    def health():
        return jsonify({
            "status": "ok",
            "service": "api-client",
        })

    @app.errorhandler(413)
    def file_too_large(_error):
        return jsonify({
            "error": "Maximum upload size is 8 MB."
        }), 413

    @app.post("/convert")
    def convert():
        upload = request.files.get("file")

        if upload is None or not upload.filename:
            return jsonify({
                "error": "An image file is required."
            }), 400

        content_type = (
            upload.mimetype or ""
        ).split(";")[0].strip().lower()

        if content_type and content_type not in ALLOWED_TYPES:
            return jsonify({
                "error": "Unsupported image type."
            }), 415

        # Validate conversion settings.
        try:
            font_size = int(
                request.form.get("font_size", "16")
            )
            spacing = int(
                request.form.get("spacing", "8")
            )
        except ValueError:
            return jsonify({
                "error": "Settings must be whole numbers."
            }), 400

        if not (
            8 <= font_size <= 64
            and 1 <= spacing <= 32
        ):
            return jsonify({
                "error": "Settings are out of range."
            }), 400

        image_bytes = upload.read()

        if not image_bytes:
            return jsonify({
                "error": "The uploaded file is empty."
            }), 400

        # Validate and normalize the uploaded image.
        try:
            with Image.open(
                io.BytesIO(image_bytes),
                formats=ALLOWED_FORMATS,
            ) as image:

                if image.width * image.height > MAX_IMAGE_PIXELS:
                    return jsonify({
                        "error": "Image dimensions are too large."
                    }), 413

                normalized = io.BytesIO()

                image.convert("RGB").save(
                    normalized,
                    format="PNG",
                )

                image_bytes = normalized.getvalue()

        except Image.DecompressionBombError:
            return jsonify({
                "error": "Image dimensions are too large."
            }), 413

        except (UnidentifiedImageError, OSError, ValueError):
            app.logger.warning("Invalid image uploaded")

            return jsonify({
                "error": "The uploaded file is not a valid image."
            }), 400

        # Send the normalized image to Imagscii.
        try:
            converted = convert_image(
                image_bytes,
                font_size,
                spacing,
            )

        except RuntimeError:
            app.logger.exception("Imagscii conversion failed")

            return jsonify({
                "error": (
                    "Imagscii is unavailable or "
                    "failed to convert the image."
                )
            }), 502

        # Validate the image returned by Imagscii.
        try:
            with Image.open(
                io.BytesIO(converted),
                formats=("JPEG", "PNG"),
            ) as result:

                if result.width * result.height > MAX_IMAGE_PIXELS:
                    raise ValueError("Output image is too large")

                result.load()

                if result.format == "JPEG":
                    mime = "image/jpeg"
                    filename = "ascii.jpg"

                else:
                    mime = "image/png"
                    filename = "ascii.png"

        except (
            UnidentifiedImageError,
            Image.DecompressionBombError,
            OSError,
            ValueError,
        ):
            app.logger.warning(
                "Imagscii returned an invalid image"
            )

            return jsonify({
                "error": "Imagscii did not return a valid JPEG or PNG."
            }), 502

        app.logger.info("Image converted successfully")

        return send_file(
            io.BytesIO(converted),
            mimetype=mime,
            download_name=filename,
        )

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5001")),
    )
