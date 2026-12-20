from flask import Blueprint, g, render_template, request
from sqlalchemy.exc import IntegrityError

from .auth_utils import issue_token, require_auth, require_admin
from .errors import error
from .extensions import db
from .models import BUILD_STAGES, RobotBuild, User

api = Blueprint("api", __name__)


@api.get("/health")
def health():
    return {"status": "ok"}


@api.get("/")
def tracker():
    return render_template("tracker.html", stages=BUILD_STAGES)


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


def profile(user):
    return {
        "id": user.id,
        "email": user.email,
        "created_at": user.created_at.isoformat() + "Z",
    }


def save_profile(user, status):
    email = user.email
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        if db.session.scalar(db.select(User.id).where(User.email == email)):
            return error("EMAIL_TAKEN", "Email is already registered.", 409)
        raise
    return ({"user": profile(user)} if status == 201 else profile(user)), status


def credentials(data):
    email = clean_string(data.get("email"), 255)
    password = data.get("password")
    fields = {key: "Unsupported field." for key in data.keys() - {"email", "password"}}
    if not email or len(email.lower()) > 255:
        fields["email"] = "Enter an email between 1 and 255 characters."
    if (
        not isinstance(password, str)
        or not 8 <= len(password) <= 128
        or not password.strip()
    ):
        fields["password"] = "Enter a nonblank password between 8 and 128 characters."
    return email.lower() if email else None, password, fields


@api.post("/registration")
@api.post("/register")
@api.post("/auth/register")
def register():
    email, password, fields = credentials(payload())
    if fields:
        return invalid("Invalid registration data.", fields)
    user = User(email=email, role="user")
    user.set_password(password)
    db.session.add(user)
    return save_profile(user, 201)


@api.post("/login")
@api.post("/auth/login")
def login():
    email, password, fields = credentials(payload())
    if fields:
        return invalid("Invalid login data.", fields)
    user = db.session.scalar(db.select(User).where(User.email == email))
    if not user or not user.check_password(password):
        return error("INVALID_CREDENTIALS", "Invalid email or password.", 401)
    return {"access_token": issue_token(user)}


@api.route("/me", methods=["GET", "PATCH", "PUT"])
@require_auth
def me():
    user = g.current_user
    if request.method == "GET":
        return profile(user)
    data = payload()
    email = clean_string(data.get("email"), 255)
    fields = {key: "Field cannot be updated." for key in data.keys() - {"email"}}
    if not email or len(email.lower()) > 255:
        fields["email"] = "Enter an email between 1 and 255 characters."
    if fields:
        return invalid("Invalid profile data.", fields)
    user.email = email.lower()
    return save_profile(user, 200)


@api.get("/admin/ping")
@require_admin
def admin_ping():
    return {"message": "Admin access granted."}


def visible_builds():
    query = db.select(RobotBuild)
    if g.current_user.role != "admin":
        query = query.where(RobotBuild.user_id == g.current_user_id)
    return query


def build_json(build):
    return {
        "id": build.id,
        "name": build.name,
        "description": build.description,
        "stage": build.stage,
        "user_id": build.user_id,
        "created_at": build.created_at.isoformat() + "Z",
    }


def save_build(build, creating=False):
    data = payload()
    fields = {
        key: "Field cannot be set."
        for key in data.keys() - {"name", "description", "stage"}
    }
    name = clean_string(data.get("name"), 255)
    if (creating or "name" in data) and name is None:
        fields["name"] = "Enter a name between 1 and 255 characters."
    if data.get("description") is not None and not isinstance(data["description"], str):
        fields["description"] = "Enter text or null."
    if "stage" in data and data["stage"] not in BUILD_STAGES:
        fields["stage"] = "Choose a valid project stage."
    if not data and not creating:
        fields["body"] = "Supply a name, description, or stage."
    if fields:
        return invalid("Invalid build data.", fields)
    if name is not None:
        build.name = name
    if "description" in data:
        build.description = data["description"]
    if "stage" in data:
        build.stage = data["stage"]
    if creating:
        db.session.add(build)
    db.session.commit()
    return {"robot_build": build_json(build)}, 201 if creating else 200


@api.route("/robot-builds", methods=["GET", "POST"])
@require_auth
def builds():
    if request.method == "POST":
        return save_build(RobotBuild(user_id=g.current_user_id), creating=True)
    rows = db.session.scalars(visible_builds().order_by(RobotBuild.id))
    return {"robot_builds": [build_json(row) for row in rows]}


@api.route("/robot-builds/<int:build_id>", methods=["GET", "PATCH", "DELETE"])
@require_auth
def build_detail(build_id):
    build = None
    if build_id <= 2**63 - 1:
        build = db.session.scalar(visible_builds().where(RobotBuild.id == build_id))
    if build is None:
        return error("NOT_FOUND", "Build not found.", 404)
    if request.method == "GET":
        return {"robot_build": build_json(build)}
    if request.method == "PATCH":
        return save_build(build)
    db.session.delete(build)
    db.session.commit()
    return "", 204
