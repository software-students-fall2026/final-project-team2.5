import io
import os

from flask import Flask, jsonify, render_template, request, send_file

from imagscii_client import convert_image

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

    @app.get("/")
    def index():
        return render_template("index.html")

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

        try:
            result = convert_image(image_bytes, font_size, spacing)
        except Exception as exc:
            return jsonify({"error": f"Conversion failed: {exc}"}), 502

        return send_file(
            io.BytesIO(result),
            mimetype="image/jpeg",
            download_name="ascii.jpg",
        )

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=True)
