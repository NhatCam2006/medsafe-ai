"""payOS VietQR billing integration with HMAC-SHA256 verification and idempotent order crediting."""

from __future__ import annotations

import hashlib
import hmac
import json
import random
import time
from datetime import datetime, timedelta, timezone

import httpx

from app.app_db import get_app_conn
from app.config import (
    APP_BASE_URL,
    PAYOS_API_BASE,
    PAYOS_API_KEY,
    PAYOS_CHECKSUM_KEY,
    PAYOS_CLIENT_ID,
    SEPAY_ACCOUNT_NAME,
    SEPAY_ACCOUNT_NUMBER,
    SEPAY_BANK_CODE,
    SEPAY_WEBHOOK_API_KEY,
)
from urllib.parse import quote

PLANS = {
    "plus_month": {
        "code": "plus_month",
        "name": "MedSafe Plus (30 ngày)",
        "duration_days": 30,
        "amount_vnd": 49000,
        "description": "MedSafe Plus 30 ngay",
    },
    "plus_year": {
        "code": "plus_year",
        "name": "MedSafe Plus (365 ngày)",
        "duration_days": 365,
        "amount_vnd": 399000,
        "description": "MedSafe Plus 365 ngay",
    },
}


def is_sepay_configured() -> bool:
    return bool(SEPAY_BANK_CODE and SEPAY_ACCOUNT_NUMBER)


def verify_sepay_api_key(auth_header: str) -> bool:
    if not SEPAY_WEBHOOK_API_KEY:
        return True
    raw = (auth_header or "").strip()
    expected = f"Apikey {SEPAY_WEBHOOK_API_KEY}"
    return hmac.compare_digest(raw, expected)


def create_order_with_sepay(user: dict, plan_code: str) -> dict:
    plan = PLANS.get(plan_code)
    if not plan:
        raise ValueError("Gói dịch vụ không hợp lệ.")
    if not is_sepay_configured():
        raise RuntimeError(
            "Chưa cấu hình SEPAY_BANK_CODE và SEPAY_ACCOUNT_NUMBER trên backend."
        )

    order_code = _generate_order_code()
    amount = int(plan["amount_vnd"])
    memo = f"MS{order_code}"
    qr_url = (
        f"https://qr.sepay.vn/img?acc={quote(SEPAY_ACCOUNT_NUMBER)}"
        f"&bank={quote(SEPAY_BANK_CODE)}&amount={amount}"
        f"&des={quote(memo)}&template=compact"
    )
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)

    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO orders (
                    order_code, user_id, plan_code, amount_vnd, status,
                    checkout_url, qr_code, payment_link_id, expires_at
                )
                VALUES (%s, %s, %s, %s, 'pending', %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    order_code,
                    user["id"],
                    plan_code,
                    amount,
                    qr_url,
                    memo,
                    "sepay",
                    expires_at,
                ),
            )
            order = dict(cur.fetchone())
    order["bank_code"] = SEPAY_BANK_CODE
    order["account_number"] = SEPAY_ACCOUNT_NUMBER
    order["account_name"] = SEPAY_ACCOUNT_NAME
    order["memo"] = memo
    return order


def is_payos_configured() -> bool:
    return bool(PAYOS_CLIENT_ID and PAYOS_API_KEY and PAYOS_CHECKSUM_KEY)


def _generate_order_code() -> int:
    # payOS requires integer orderCode (<= 9007199254740991)
    return int(time.time() * 100) * 100 + random.randint(10, 99)


def _sign_data_dict(data: dict, checksum_key: str) -> str:
    sorted_keys = sorted(data.keys())
    parts = []
    for k in sorted_keys:
        v = data[k]
        if v is None or v == "null" or v == "undefined":
            val_str = ""
        elif isinstance(v, bool):
            val_str = "true" if v else "false"
        elif isinstance(v, (dict, list)):
            val_str = json.dumps(v, separators=(",", ":"), ensure_ascii=False)
        else:
            val_str = str(v)
        parts.append(f"{k}={val_str}")
    message = "&".join(parts)
    return hmac.new(
        checksum_key.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def verify_webhook_signature(payload: dict) -> bool:
    if not PAYOS_CHECKSUM_KEY:
        return False
    received = str(payload.get("signature") or "")
    data = payload.get("data")
    if not received or not isinstance(data, dict):
        return False
    expected = _sign_data_dict(data, PAYOS_CHECKSUM_KEY)
    return hmac.compare_digest(received, expected)


def create_order_with_payos(user: dict, plan_code: str) -> dict:
    plan = PLANS.get(plan_code)
    if not plan:
        raise ValueError("Gói dịch vụ không hợp lệ.")
    if not is_payos_configured():
        raise RuntimeError(
            "Chưa cấu hình PAYOS_CLIENT_ID / PAYOS_API_KEY / PAYOS_CHECKSUM_KEY trên backend."
        )

    order_code = _generate_order_code()
    amount = int(plan["amount_vnd"])
    description = plan["description"][:25]
    return_url = f"{APP_BASE_URL}/?billing=success&order={order_code}"
    cancel_url = f"{APP_BASE_URL}/?billing=cancel&order={order_code}"
    expired_at_ts = int((datetime.now(timezone.utc) + timedelta(minutes=15)).timestamp())

    sig_payload = {
        "amount": amount,
        "cancelUrl": cancel_url,
        "description": description,
        "orderCode": order_code,
        "returnUrl": return_url,
    }
    signature = _sign_data_dict(sig_payload, PAYOS_CHECKSUM_KEY)

    body = {
        "orderCode": order_code,
        "amount": amount,
        "description": description,
        "cancelUrl": cancel_url,
        "returnUrl": return_url,
        "expiredAt": expired_at_ts,
        "signature": signature,
    }
    headers = {
        "x-client-id": PAYOS_CLIENT_ID,
        "x-api-key": PAYOS_API_KEY,
        "Content-Type": "application/json",
    }

    resp = httpx.post(
        f"{PAYOS_API_BASE}/v2/payment-requests",
        json=body,
        headers=headers,
        timeout=15.0,
    )
    resp.raise_for_status()
    res_json = resp.json()
    if res_json.get("code") != "00" or not isinstance(res_json.get("data"), dict):
        raise RuntimeError(res_json.get("desc") or "payOS từ chối tạo mã thanh toán.")

    pdata = res_json["data"]
    checkout_url = str(pdata.get("checkoutUrl") or "")
    qr_code = str(pdata.get("qrCode") or "")
    payment_link_id = str(pdata.get("paymentLinkId") or "")
    expires_at = datetime.fromtimestamp(expired_at_ts, tz=timezone.utc)

    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO orders (
                    order_code, user_id, plan_code, amount_vnd, status,
                    checkout_url, qr_code, payment_link_id, expires_at
                )
                VALUES (%s, %s, %s, %s, 'pending', %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    order_code,
                    user["id"],
                    plan_code,
                    amount,
                    checkout_url,
                    qr_code,
                    payment_link_id,
                    expires_at,
                ),
            )
            order = cur.fetchone()
    return dict(order)


def fetch_payos_order_status(order_code: int) -> dict | None:
    if not is_payos_configured():
        return None
    headers = {
        "x-client-id": PAYOS_CLIENT_ID,
        "x-api-key": PAYOS_API_KEY,
    }
    resp = httpx.get(
        f"{PAYOS_API_BASE}/v2/payment-requests/{order_code}",
        headers=headers,
        timeout=10.0,
    )
    if resp.status_code != 200:
        return None
    res_json = resp.json()
    if res_json.get("code") != "00":
        return None
    return res_json.get("data")


def mark_order_paid_idempotent(
    order_code: int,
    amount_paid: int,
    event_key: str,
    raw_payload: dict,
    provider: str = "payos",
) -> dict:
    """
    Atomically verify amount, record webhook event key (preventing double credit),
    mark order paid, and extend user's Plus subscription.
    """
    with get_app_conn() as conn:
        with conn.cursor() as cur:
            # 1. Insert idempotency key; if already processed, return order without re-crediting
            cur.execute(
                """
                INSERT INTO webhook_events (provider, event_key, payload_json)
                VALUES (%s, %s, %s::jsonb)
                ON CONFLICT (provider, event_key) DO NOTHING
                RETURNING id
                """,
                (provider, event_key, json.dumps(raw_payload, ensure_ascii=False)),
            )
            ev_inserted = cur.fetchone()

            cur.execute(
                "SELECT * FROM orders WHERE order_code = %s FOR UPDATE",
                (order_code,),
            )
            order = cur.fetchone()
            if not order:
                return {"ok": False, "reason": "order_not_found"}

            if not ev_inserted or order["status"] == "paid":
                return {"ok": True, "already_processed": True, "order": dict(order)}

            if int(amount_paid) < int(order["amount_vnd"]):
                return {"ok": False, "reason": "amount_mismatch"}

            plan = PLANS.get(order["plan_code"])
            duration_days = int(plan["duration_days"]) if plan else 30

            now = datetime.now(timezone.utc)
            cur.execute(
                """
                UPDATE orders
                SET status = 'paid', paid_at = %s
                WHERE order_code = %s
                RETURNING *
                """,
                (now, order_code),
            )
            updated_order = cur.fetchone()

            cur.execute(
                "SELECT plan, expires_at FROM subscriptions WHERE user_id = %s FOR UPDATE",
                (order["user_id"],),
            )
            sub = cur.fetchone()
            base_time = now
            if sub and sub["plan"] == "plus" and sub["expires_at"]:
                existing_exp = sub["expires_at"]
                if existing_exp.tzinfo is None:
                    existing_exp = existing_exp.replace(tzinfo=timezone.utc)
                if existing_exp > now:
                    base_time = existing_exp

            new_expires = base_time + timedelta(days=duration_days)
            cur.execute(
                """
                INSERT INTO subscriptions (user_id, plan, expires_at, updated_at)
                VALUES (%s, 'plus', %s, %s)
                ON CONFLICT (user_id) DO UPDATE
                SET plan = 'plus', expires_at = EXCLUDED.expires_at, updated_at = EXCLUDED.updated_at
                """,
                (order["user_id"], new_expires, now),
            )
            return {
                "ok": True,
                "already_processed": False,
                "order": dict(updated_order),
                "expires_at": new_expires.isoformat(),
            }
