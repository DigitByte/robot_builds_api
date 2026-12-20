import os
from flask import Flask

from .api import api
from .cli import promote_admin
from dotenv import load_dotenv
from .config import configure
from .errors import register_errors
from .extensions import db, migrate


def create_app(config_name=None, config=None):
    load_dotenv(override=False)
    if isinstance(config_name, dict):
        config, config_name = config_name, None
    overrides = config or {}
    name = config_name or (
        "testing" if overrides.get("TESTING") else os.getenv("APP_ENV", "development")
    )
    app = Flask(__name__)
    configure(app, name, overrides)
    db.init_app(app)
    migrate.init_app(app, db)
    app.register_blueprint(api)
    register_errors(app)
    app.cli.add_command(promote_admin)
    return app
