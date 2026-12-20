from flask import Blueprint, g, render_template, request
from sqlalchemy.exc import IntegrityError

from .auth_utils import issue_token, require_admin, require_auth
from .errors import error
from .extensions import db
from .models import BUILD_STAGES, User
from .validation import clean_string, invalid, payload

api = Blueprint("api", __name__)


@api.get("/health")
def health():
    return {"status": "ok"}


@api.get("/")
def tracker():
    return render_template("tracker.html", stages=BUILD_STAGES)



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
