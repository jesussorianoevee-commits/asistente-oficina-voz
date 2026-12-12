from flask import Flask

from .routes import make_routes


def create_app():
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024 + 4096  # subida de .xlsx; /api/commands valida su propio tamaño
    app.json.sort_keys = False  # las pestañas del libro en vivo, en el orden del libro
    app.register_blueprint(make_routes())

    @app.after_request
    def prevent_session_caching(response):
        response.headers["Cache-Control"] = "no-store"
        return response

    return app


if __name__ == "__main__":
    create_app().run()
