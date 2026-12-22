"""Cloud persistence services for user sessions and multi-profile medicine cabinet."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException

from app.app_db import get_app_conn
from app.services.quotas import get_limits_for_user


def ensure_default_profile(user_id: str) -> dict:
    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM cabinet_profiles
                WHERE user_id = %s
                ORDER BY is_default DESC, created_at ASC
                LIMIT 1
                """,
                (user_id,),
            )
            row = cur.fetchone()
            if row:
                return dict(row)
            pid = f"prof-{uuid.uuid4().hex[:12]}"
            cur.execute(
                """
                INSERT INTO cabinet_profiles (id, user_id, name, is_default)
                VALUES (%s, %s, 'Bản thân', TRUE)
                RETURNING *
                """,
                (pid, user_id),
            )
            return dict(cur.fetchone())


def list_cabinet(user: dict) -> dict:
    default_prof = ensure_default_profile(user["id"])
    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, name, is_default, created_at
                FROM cabinet_profiles
                WHERE user_id = %s
                ORDER BY is_default DESC, created_at ASC
                """,
                (user["id"],),
            )
            profiles = [dict(r) for r in cur.fetchall()]
            cur.execute(
                """
                SELECT id, profile_id, drug_id, ten_thuoc_short, hoat_chat_raw,
                       ham_luong, is_herbal, is_het_han, active, note, added_at
                FROM cabinet_items
                WHERE user_id = %s
                ORDER BY added_at DESC
                """,
                (user["id"],),
            )
            items = [dict(r) for r in cur.fetchall()]
    return {
        "default_profile_id": default_prof["id"],
        "profiles": profiles,
        "items": items,
    }


def create_cabinet_profile(user: dict, name: str) -> dict:
    clean = (name or "").strip()[:60]
    if not clean:
        raise HTTPException(status_code=422, detail="Tên hồ sơ không được để trống.")
    limits = get_limits_for_user(user)
    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM cabinet_profiles WHERE user_id = %s",
                (user["id"],),
            )
            cnt = int(cur.fetchone()["cnt"])
            if cnt >= limits["max_cabinet_profiles"]:
                raise HTTPException(
                    status_code=403,
                    detail=f"Gói hiện tại chỉ hỗ trợ tối đa {limits['max_cabinet_profiles']} hồ sơ tủ thuốc. Nâng cấp Plus để thêm hồ sơ người thân.",
                )
            pid = f"prof-{uuid.uuid4().hex[:12]}"
            cur.execute(
                """
                INSERT INTO cabinet_profiles (id, user_id, name, is_default)
                VALUES (%s, %s, %s, FALSE)
                RETURNING id, name, is_default, created_at
                """,
                (pid, user["id"], clean),
            )
            return dict(cur.fetchone())


def add_cabinet_item(user: dict, data: dict) -> dict:
    limits = get_limits_for_user(user)
    profile_id = data.get("profile_id") or ensure_default_profile(user["id"])["id"]
    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM cabinet_profiles WHERE id = %s AND user_id = %s",
                (profile_id, user["id"]),
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ tủ thuốc.")

            cur.execute(
                "SELECT id FROM cabinet_items WHERE profile_id = %s AND drug_id = %s",
                (profile_id, int(data["drug_id"])),
            )
            existing = cur.fetchone()
            if existing:
                cur.execute(
                    """
                    SELECT id, profile_id, drug_id, ten_thuoc_short, hoat_chat_raw,
                           ham_luong, is_herbal, is_het_han, active, note, added_at
                    FROM cabinet_items WHERE id = %s
                    """,
                    (existing["id"],),
                )
                return dict(cur.fetchone())

            cur.execute(
                "SELECT COUNT(*) AS cnt FROM cabinet_items WHERE profile_id = %s AND user_id = %s",
                (profile_id, user["id"]),
            )
            cnt = int(cur.fetchone()["cnt"])
            if cnt >= limits["max_drugs_per_profile"]:
                raise HTTPException(
                    status_code=403,
                    detail=f"Gói hiện tại lưu tối đa {limits['max_drugs_per_profile']} thuốc/hồ sơ. Nâng cấp Plus để mở rộng tủ thuốc.",
                )

            item_id = f"ci-{uuid.uuid4().hex[:12]}"
            cur.execute(
                """
                INSERT INTO cabinet_items (
                    id, profile_id, user_id, drug_id, ten_thuoc_short, hoat_chat_raw,
                    ham_luong, is_herbal, is_het_han, active, note
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id, profile_id, drug_id, ten_thuoc_short, hoat_chat_raw,
                          ham_luong, is_herbal, is_het_han, active, note, added_at
                """,
                (
                    item_id,
                    profile_id,
                    user["id"],
                    int(data["drug_id"]),
                    str(data["ten_thuoc_short"])[:200],
                    str(data.get("hoat_chat_raw") or "")[:400],
                    str(data.get("ham_luong") or "")[:200],
                    bool(data.get("is_herbal")),
                    bool(data.get("is_het_han")),
                    data.get("active") is not False,
                    str(data.get("note") or "")[:300],
                ),
            )
            return dict(cur.fetchone())


def update_cabinet_item(user: dict, item_id: str, active: bool | None, note: str | None) -> dict:
    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM cabinet_items WHERE id = %s AND user_id = %s",
                (item_id, user["id"]),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Không tìm thấy thuốc trong tủ.")
            new_active = row["active"] if active is None else bool(active)
            new_note = row["note"] if note is None else str(note)[:300]
            cur.execute(
                """
                UPDATE cabinet_items
                SET active = %s, note = %s
                WHERE id = %s AND user_id = %s
                RETURNING id, profile_id, drug_id, ten_thuoc_short, hoat_chat_raw,
                          ham_luong, is_herbal, is_het_han, active, note, added_at
                """,
                (new_active, new_note, item_id, user["id"]),
            )
            return dict(cur.fetchone())


def delete_cabinet_item(user: dict, item_id: str) -> None:
    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM cabinet_items WHERE id = %s AND user_id = %s",
                (item_id, user["id"]),
            )


def _messages_have_high_risk(messages: list) -> bool:
    for m in messages or []:
        if isinstance(m, dict) and m.get("role") == "analysis":
            d = m.get("data") or {}
            if d.get("duplicate_ingredients"):
                return True
            if any(it.get("level") == "Major" for it in (d.get("interactions") or [])):
                return True
    return False


def list_sessions(user: dict) -> list[dict]:
    limits = get_limits_for_user(user)
    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, title, pinned, has_high_risk, messages_json, created_at, updated_at
                FROM sessions
                WHERE user_id = %s
                ORDER BY pinned DESC, updated_at DESC
                LIMIT %s
                """,
                (user["id"], limits["max_sessions"]),
            )
            rows = cur.fetchall()
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "pinned": bool(r["pinned"]),
            "hasHighRisk": bool(r["has_high_risk"]),
            "messages": r["messages_json"] if isinstance(r["messages_json"], list) else [],
            "createdAt": int(r["created_at"].timestamp() * 1000) if r["created_at"] else 0,
            "updatedAt": int(r["updated_at"].timestamp() * 1000) if r["updated_at"] else 0,
        }
        for r in rows
    ]


def upsert_session(user: dict, payload: dict) -> dict:
    sid = str(payload.get("id") or f"s-{uuid.uuid4().hex[:12]}")[:100]
    title = str(payload.get("title") or "Phiên kiểm tra mới").strip()[:200]
    pinned = bool(payload.get("pinned", False))
    messages = payload.get("messages") if isinstance(payload.get("messages"), list) else []
    high_risk = _messages_have_high_risk(messages)
    now = datetime.now(timezone.utc)

    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO sessions (id, user_id, title, pinned, has_high_risk, messages_json, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s, %s)
                ON CONFLICT (id) DO UPDATE
                SET title = EXCLUDED.title,
                    pinned = EXCLUDED.pinned,
                    has_high_risk = EXCLUDED.has_high_risk,
                    messages_json = EXCLUDED.messages_json,
                    updated_at = EXCLUDED.updated_at
                WHERE sessions.user_id = %s
                RETURNING id, title, pinned, has_high_risk, created_at, updated_at
                """,
                (
                    sid,
                    user["id"],
                    title,
                    pinned,
                    high_risk,
                    json.dumps(messages, ensure_ascii=False),
                    now,
                    now,
                    user["id"],
                ),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=403, detail="Không thể ghi đè phiên của tài khoản khác.")
            return {
                "id": row["id"],
                "title": row["title"],
                "pinned": bool(row["pinned"]),
                "hasHighRisk": bool(row["has_high_risk"]),
                "createdAt": int(row["created_at"].timestamp() * 1000),
                "updatedAt": int(row["updated_at"].timestamp() * 1000),
            }


def delete_session(user: dict, session_id: str) -> None:
    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM sessions WHERE id = %s AND user_id = %s",
                (session_id, user["id"]),
            )
