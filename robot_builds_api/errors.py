from flask import jsonify
from werkzeug.exceptions import HTTPException

from .extensions import db


def error(code, message, status, fields=None):
    detail = {"code": code, "message": message}
    if fields:
        detail["fields"] = fields
    response = jsonify(error=detail)
    response.status_code = status
    if status == 401:
        response.headers["WWW-Authenticate"] = "Bearer"
    return response


def register_errors(app):
    @app.errorhandler(HTTPException)
    def http_error(exc):
        response = exc.get_response()
        code = exc.name.upper().replace(" ", "_")
        response.set_data(
            app.json.dumps({"error": {"code": code, "message": exc.name + "."}})
        )
        response.content_type = "application/json"
        return response

    @app.errorhandler(Exception)
    def unexpected(exc):
        db.session.rollback()
        app.logger.error("Request failed (%s)", type(exc).__name__)
        return error("INTERNAL_SERVER_ERROR", "Internal server error.", 500)
