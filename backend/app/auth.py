"""Server-side JWT authentication helpers and FastAPI dependencies."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, Request

from app.app_db import get_app_conn, is_app_db_configured
from app.config import JWT_ALGORITHM, JWT_EXPIRE_DAYS, JWT_SECRET

AUTH_COOKIE_NAME = "medsafe_session"


def _require_jwt_secret() -> str:
    if not JWT_SECRET:
        raise HTTPException(
            status_code=503,
            detail="Backend chưa cấu hình JWT_SECRET.",
        )
    return JWT_SECRET


def create_access_token(user_id: str, email: str, role: str = "user") -> str:
    secret = _require_jwt_secret()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=JWT_EXPIRE_DAYS)).timestamp()),
    }
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


def extract_token_from_request(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            return token
    cookie_token = request.cookies.get(AUTH_COOKIE_NAME)
    if cookie_token:
        return cookie_token.strip()
    return None


def decode_access_token(token: str) -> dict | None:
    if not JWT_SECRET or not token:
        return None
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError:
        return None


def _load_user_by_id(user_id: str) -> dict | None:
    if not is_app_db_configured():
        return None
    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT u.id, u.email, u.name, u.picture, u.role, u.created_at, u.last_login_at,
                       COALESCE(s.plan, 'free') AS sub_plan,
                       s.expires_at AS sub_expires_at
                FROM users u
                LEFT JOIN subscriptions s ON s.user_id = u.id
                WHERE u.id = %s
                """,
                (user_id,),
            )
            return cur.fetchone()


def get_optional_user(request: Request) -> dict | None:
    token = extract_token_from_request(request)
    if not token:
        return None
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        return None
    return _load_user_by_id(str(payload["sub"]))


def get_current_user(request: Request) -> dict:
    user = get_optional_user(request)
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Vui lòng đăng nhập Google để tiếp tục sử dụng chức năng này.",
        )
    return user


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Bạn không có quyền truy cập trang quản trị.")
    return user
