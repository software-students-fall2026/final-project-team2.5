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
from db import fs, images, users
from flask import (
    Flask,
    jsonify,
    render_template,
    request,
    send_file,
    redirect,
    session,
    url_for,
    abort,
)
from werkzeug.security import check_password_hash, generate_password_hash
from pymongo.errors import DuplicateKeyError
from datetime import datetime, timezone
from bson import ObjectId
from bson.errors import InvalidId
from gridfs.errors import NoFile
from zoneinfo import ZoneInfo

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
    app.secret_key = os.getenv("SECRET_KEY", "dev-only-change-me")

    # allows pass mongodb tests
    if not app.testing and os.getenv("MONGO_URI"):
        try:
            users.create_index("username", unique=True)
        except Exception:
            app.logger.warning("Could not create users index", exc_info=True)

    # mongodb puts time in UTC, convert to EST
    @app.template_filter("est")
    def est(dt):
        return dt.replace(tzinfo=timezone.utc).astimezone(ZoneInfo("America/New_York"))

    # accounts
    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            username = request.form.get("username", "").strip().lower()
            password = request.form.get("password", "")
            if not username or not password:
                return (
                    render_template(
                        "authentication.html",
                        error="Enter a username and a password.",
                    ),
                    400,
                )
            user = users.find_one({"username": username})
            if user is None:
                try:
                    result = users.insert_one(
                        {
                            "username": username,
                            "password_hash": generate_password_hash(password),
                            "created_at": datetime.now(timezone.utc),
                        }
                    )
                except DuplicateKeyError:
                    return (
                        render_template(
                            "authentication.html", error="Username is taken."
                        ),
                        400,
                    )
                session["user_id"] = str(result.inserted_id)
                return redirect(url_for("index"))
            if check_password_hash(user["password_hash"], password):
                session["user_id"] = str(user["_id"])
                return redirect(url_for("index"))
            return (
                render_template(
                    "authentication.html", error="Wrong username or password."
                ),
                401,
            )
        return render_template("authentication.html")

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("index"))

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
        doc_id = None
        try:
            original_id = fs.put(
                image_bytes,
                filename=upload.filename,
                content_type=content_type or "application/octet-stream",
            )
            doc_id = images.insert_one(
                {
                    "user_id": session.get("user_id"),
                    "original_file_id": original_id,
                    "filename": upload.filename,
                    "font_size": font_size,
                    "spacing": spacing,
                    "created_at": datetime.now(timezone.utc),
                }
            ).inserted_id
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

        if doc_id is not None:
            try:
                result_id = fs.put(
                    result.data,
                    filename=result.filename,
                    content_type=result.mimetype,
                )
                images.update_one(
                    {"_id": doc_id}, {"$set": {"result_file_id": result_id}}
                )
            except Exception:
                app.logger.warning("could not save result", exc_info=True)

        return send_file(
            io.BytesIO(result.data),
            mimetype=result.mimetype,
            download_name=result.filename,
        )

    # history (account previous image inputs/outputs)
    @app.get("/history")
    def history():
        uid = session.get("user_id")
        if not uid:
            return redirect(url_for("login"))
        items = list(images.find({"user_id": uid}).sort("created_at", -1))
        return render_template("history.html", items=items)

    # delete items in history
    @app.post("/history/<item_id>/delete")
    def delete_item(item_id):
        uid = session.get("user_id")
        if not uid:
            return redirect(url_for("login"))
        try:
            doc = images.find_one_and_delete({"_id": ObjectId(item_id), "user_id": uid})
        except Exception:
            doc = None
        if doc:
            for key in ("original_file_id", "result_file_id"):
                if doc.get(key):
                    fs.delete(doc[key])
        return redirect(url_for("history"))

    # /files only gives logged in user's their own history (security)
    @app.get("/files/<file_id>")
    def get_file(file_id):
        uid = session.get("user_id")
        if not uid:
            abort(401)
        try:
            oid = ObjectId(file_id)
        except InvalidId:
            abort(404)
        owned = images.find_one(
            {
                "user_id": uid,
                "$or": [{"original_file_id": oid}, {"result_file_id": oid}],
            }
        )
        if not owned:
            abort(404)
        try:
            f = fs.get(oid)
        except NoFile:
            abort(404)
        return send_file(io.BytesIO(f.read()), mimetype=f.content_type)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
