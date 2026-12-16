import os

from flask import Flask
from flask_login import LoginManager
from config import Config
from models import db, User
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.map import map_bp
from flask_wtf.csrf import CSRFProtect
from flask import Flask, render_template

login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Autentifica-te ca sa continui."
login_manager.login_message_category = "info"

csrf = CSRFProtect()

@login_manager.user_loader
def load_user(user_id: str):
    return db.session.get(User, int(user_id))


def create_app(test_config=None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(map_bp)

    @app.errorhandler(400)
    def bad_request(error):
        return render_template(
            "error.html",
            code=400,
            message="Cererea nu a putut fi verificata. Reincarca pagina si incearca din nou.",
        ), 400

    @app.errorhandler(404)
    def not_found(error):
        return render_template(
            "error.html",
            code=404,
            message="Pagina nu a fost gasita.",
        ), 404

    @app.errorhandler(500)
    def server_error(error):
        app.logger.exception("Eroare neprevazuta")
        return render_template(
            "error.html",
            code=500,
            message="A aparut o eroare neasteptata.",
        ), 500

    @app.route("/health")
    def health():
        return {"status": "ok", "app": "WeatherBoard"}

    with app.app_context():
        db.create_all()

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)
