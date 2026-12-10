from datetime import datetime, timedelta, timezone
from functools import wraps
from typing import Any, Callable, Dict, Optional, Tuple
import uuid

import jwt
from flask import g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from services.store import utc_now_iso


def sanitize_user(user: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "uid": user.get("uid"),
        "name": user.get("name"),
        "email": user.get("email"),
        "student_id": user.get("student_id", ""),
        "campus_department": user.get("campus_department", ""),
        "role": user.get("role", "student"),
        "active": user.get("active", True),
        "created_at": user.get("created_at"),
    }


def issue_jwt(user: Dict[str, Any]) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user["uid"],
        "email": user["email"],
        "role": user.get("role", "student"),
        "name": user.get("name", ""),
        "iat": now,
        "exp": now + timedelta(hours=Config.JWT_EXPIRY_HOURS),
    }
    return jwt.encode(payload, Config.JWT_SECRET, algorithm="HS256")


def decode_token(token: str, store: Any) -> Optional[Dict[str, Any]]:
    # 1. Try local HS256 JWT first
    try:
        payload = jwt.decode(token, Config.JWT_SECRET, algorithms=["HS256"])
        uid = payload.get("sub")
        if uid:
            user = store.get_doc("users", uid, id_field="uid")
            if user and user.get("active", True):
                return user
    except jwt.PyJWTError:
        pass

    # 2. If Firebase mode is active, try verifying Firebase ID Token
    if getattr(store, "mode", "") == "firebase":
        try:
            from firebase_admin import auth as fb_auth

            decoded = fb_auth.verify_id_token(token)
            uid = decoded.get("uid")
            email = decoded.get("email", "")
            user = store.get_doc("users", uid, id_field="uid")
            if not user:
                user = {
                    "uid": uid,
                    "name": decoded.get("name") or email.split("@")[0],
                    "email": email,
                    "student_id": "",
                    "campus_department": "",
                    "role": "student",
                    "active": True,
                    "created_at": utc_now_iso(),
                }
                store.upsert_doc("users", uid, user, id_field="uid")
            return user if user.get("active", True) else None
        except Exception:
            return None

    return None


def register_user(store: Any, payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str], int]:
    name = (payload.get("name") or "").strip()
    email = (payload.get("email") or "").strip().lower()
    password = payload.get("password") or ""
    student_id = (payload.get("student_id") or "").strip()
    department = (payload.get("campus_department") or "").strip()

    if not name or not email or not password:
        return None, "Name, email, and password are required.", 400
    if "@" not in email:
        return None, "Please enter a valid campus email address.", 400
    if len(password) < 6:
        return None, "Password must be at least 6 characters long.", 400

    existing = [u for u in store.list_docs("users") if (u.get("email") or "").lower() == email]
    if existing:
        return None, "An account with this email already exists.", 409

    # Self-registration is always student role; admins are provisioned or promoted by an existing admin.
    uid = f"user-{uuid.uuid4().hex[:12]}"
    user = {
        "uid": uid,
        "name": name,
        "email": email,
        "student_id": student_id,
        "campus_department": department,
        "role": "student",
        "password_hash": generate_password_hash(password),
        "active": True,
        "created_at": utc_now_iso(),
    }
    store.upsert_doc("users", uid, user, id_field="uid")
    token = issue_jwt(user)
    return {"token": token, "user": sanitize_user(user)}, None, 201


def login_user(store: Any, payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str], int]:
    email = (payload.get("email") or "").strip().lower()
    password = payload.get("password") or ""

    if not email or not password:
        return None, "Email and password are required.", 400

    matches = [u for u in store.list_docs("users") if (u.get("email") or "").lower() == email]
    if not matches:
        return None, "Invalid email or password.", 401

    user = matches[0]
    if not user.get("active", True):
        return None, "This account has been deactivated. Contact Campus Admin.", 403

    pw_hash = user.get("password_hash", "")
    if not pw_hash or not check_password_hash(pw_hash, password):
        return None, "Invalid email or password.", 401

    token = issue_jwt(user)
    return {"token": token, "user": sanitize_user(user)}, None, 200


def get_request_user(store: Any) -> Optional[Dict[str, Any]]:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None
    token = auth_header[7:].strip()
    if not token:
        return None
    return decode_token(token, store)


def require_auth(store_getter: Callable[[], Any], admin_only: bool = False):
    def decorator(fn: Callable[..., Any]):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            store = store_getter()
            user = get_request_user(store)
            if not user:
                return jsonify({"error": "Authentication required."}), 401
            if admin_only and user.get("role") != "admin":
                return jsonify({"error": "Administrator privileges required."}), 403
            g.current_user = user
            return fn(*args, **kwargs)

        return wrapper

    return decorator
