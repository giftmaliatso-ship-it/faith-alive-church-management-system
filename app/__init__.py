from flask import Flask, session
from config import Config
from .extensions import db, migrate


def create_app():
    app = Flask(__name__)

    app.config.from_object(Config)

    db.init_app(app)
    migrate.init_app(app, db)

    from .routes import main
    app.register_blueprint(main)

    from .auth import auth
    app.register_blueprint(auth)

    # Load database models
    from . import models

    # Make the logged-in user available to all templates
    @app.context_processor
    def inject_current_user():

        from .models import User

        user_id = session.get("user_id")

        current_user = None

        if user_id:
            current_user = User.query.get(user_id)

        return {
            "current_user": current_user
        }

    return app