from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from .routes import make_routes


def create_app():
    app = Flask(__name__, static_folder=None)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024 + 4096  # subida de .xlsx; /api/commands valida su propio tamaño
    app.json.sort_keys = False  # las pestañas del libro en vivo, en el orden del libro
    app.register_blueprint(make_routes())

    @app.after_request
    def security_headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
        )
        return response

    return app


if __name__ == "__main__":
    create_app().run()
