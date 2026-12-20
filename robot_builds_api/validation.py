from flask import request

from .errors import error


def payload():
    value = request.get_json(silent=True)
    return value if isinstance(value, dict) else {}


def clean_string(value, maximum):
    if isinstance(value, str) and "\0" not in value:
        value = value.strip()
        if 1 <= len(value) <= maximum:
            return value
    return None


def invalid(message, fields):
    return error("VALIDATION_ERROR", message, 400, fields)
