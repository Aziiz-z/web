"""
Auth routes:
  POST /auth/register  – create a new user account
  POST /auth/login     – authenticate and get JWT token
  GET  /auth/profile   – get current user profile (requires auth)
  PUT  /auth/profile   – update profile (requires auth)
"""
from flask import Blueprint, request, current_app, g
from pydantic import BaseModel, EmailStr, field_validator, ValidationError

from app import db
from app.database.models import User
from app.utils.response import success_response, error_response
from app.utils.auth import generate_token, login_required

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


# ============ Validation Schemas ============

class RegisterInput(BaseModel):
    username: str
    email: str
    password: str

    @field_validator("username")
    @classmethod
    def validate_username(cls, v):
        v = v.strip()
        if len(v) < 3 or len(v) > 80:
            raise ValueError("Username must be 3-80 characters")
        if not v.isalnum() and "_" not in v:
            raise ValueError("Username can only contain letters, numbers, and underscores")
        return v

    @field_validator("email")
    @classmethod
    def validate_email(cls, v):
        v = v.strip().lower()
        if "@" not in v or "." not in v:
            raise ValueError("Invalid email format")
        return v

    @field_validator("password")
    @classmethod
    def validate_password(cls, v):
        if len(v) < 6:
            raise ValueError("Password must be at least 6 characters")
        return v


class LoginInput(BaseModel):
    username: str
    password: str

    @field_validator("username", "password")
    @classmethod
    def not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError("Field cannot be empty")
        return v.strip()


class ProfileUpdateInput(BaseModel):
    username: str = None
    email: str = None

    @field_validator("username")
    @classmethod
    def validate_username(cls, v):
        if v is not None:
            v = v.strip()
            if len(v) < 3 or len(v) > 80:
                raise ValueError("Username must be 3-80 characters")
        return v

    @field_validator("email")
    @classmethod
    def validate_email(cls, v):
        if v is not None:
            v = v.strip().lower()
            if "@" not in v or "." not in v:
                raise ValueError("Invalid email format")
        return v


# ============ Endpoints ============

@auth_bp.route("/register", methods=["POST"])
def register():
    body = request.get_json(silent=True)
    if not body:
        return error_response("INVALID_JSON", "Request body must be valid JSON", status_code=400)

    try:
        data = RegisterInput(**body)
    except ValidationError as e:
        msgs = "; ".join(f"{err['loc'][-1]}: {err['msg']}" for err in e.errors())
        return error_response("VALIDATION_ERROR", msgs, status_code=400)

    # Check uniqueness
    if User.query.filter_by(username=data.username).first():
        return error_response("CONFLICT", "Username already exists", status_code=409)
    if User.query.filter_by(email=data.email).first():
        return error_response("CONFLICT", "Email already registered", status_code=409)

    user = User(
        username=data.username,
        email=data.email,
        role="user",
    )
    user.set_password(data.password)

    db.session.add(user)
    db.session.commit()

    token = generate_token(user.id, user.role)

    current_app.logger.info(f"POST /auth/register – new user: {user.username}")

    return success_response({
        "message": "Account created successfully",
        "user": user.to_dict(include_email=True),
        "token": token,
    }, status_code=201)


@auth_bp.route("/login", methods=["POST"])
def login():
    body = request.get_json(silent=True)
    if not body:
        return error_response("INVALID_JSON", "Request body must be valid JSON", status_code=400)

    try:
        data = LoginInput(**body)
    except ValidationError as e:
        msgs = "; ".join(f"{err['loc'][-1]}: {err['msg']}" for err in e.errors())
        return error_response("VALIDATION_ERROR", msgs, status_code=400)

    # Find user by username or email
    user = User.query.filter(
        (User.username == data.username) | (User.email == data.username)
    ).first()

    if not user or not user.check_password(data.password):
        current_app.logger.warning(f"POST /auth/login – failed attempt for: {data.username}")
        return error_response("UNAUTHORIZED", "Invalid username or password", status_code=401)

    if not user.is_active:
        return error_response("FORBIDDEN", "Account is disabled", status_code=403)

    token = generate_token(user.id, user.role)

    current_app.logger.info(f"POST /auth/login – success: {user.username}")

    return success_response({
        "message": "Login successful",
        "user": user.to_dict(include_email=True),
        "token": token,
    })


@auth_bp.route("/profile", methods=["GET"])
@login_required
def get_profile():
    user = g.current_user
    valuation_count = user.valuations.count()

    return success_response({
        "user": user.to_dict(include_email=True),
        "total_valuations": valuation_count,
    })


@auth_bp.route("/profile", methods=["PUT"])
@login_required
def update_profile():
    body = request.get_json(silent=True)
    if not body:
        return error_response("INVALID_JSON", "Request body must be valid JSON", status_code=400)

    try:
        data = ProfileUpdateInput(**body)
    except ValidationError as e:
        msgs = "; ".join(f"{err['loc'][-1]}: {err['msg']}" for err in e.errors())
        return error_response("VALIDATION_ERROR", msgs, status_code=400)

    user = g.current_user

    if data.username and data.username != user.username:
        existing = User.query.filter_by(username=data.username).first()
        if existing:
            return error_response("CONFLICT", "Username already taken", status_code=409)
        user.username = data.username

    if data.email and data.email != user.email:
        existing = User.query.filter_by(email=data.email).first()
        if existing:
            return error_response("CONFLICT", "Email already registered", status_code=409)
        user.email = data.email

    db.session.commit()

    current_app.logger.info(f"PUT /auth/profile – updated: {user.username}")

    return success_response({
        "message": "Profile updated successfully",
        "user": user.to_dict(include_email=True),
    })
