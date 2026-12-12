from io import BytesIO
from pathlib import Path

from flask import Blueprint, jsonify, request, send_file, send_from_directory

from .services.cuentas import Accounts
from .services.memoria import error_response, Memory

COOKIE = "oficina_session"
USER_COOKIE = "oficina_user"
FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


def make_routes():
    routes = Blueprint("oficina", __name__)
    memory = Memory()
    accounts = Accounts()

    @routes.get("/")
    def index():
        return send_from_directory(FRONTEND, "index.html")

    @routes.get("/<any('app.js','voz.js','lectura.js','archivos.js','styles.css','sw.js','icon-192.png','icon-512.png'):asset>")
    def frontend_asset(asset):
        return send_from_directory(FRONTEND, asset)

    @routes.get("/manifest.webmanifest")
    def manifest():
        return send_from_directory(FRONTEND, "manifest.webmanifest", mimetype="application/manifest+json")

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
        cookie = request.cookies.get(COOKIE)
        user = request.cookies.get(USER_COOKIE)
        for artifact in body.get("artifacts", []) if status == 200 and user else []:
            if memory.mark_saved(cookie, artifact["file_id"]):
                saved = memory.download(cookie, artifact["file_id"])
                if saved:
                    accounts.save_file(user, *saved)
        return jsonify(body), status

    @routes.post("/api/account")
    def account_enter():
        user = request.cookies.get(USER_COOKIE)
        found = accounts.get(user)
        response = jsonify(schema_version=1, mode=found["mode"] if found else None, returning=bool(found))
        if not found:
            token = accounts.create()
            if token is None:
                return jsonify(error={"message": "Las cuentas de la demostración alcanzaron su límite."}), 429
            response.set_cookie(USER_COOKIE, token, httponly=True, samesite="Strict",
                                secure=request.is_secure, max_age=60 * 60 * 24 * 365)
        return response

    @routes.put("/api/account")
    def account_mode():
        body = request.get_json(silent=True)
        mode = body.get("mode") if isinstance(body, dict) else None
        if mode not in ("visual", "voz"):
            return jsonify(error={"message": "Indica mode: visual o voz."}), 400
        if not accounts.set_mode(request.cookies.get(USER_COOKIE), mode):
            return jsonify(error={"message": "Primero entra a tu cuenta."}), 404
        return jsonify(schema_version=1, mode=mode)

    @routes.delete("/api/account")
    def account_forget():
        user = request.cookies.get(USER_COOKIE)
        accounts.delete(user)
        memory.create(request.cookies.get(COOKIE), False)
        response = jsonify(schema_version=1, deleted=True)
        response.delete_cookie(USER_COOKIE, path="/", samesite="Strict")
        response.delete_cookie(COOKIE, path="/", samesite="Strict")
        return response

    @routes.get("/api/account/files")
    def account_files():
        user = request.cookies.get(USER_COOKIE)
        if not accounts.get(user):
            return jsonify(error={"code": "SESSION_NOT_FOUND", "message": "No hay una cuenta activa."}), 404
        return jsonify(schema_version=1, files=[
            {**f, "download_url": f"/api/account/files/{f['id']}"} for f in accounts.files(user)])

    @routes.get("/api/account/files/<file_id>")
    def account_file(file_id):
        saved = accounts.file(request.cookies.get(USER_COOKIE), file_id)
        if saved is None:
            return jsonify(error={"code": "SESSION_NOT_FOUND", "message": "Archivo no encontrado."}), 404
        return send_file(BytesIO(saved[1]), as_attachment=True, download_name=saved[0])

    @routes.post("/api/account/files/<file_id>/open")
    def account_open(file_id):
        saved = accounts.file(request.cookies.get(USER_COOKIE), file_id)
        if saved is None:
            return jsonify(error={"code": "SESSION_NOT_FOUND", "message": "Archivo no encontrado."}), 404
        body, status = memory.upload(request.cookies.get(COOKIE), *saved)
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
            return jsonify(error={"code": "SESSION_NOT_FOUND", "message": "Inicia una nueva sesión."}), 404
        return jsonify(view)

    @routes.get("/api/files/<file_id>")
    def download(file_id):
        artifact = memory.download(request.cookies.get(COOKIE), file_id)
        if artifact is None:
            return jsonify(error={"code": "SESSION_NOT_FOUND", "message": "Archivo no encontrado."}), 404
        filename, data = artifact
        return send_file(BytesIO(data), as_attachment=True, download_name=filename)

    @routes.app_errorhandler(413)
    def too_large(_error):
        body, status = error_response(None, "BAD_REQUEST", "La solicitud es demasiado grande.")
        return jsonify(body), status

    return routes
