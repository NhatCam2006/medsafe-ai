"""Plan entitlements and server-side atomic daily quota enforcement (Asia/Ho_Chi_Minh)."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.app_db import get_app_conn

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")

PLAN_LIMITS = {
    "free": {
        "ai_checks_per_day": 5,
        "rule_checks_per_day": 15,
        "resolve_calls_per_day": 40,
        "max_drugs_per_check": 6,
        "max_cabinet_profiles": 1,
        "max_drugs_per_profile": 5,
        "max_sessions": 10,
        "max_ingredient_interactions": 15,
        "ml_predictions": False,
        "pdf_watermark": True,
    },
    "plus": {
        "ai_checks_per_day": 100,
        "rule_checks_per_day": 200,
        "resolve_calls_per_day": 400,
        "max_drugs_per_check": 20,
        "max_cabinet_profiles": 5,
        "max_drugs_per_profile": 50,
        "max_sessions": 200,
        "max_ingredient_interactions": 100,
        "ml_predictions": True,
        "pdf_watermark": False,
    },
}

GUEST_LIMITS = {
    "max_ingredient_interactions": 5,
}


def today_vn():
    return datetime.now(VN_TZ).date()


def is_user_plus(user: dict | None) -> bool:
    if not user:
        return False
    if user.get("sub_plan") != "plus":
        return False
    expires_at = user.get("sub_expires_at")
    if not expires_at:
        return False
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at > datetime.now(timezone.utc)


def get_effective_plan(user: dict | None) -> str:
    return "plus" if is_user_plus(user) else "free"


def get_limits_for_user(user: dict | None) -> dict:
    return dict(PLAN_LIMITS[get_effective_plan(user)])


def get_user_usage_and_entitlements(user: dict) -> dict:
    plan = get_effective_plan(user)
    limits = PLAN_LIMITS[plan]
    today = today_vn()
    expires_at = user.get("sub_expires_at")
    expires_iso = expires_at.isoformat() if (plan == "plus" and expires_at) else None

    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT ai_checks, rule_checks, resolve_calls
                FROM user_usage_daily
                WHERE user_id = %s AND usage_date_vn = %s
                """,
                (user["id"], today),
            )
            usage = cur.fetchone() or {"ai_checks": 0, "rule_checks": 0, "resolve_calls": 0}
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM cabinet_items WHERE user_id = %s",
                (user["id"],),
            )
            cabinet_count = int(cur.fetchone()["cnt"])
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM cabinet_profiles WHERE user_id = %s",
                (user["id"],),
            )
            profile_count = int(cur.fetchone()["cnt"])
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM sessions WHERE user_id = %s",
                (user["id"],),
            )
            session_count = int(cur.fetchone()["cnt"])

    return {
        "plan": plan,
        "is_plus": plan == "plus",
        "expires_at": expires_iso,
        "usage_date_vn": today.isoformat(),
        "usage": {
            "ai_checks": int(usage["ai_checks"]),
            "rule_checks": int(usage["rule_checks"]),
            "resolve_calls": int(usage["resolve_calls"]),
            "cabinet_items": cabinet_count,
            "cabinet_profiles": profile_count,
            "sessions": session_count,
        },
        "limits": dict(limits),
    }


def try_consume_quota(user: dict, field: str) -> tuple[bool, int, int]:
    """
    Atomically increment a daily usage counter if below the user's plan limit.
    Returns (allowed, used_after, limit).
    """
    limits = get_limits_for_user(user)
    if field == "ai_checks":
        limit = limits["ai_checks_per_day"]
    elif field == "rule_checks":
        limit = limits["rule_checks_per_day"]
    elif field == "resolve_calls":
        limit = limits["resolve_calls_per_day"]
    else:
        raise ValueError(f"Unsupported quota field: {field}")

    today = today_vn()
    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO user_usage_daily (user_id, usage_date_vn, ai_checks, rule_checks, resolve_calls)
                VALUES (%s, %s, 0, 0, 0)
                ON CONFLICT (user_id, usage_date_vn) DO NOTHING
                """,
                (user["id"], today),
            )
            cur.execute(
                f"""
                UPDATE user_usage_daily
                SET {field} = {field} + 1
                WHERE user_id = %s AND usage_date_vn = %s AND {field} < %s
                RETURNING {field} AS used
                """,
                (user["id"], today, limit),
            )
            row = cur.fetchone()
            if not row:
                cur.execute(
                    f"SELECT {field} AS used FROM user_usage_daily WHERE user_id = %s AND usage_date_vn = %s",
                    (user["id"], today),
                )
                curr = cur.fetchone()
                return False, int(curr["used"] if curr else limit), limit
            return True, int(row["used"]), limit
