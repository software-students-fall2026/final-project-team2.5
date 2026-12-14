import io
import os

from flask import Flask, jsonify, request, send_file

from imagscii_client import convert_image

ALLOWED_TYPES = {
    "image/png", "image/jpeg", "image/jpg", "image/webp", "image/gif",
    "application/octet-stream",
}


def create_app():
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024

    @app.get("/health")
    def health():
       
        return jsonify({"status": "ok", "service": "api-client"})

    @app.errorhandler(413)
    def file_too_large(_error):
        return jsonify({"error": "Maximum upload size is 8 MB."}), 413

    @app.post("/convert")
    def convert():
        upload = request.files.get("file")
        if upload is None or not upload.filename:
            return jsonify({"error": "An image file is required."}), 400

        content_type = (upload.mimetype or "").split(";")[0].strip().lower()
        if content_type and content_type not in ALLOWED_TYPES:
            return jsonify({"error": "Unsupported image type."}), 415

        try:
            font_size = int(request.form.get("font_size", "16"))
            spacing = int(request.form.get("spacing", "8"))
        except ValueError:
            return jsonify({"error": "Settings must be whole numbers."}), 400

        if not (8 <= font_size <= 64 and 1 <= spacing <= 32):
            return jsonify({"error": "Settings are out of range."}), 400

        image_bytes = upload.read()
        if not image_bytes:
            return jsonify({"error": "The uploaded file is empty."}), 400

        try:
            converted = convert_image(image_bytes, font_size, spacing)
        except RuntimeError:
            return jsonify({"error": "Imagscii is unavailable or failed to convert the image."}), 502

        # Detect the actual output type, because Imagscii may send misleading
        # filenames/MIME headers. These are format signatures, not conversion.
        if converted.startswith(b"\xff\xd8\xff"):
            mime, filename = "image/jpeg", "ascii.jpg"
        elif converted.startswith(b"\x89PNG\r\n\x1a\n"):
            mime, filename = "image/png", "ascii.png"
        else:
            return jsonify({"error": "Imagscii did not return a JPEG or PNG."}), 502

        return send_file(io.BytesIO(converted), mimetype=mime, download_name=filename)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5001")))
