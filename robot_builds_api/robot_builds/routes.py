from flask import Blueprint, g, request

from ..auth_utils import require_admin, require_auth
from ..errors import error
from ..extensions import db
from ..models import BUILD_STAGES, RobotBuild
from ..validation import clean_string, invalid, payload

bp = Blueprint("robot_builds", __name__)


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
    if (creating or request.method == "PUT" or "name" in data) and name is None:
        fields["name"] = "Enter a name between 1 and 255 characters."
    if data.get("description") is not None and (
        not isinstance(data["description"], str) or "\0" in data["description"]
    ):
        fields["description"] = "Enter text or null."
    if "stage" in data and data["stage"] not in BUILD_STAGES:
        fields["stage"] = "Choose a valid project stage."
    if not data and not creating:
        fields["body"] = "Supply a name, description, or stage."
    if fields:
        return invalid("Invalid build data.", fields)
    if name is not None:
        build.name = name
    if "description" in data or request.method == "PUT":
        build.description = data.get("description")
    if "stage" in data or request.method == "PUT":
        build.stage = data.get("stage", "Planned")
    if creating:
        db.session.add(build)
    db.session.commit()
    return {"data": build_json(build)}, 201 if creating else 200


def owned():
    return db.select(RobotBuild).where(RobotBuild.user_id == g.current_user_id)


def get_owned_build_or_404(build_id):
    if build_id <= 2**31 - 1:
        return db.session.scalar(owned().where(RobotBuild.id == build_id))
    return None


def parameter(key, default, maximum):
    values = request.args.getlist(key)
    if not values:
        return default
    value = values[0]
    if (
        len(values) != 1
        or len(value) > 10
        or not value.isascii()
        or not value.isdecimal()
        or not 1 <= int(value) <= maximum
    ):
        raise ValueError
    return int(value)


def listing(query, admin=False):
    try:
        page = parameter("page", 1, 2**31 - 1)
        size = parameter("per_page", 20, 50)
    except ValueError:
        return error("BAD_REQUEST", "Invalid pagination parameters.", 400)
    total = db.session.scalar(query.with_only_columns(db.func.count(RobotBuild.id)))
    pages = (total + size - 1) // size
    rows = (
        db.session.scalars(
            query.order_by(RobotBuild.id).offset((page - 1) * size).limit(size)
        )
        if page <= pages
        else []
    )
    data = {
        "items": [build_json(row) for row in rows],
        "pagination": {"page": page, "per_page": size, "total": total, "pages": pages},
    }
    if admin:
        data["role"] = "admin"
    return {"data": data}


@bp.get("/admin/robot-builds")
@require_admin
def admin_builds():
    return listing(db.select(RobotBuild), admin=True)


@bp.route("/robot-builds", methods=["GET", "POST"])
@bp.route("/robot_builds", methods=["GET", "POST"])
@require_auth
def builds():
    if request.method == "POST":
        return save_build(RobotBuild(user_id=g.current_user_id), creating=True)
    return listing(owned())


@bp.route("/robot-builds/<int:build_id>", methods=["GET", "PATCH", "PUT", "DELETE"])
@bp.route("/robot_builds/<int:build_id>", methods=["GET", "PATCH", "PUT", "DELETE"])
@require_auth
def build_detail(build_id):
    build = get_owned_build_or_404(build_id)
    if build is None:
        return error("NOT_FOUND", "Robot build not found.", 404)
    if request.method == "GET":
        return {"data": build_json(build)}
    if request.method in {"PATCH", "PUT"}:
        return save_build(build)
    db.session.delete(build)
    db.session.commit()
    return "", 204
