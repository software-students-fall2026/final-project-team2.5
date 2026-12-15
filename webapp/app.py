import io
import os

from dotenv import load_dotenv

from conversion_service import (
    ConversionError,
    ConversionRejected,
    ConversionTimeout,
    convert_image,
)
load_dotenv()
from db import fs, images  # add users when accounts are added
from flask import Flask, jsonify, render_template, request, send_file
from datetime import datetime, timezone

ALLOWED_TYPES = {
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/webp",
    "image/gif",
    "application/octet-stream",
}


def create_app():
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
    app.config["API_CLIENT_URL"] = os.getenv("API_CLIENT_URL", "http://localhost:5001")

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "service": "webapp"})

    @app.errorhandler(413)
    def file_too_large(_error):
        return jsonify({"error": "Maximum request size is 8 MB."}), 413

    @app.post("/convert")
    def convert():
        upload = request.files.get("file")
        if upload is None or upload.filename == "":
            return jsonify({"error": "Choose an image or capture a frame first."}), 400

        content_type = (upload.mimetype or "").split(";")[0].strip().lower()
        if content_type and content_type not in ALLOWED_TYPES:
            return jsonify({"error": "Upload a PNG, JPEG, WEBP, or GIF."}), 415

        try:
            font_size = int(request.form.get("font_size", "16"))
            spacing = int(request.form.get("spacing", "8"))
        except ValueError:
            return (
                jsonify({"error": "Character size and spacing must be whole numbers."}),
                400,
            )

        if not 8 <= font_size <= 64 or not 1 <= spacing <= 32:
            return (
                jsonify(
                    {"error": "Character size must be 8-64 and spacing must be 1-32."}
                ),
                400,
            )

        image_bytes = upload.read()
        if not image_bytes:
            return jsonify({"error": "The uploaded file is empty."}), 400

        # insert to db
        try:
            original_id = fs.put(
                image_bytes,
                filename=upload.filename,
                content_type=content_type or "application/octet-stream",
            )
            images.insert_one(
                {
                    "user_id": None,  # TODO: edit when adding accounts later on
                    "original_file_id": original_id,
                    "filename": upload.filename,
                    "font_size": font_size,
                    "spacing": spacing,
                    "created_at": datetime.now(timezone.utc),
                }
            )
        except Exception:
            app.logger.warning("Could not save to MongoDB", exc_info=True)

        try:
            result = convert_image(
                image_bytes,
                font_size,
                spacing,
                base_url=app.config["API_CLIENT_URL"],
                filename=upload.filename,
                mimetype=content_type or "application/octet-stream",
            )
        except ConversionRejected as exc:
            app.logger.info(
                "Conversion rejected with status %s",
                exc.status_code,
            )
            return jsonify({"error": str(exc)}), exc.status_code
        except ConversionTimeout as exc:
            app.logger.warning("Conversion timed out", exc_info=True)
            return jsonify({"error": str(exc)}), 504
        except ConversionError as exc:
            app.logger.warning("Conversion service failed", exc_info=True)
            return jsonify({"error": str(exc)}), 502
        return send_file(
            io.BytesIO(result.data),
            mimetype=result.mimetype,
            download_name=result.filename,
        )

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
