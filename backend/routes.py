from io import BytesIO
from pathlib import Path

from flask import Blueprint, abort, jsonify, request, send_file, send_from_directory

from .services.memoria import error_response, Memory

COOKIE = "oficina_session"
FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


def make_routes():
    routes = Blueprint("oficina", __name__)
    memory = Memory()

    @routes.get("/")
    def index():
        return send_from_directory(FRONTEND, "index.html")

    @routes.get("/<any(app.js,styles.css):asset>")
    def frontend_asset(asset):
        return send_from_directory(FRONTEND, asset)

    @routes.post("/api/sessions")
    def create_session():
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or type(body.get("demo")) is not bool:
            return jsonify(error={"message": "Indica demo: true (ventas) o demo: false (hoja en blanco)."}), 400
        session_id = memory.create(request.cookies.get(COOKIE), body["demo"])
        if session_id is None:
            return jsonify(error={"message": "La demostración alcanzó su límite de sesiones."}), 429
        response = jsonify(schema_version=1, session_id=session_id, revision=0)
        response.set_cookie(COOKIE, session_id, httponly=True, samesite="Strict", secure=request.is_secure)
        return response, 201

    @routes.post("/api/commands")
    def command():
        body, status = memory.command(request.get_json(silent=True), request.cookies.get(COOKIE))
        return jsonify(body), status

    @routes.post("/api/upload")
    def upload():
        file = request.files.get("file")
        if file is None:
            body, status = error_response(None, "BAD_REQUEST", "No recibí ningún archivo.")
        else:
            body, status = memory.upload(request.cookies.get(COOKIE), file.filename, file.read())
        return jsonify(body), status

    @routes.get("/api/workbook")
    def workbook():
        view = memory.workbook(request.cookies.get(COOKIE))
        if view is None:
            abort(404)
        return jsonify(view)

    @routes.get("/api/files/<file_id>")
    def download(file_id):
        artifact = memory.download(request.cookies.get(COOKIE), file_id)
        if artifact is None:
            abort(404)
        filename, data = artifact
        return send_file(BytesIO(data), as_attachment=True, download_name=filename)

    @routes.app_errorhandler(413)
    def too_large(_error):
        body, status = error_response(None, "BAD_REQUEST", "La solicitud es demasiado grande.")
        return jsonify(body), status

    return routes
