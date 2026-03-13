"""
JWT Authentication helpers.
- Token generation / validation
- Decorators for protected routes (@login_required, @admin_required)
"""
import os
import jwt
import functools
from datetime import datetime, timedelta
from flask import request, current_app, g
from app.utils.response import error_response


SECRET_KEY = os.getenv("JWT_SECRET_KEY", "car-pricing-secret-key-change-in-production")
TOKEN_EXPIRY_HOURS = int(os.getenv("TOKEN_EXPIRY_HOURS", "24"))


def generate_token(user_id: int, role: str) -> str:
    """Create a JWT token for the given user."""
    payload = {
        "user_id": user_id,
        "role": role,
        "exp": datetime.utcnow() + timedelta(hours=TOKEN_EXPIRY_HOURS),
        "iat": datetime.utcnow(),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


def decode_token(token: str) -> dict:
    """Decode and validate a JWT token. Returns payload or raises."""
    return jwt.decode(token, SECRET_KEY, algorithms=["HS256"])


def _get_current_user():
    """Extract user from Authorization header. Sets g.current_user."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None

    token = auth_header.split(" ", 1)[1]
    try:
        payload = decode_token(token)
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

    from app.database.models import User
    user = User.query.get(payload["user_id"])
    if user and user.is_active:
        return user
    return None


def login_required(f):
    """Decorator: requires a valid JWT token."""
    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        user = _get_current_user()
        if user is None:
            return error_response(
                "UNAUTHORIZED",
                "Authentication required. Please provide a valid Bearer token.",
                status_code=401
            )
        g.current_user = user
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    """Decorator: requires a valid JWT token with role='admin'."""
    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        user = _get_current_user()
        if user is None:
            return error_response(
                "UNAUTHORIZED",
                "Authentication required.",
                status_code=401
            )
        if user.role != "admin":
            return error_response(
                "FORBIDDEN",
                "Admin access required.",
                status_code=403
            )
        g.current_user = user
        return f(*args, **kwargs)
    return wrapper


def optional_auth(f):
    """Decorator: attaches user if token present, but doesn't require it."""
    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        g.current_user = _get_current_user()  # None for guests
        return f(*args, **kwargs)
    return wrapper
