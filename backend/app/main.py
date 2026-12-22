"""FastAPI entrypoint for MedSafe AI (Freemium + Plus SaaS)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.app_db import get_app_conn, init_app_db, is_app_db_configured
from app.auth import (
    AUTH_COOKIE_NAME,
    create_access_token,
    get_current_user,
    get_optional_user,
    require_admin,
)
from app.config import (
    ADMIN_EMAILS,
    ALLOWED_ORIGINS,
    DEMO_BILLING_ENABLED,
    GOOGLE_CLIENT_ID,
    GROQ_API_KEY,
    GROQ_REPORT_MODEL,
    JWT_EXPIRE_DAYS,
)
from app.db import get_conn
from app.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    BillingOrderCreate,
    CabinetItemCreate,
    CabinetItemUpdate,
    CabinetProfileCreate,
    DrugAutocompleteResponse,
    DrugDetailResponse,
    DrugSearchResponse,
    GoogleAuthRequest,
    GoogleUserResponse,
    HealthResponse,
    IngredientInteractionsResponse,
    ResolveRequest,
    ResolveResponse,
    SessionUpsertRequest,
)
from app.services.billing import (
    PLANS,
    create_order_with_payos,
    create_order_with_sepay,
    fetch_payos_order_status,
    is_payos_configured,
    is_sepay_configured,
    mark_order_paid_idempotent,
    verify_sepay_api_key,
    verify_webhook_signature,
)
import re
from app.services.checker import run_deterministic_checks
from app.services.drugs import (
    autocomplete_drugs,
    get_drug_detail,
    get_ingredient_interactions,
    search_drugs,
)
from app.services.llm import extract_drug_queries, generate_explanation
from app.services.quotas import (
    GUEST_LIMITS,
    get_effective_plan,
    get_limits_for_user,
    get_user_usage_and_entitlements,
    is_user_plus,
    today_vn,
    try_consume_quota,
)
from app.services.rag import retrieve_evidence
from app.services.resolver import resolve_queries
from app.services.user_data import (
    add_cabinet_item,
    create_cabinet_profile,
    delete_cabinet_item,
    delete_session,
    ensure_default_profile,
    list_cabinet,
    list_sessions,
    update_cabinet_item,
    upsert_session,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if is_app_db_configured():
        init_app_db()
    yield


app = FastAPI(title="MedSafe AI API", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    with get_conn() as conn:
        vn_drugs = conn.execute("SELECT COUNT(*) FROM vn_drugs").fetchone()[0]
        ddinter_drugs = conn.execute("SELECT COUNT(*) FROM ddinter_drugs").fetchone()[0]
        ddinter_pairs = conn.execute("SELECT COUNT(*) FROM ddinter_pairs").fetchone()[0]
        ingredient_alias = conn.execute("SELECT COUNT(*) FROM ingredient_alias").fetchone()[0]
        rag_chunks = conn.execute("SELECT COUNT(*) FROM rag_chunks").fetchone()[0]

    return HealthResponse(
        status="ok",
        vn_drugs=vn_drugs,
        ddinter_drugs=ddinter_drugs,
        ddinter_pairs=ddinter_pairs,
        ingredient_alias=ingredient_alias,
        rag_chunks=rag_chunks,
        ai_configured=bool(GROQ_API_KEY),
        ai_model=GROQ_REPORT_MODEL,
    )


# ================= AUTH (Google OAuth + Server-side JWT) =================

@app.post("/api/auth/google", response_model=GoogleUserResponse)
def auth_google(req: GoogleAuthRequest, response: Response) -> GoogleUserResponse:
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(
            status_code=503,
            detail="Backend chưa cấu hình GOOGLE_CLIENT_ID.",
        )
    if not is_app_db_configured():
        raise HTTPException(
            status_code=503,
            detail="Backend chưa cấu hình DATABASE_URL.",
        )
    try:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token

        info = id_token.verify_oauth2_token(
            req.credential,
            google_requests.Request(),
            GOOGLE_CLIENT_ID,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=401,
            detail=f"Token Google không hợp lệ: {exc}",
        ) from exc

    sub = str(info.get("sub", ""))
    email = str(info.get("email", "")).lower().strip()
    name = str(info.get("name") or email or "User")
    picture = str(info.get("picture") or "")
    role = "admin" if email in ADMIN_EMAILS else "user"
    now = datetime.now(timezone.utc)

    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (id, email, name, picture, role, created_at, last_login_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE
                SET email = EXCLUDED.email,
                    name = EXCLUDED.name,
                    picture = EXCLUDED.picture,
                    role = CASE WHEN users.role = 'admin' THEN 'admin' ELSE EXCLUDED.role END,
                    last_login_at = EXCLUDED.last_login_at
                RETURNING id, email, name, picture, role
                """,
                (sub, email, name, picture, role, now, now),
            )
            user_row = dict(cur.fetchone())
            cur.execute(
                """
                INSERT INTO subscriptions (user_id, plan, updated_at)
                VALUES (%s, 'free', %s)
                ON CONFLICT (user_id) DO NOTHING
                """,
                (sub, now),
            )
            cur.execute(
                "SELECT plan AS sub_plan, expires_at AS sub_expires_at FROM subscriptions WHERE user_id = %s",
                (sub,),
            )
            sub_row = cur.fetchone() or {"sub_plan": "free", "sub_expires_at": None}
            user_row.update(sub_row)

    ensure_default_profile(sub)
    token = create_access_token(sub, email, user_row["role"])
    entitlements = get_user_usage_and_entitlements(user_row)

    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=True,
        max_age=JWT_EXPIRE_DAYS * 86400,
    )

    return GoogleUserResponse(
        sub=sub,
        email=email,
        name=name,
        picture=picture,
        role=user_row["role"],
        access_token=token,
        entitlements=entitlements,
    )


@app.get("/api/auth/me")
def auth_me(user: dict = Depends(get_current_user)) -> dict:
    return {
        "sub": user["id"],
        "email": user["email"],
        "name": user["name"],
        "picture": user["picture"],
        "role": user["role"],
        "entitlements": get_user_usage_and_entitlements(user),
    }


@app.post("/api/auth/logout")
def auth_logout(response: Response) -> dict:
    response.delete_cookie(AUTH_COOKIE_NAME)
    return {"ok": True}


# ================= CORE CHECKER (Auth-gated & Quota-enforced) =================

@app.post("/api/resolve", response_model=ResolveResponse)
def resolve(req: ResolveRequest, user: dict = Depends(get_current_user)) -> ResolveResponse:
    allowed, used, limit = try_consume_quota(user, "resolve_calls")
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Bạn đã vượt giới hạn tìm thuốc hôm nay ({used}/{limit} lượt).",
        )

    if req.queries:
        cleaned = [q.strip() for q in req.queries if q and q.strip()]
        if not cleaned:
            raise HTTPException(status_code=422, detail="Danh sách thuốc không hợp lệ.")
        return ResolveResponse(
            results=resolve_queries(cleaned),
            extracted_queries=cleaned,
            extract_mode="direct",
        )

    if req.text and req.text.strip():
        extracted, mode = extract_drug_queries(req.text.strip())
        if not extracted:
            return ResolveResponse(results=[], extracted_queries=[], extract_mode=mode)
        return ResolveResponse(
            results=resolve_queries(extracted),
            extracted_queries=extracted,
            extract_mode=mode,
        )

    raise HTTPException(status_code=422, detail="Vui lòng nhập tên thuốc hoặc nội dung cần kiểm tra.")


@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze(req: AnalyzeRequest, user: dict = Depends(get_current_user)) -> AnalyzeResponse:
    limits = get_limits_for_user(user)
    max_drugs = limits["max_drugs_per_check"]
    if len(req.drug_ids) > max_drugs:
        raise HTTPException(
            status_code=403,
            detail=f"Gói hiện tại hỗ trợ tối đa {max_drugs} thuốc mỗi lần kiểm tra. Nâng cấp Plus để kiểm tra tới 20 thuốc.",
        )

    quota_field = "ai_checks" if req.include_ai else "rule_checks"
    allowed, used, limit = try_consume_quota(user, quota_field)
    if not allowed:
        if req.include_ai:
            ent = get_user_usage_and_entitlements(user)
            rem_rule = max(0, ent["limits"]["rule_checks_per_day"] - ent["usage"]["rule_checks"])
            raise HTTPException(
                status_code=429,
                detail={
                    "code": "AI_QUOTA_EXCEEDED",
                    "message": f"Bạn đã dùng hết {limit} lượt kiểm tra kèm AI hôm nay. Còn {rem_rule} lượt kiểm tra nhanh không AI, hoặc nâng cấp Plus để tiếp tục.",
                    "remaining_rule": rem_rule,
                },
            )
        raise HTTPException(
            status_code=429,
            detail={
                "code": "RULE_QUOTA_EXCEEDED",
                "message": f"Bạn đã dùng hết {limit} lượt kiểm tra nhanh hôm nay.",
            },
        )

    checks = run_deterministic_checks(req.drug_ids)
    interactions = checks["interactions"]

    # Server-side enforcement: NEVER leak ML predictions in JSON to Free users
    if not limits["ml_predictions"]:
        for it in interactions:
            it.ml_pred_level = None
            it.ml_confidence = None
            it.ml_model = None

    evidence = retrieve_evidence(
        checks["selected_drugs"],
        checks["duplicate_ingredients"],
        interactions,
    )
    explanation, ai_mode, ai_note = generate_explanation(
        checks["selected_drugs"],
        checks["duplicate_ingredients"],
        interactions,
        checks["herbal_warnings"],
        checks["unmapped_warnings"],
        evidence,
        include_ai=req.include_ai,
    )
    return AnalyzeResponse(
        selected_drugs=checks["selected_drugs"],
        duplicate_ingredients=checks["duplicate_ingredients"],
        interactions=interactions,
        herbal_warnings=checks["herbal_warnings"],
        unmapped_warnings=checks["unmapped_warnings"],
        evidence=evidence,
        explanation=explanation,
        ai_mode=ai_mode,
        ai_note=ai_note,
    )


# ================= PUBLIC DRUG DIRECTORY (SEO & Trust) =================

@app.get("/api/drugs/autocomplete", response_model=DrugAutocompleteResponse)
def drugs_autocomplete(
    q: str = Query(..., min_length=1, max_length=120),
    limit: int = Query(default=8, ge=1, le=20),
) -> DrugAutocompleteResponse:
    return DrugAutocompleteResponse(items=autocomplete_drugs(q, limit=limit))


@app.get("/api/drugs/search", response_model=DrugSearchResponse)
def drugs_search(
    q: str = Query(default="", max_length=120),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    drug_type: str = Query(default="all", pattern="^(all|western|herbal)$"),
    active_only: bool = Query(default=False),
    user: dict | None = Depends(get_optional_user),
) -> DrugSearchResponse:
    # Basic crawl limit for unauthenticated guests
    if not user and page > 20:
        raise HTTPException(
            status_code=401,
            detail="Vui lòng đăng nhập Google để xem tiếp các trang sau.",
        )
    data = search_drugs(
        q=q,
        page=page,
        limit=limit,
        drug_type=drug_type,  # type: ignore[arg-type]
        active_only=active_only,
    )
    return DrugSearchResponse(**data)


@app.get("/api/drugs/{drug_id}", response_model=DrugDetailResponse)
def drug_detail(
    drug_id: int,
    user: dict | None = Depends(get_optional_user),
) -> DrugDetailResponse:
    detail = get_drug_detail(drug_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Không tìm thấy thuốc.")
    if not is_user_plus(user):
        for it in detail.top_interactions:
            it.ml_pred_level = None
            it.ml_confidence = None
    return detail


@app.get("/api/interactions/by-ingredient/{ddinter_id}", response_model=IngredientInteractionsResponse)
def interactions_by_ingredient(
    ddinter_id: str,
    level: str | None = Query(default=None, pattern="^(Major|Moderate|Minor|Unknown)$"),
    limit: int = Query(default=50, ge=1, le=100),
    user: dict | None = Depends(get_optional_user),
) -> IngredientInteractionsResponse:
    if not user:
        cap = GUEST_LIMITS["max_ingredient_interactions"]
    else:
        cap = get_limits_for_user(user)["max_ingredient_interactions"]
    effective_limit = min(limit, cap)
    data = get_ingredient_interactions(ddinter_id, level=level, limit=effective_limit)
    if not data:
        raise HTTPException(status_code=404, detail="Không tìm thấy hoạt chất DDInter.")
    if not is_user_plus(user):
        for it in data.items:
            it.ml_pred_level = None
            it.ml_confidence = None
    return data


# ================= CLOUD SYNC (Sessions & Multi-Profile Cabinet) =================

@app.get("/api/cabinet")
def cabinet_list(user: dict = Depends(get_current_user)) -> dict:
    return list_cabinet(user)


@app.post("/api/cabinet/profiles")
def cabinet_create_profile(
    req: CabinetProfileCreate,
    user: dict = Depends(get_current_user),
) -> dict:
    return create_cabinet_profile(user, req.name)


@app.post("/api/cabinet/items")
def cabinet_add_item(
    req: CabinetItemCreate,
    user: dict = Depends(get_current_user),
) -> dict:
    return add_cabinet_item(user, req.model_dump())


@app.patch("/api/cabinet/items/{item_id}")
def cabinet_update_item(
    item_id: str,
    req: CabinetItemUpdate,
    user: dict = Depends(get_current_user),
) -> dict:
    return update_cabinet_item(user, item_id, req.active, req.note)


@app.delete("/api/cabinet/items/{item_id}")
def cabinet_delete_item(
    item_id: str,
    user: dict = Depends(get_current_user),
) -> dict:
    delete_cabinet_item(user, item_id)
    return {"ok": True}


@app.get("/api/sessions")
def sessions_list(user: dict = Depends(get_current_user)) -> dict:
    return {"items": list_sessions(user)}


@app.post("/api/sessions")
def sessions_upsert(
    req: SessionUpsertRequest,
    user: dict = Depends(get_current_user),
) -> dict:
    return upsert_session(user, req.model_dump())


@app.delete("/api/sessions/{session_id}")
def sessions_delete(
    session_id: str,
    user: dict = Depends(get_current_user),
) -> dict:
    delete_session(user, session_id)
    return {"ok": True}


# ================= BILLING & payOS VietQR =================

@app.get("/api/billing/plans")
def billing_plans() -> dict:
    return {
        "sepay_configured": is_sepay_configured(),
        "payos_configured": is_payos_configured(),
        "demo_enabled": DEMO_BILLING_ENABLED,
        "configured": is_sepay_configured() or is_payos_configured() or DEMO_BILLING_ENABLED,
        "plans": list(PLANS.values()),
    }


@app.post("/api/billing/orders")
def billing_create_order(
    req: BillingOrderCreate,
    user: dict = Depends(get_current_user),
) -> dict:
    try:
        if is_sepay_configured():
            return create_order_with_sepay(user, req.plan_code)
        if is_payos_configured():
            return create_order_with_payos(user, req.plan_code)
        if DEMO_BILLING_ENABLED:
            import random
            import time
            from datetime import timedelta

            plan = PLANS[req.plan_code]
            order_code = int(time.time() * 100) * 100 + random.randint(10, 99)
            amount = int(plan["amount_vnd"])
            memo = f"MS{order_code}"
            expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
            qr_url = (
                f"https://qr.sepay.vn/img?acc=999988887777"
                f"&bank=MB&amount={amount}&des={memo}&template=compact"
            )
            with get_app_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO orders (
                            order_code, user_id, plan_code, amount_vnd, status,
                            checkout_url, qr_code, payment_link_id, expires_at
                        )
                        VALUES (%s, %s, %s, %s, 'pending', %s, %s, 'demo', %s)
                        RETURNING *
                        """,
                        (order_code, user["id"], req.plan_code, amount, qr_url, memo, expires_at),
                    )
                    order = dict(cur.fetchone())
            order["bank_code"] = "MBBank"
            order["account_number"] = "999988887777"
            order["account_name"] = "MEDSAFE AI"
            order["memo"] = memo
            return order
        raise RuntimeError("Cổng thanh toán chưa được cấu hình.")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Lỗi tạo mã thanh toán: {exc}") from exc


@app.post("/api/billing/orders/{order_code}/confirm-demo")
def billing_confirm_demo_order(
    order_code: int,
    user: dict = Depends(get_current_user),
) -> dict:
    if not DEMO_BILLING_ENABLED:
        raise HTTPException(status_code=403, detail="Chế độ xác nhận demo đang tắt.")
    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM orders WHERE order_code = %s AND user_id = %s",
                (order_code, user["id"]),
            )
            order = cur.fetchone()
    if not order:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng.")
    res = mark_order_paid_idempotent(
        order_code=order_code,
        amount_paid=int(order["amount_vnd"]),
        event_key=f"demo-{order_code}-paid",
        raw_payload={"source": "demo_checkout", "order_code": order_code},
        provider="demo",
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("reason", "failed"))
    return res["order"]


@app.get("/api/billing/orders")
def billing_list_orders(user: dict = Depends(get_current_user)) -> dict:
    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT order_code, plan_code, amount_vnd, status,
                       checkout_url, created_at, paid_at, expires_at
                FROM orders
                WHERE user_id = %s
                ORDER BY created_at DESC
                LIMIT 30
                """,
                (user["id"],),
            )
            return {"items": [dict(r) for r in cur.fetchall()]}


@app.get("/api/billing/orders/{order_code}")
def billing_get_order(
    order_code: int,
    verify: bool = Query(default=False),
    user: dict = Depends(get_current_user),
) -> dict:
    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM orders WHERE order_code = %s AND user_id = %s",
                (order_code, user["id"]),
            )
            order = cur.fetchone()
    if not order:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng.")
    order_dict = dict(order)

    # Pull-based fallback in case Render Free cold-start missed the payOS webhook
    if verify and order_dict["status"] == "pending" and is_payos_configured():
        pdata = fetch_payos_order_status(order_code)
        if pdata and str(pdata.get("status", "")).upper() == "PAID":
            res = mark_order_paid_idempotent(
                order_code=order_code,
                amount_paid=int(pdata.get("amountPaid") or pdata.get("amount") or 0),
                event_key=f"poll-{order_code}-paid",
                raw_payload=pdata,
                provider="payos",
            )
            if res.get("ok") and res.get("order"):
                order_dict = res["order"]
        elif pdata and str(pdata.get("status", "")).upper() in {"CANCELLED", "EXPIRED"}:
            new_st = str(pdata["status"]).lower()
            with get_app_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE orders SET status = %s WHERE order_code = %s AND status = 'pending' RETURNING *",
                        (new_st, order_code),
                    )
                    updated = cur.fetchone()
                    if updated:
                        order_dict = dict(updated)

    return order_dict


@app.post("/api/billing/orders/{order_code}/cancel")
def billing_cancel_order(
    order_code: int,
    user: dict = Depends(get_current_user),
) -> dict:
    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE orders
                SET status = 'cancelled'
                WHERE order_code = %s AND user_id = %s AND status = 'pending'
                RETURNING *
                """,
                (order_code, user["id"]),
            )
            row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Không thể hủy đơn hàng này.")
    return dict(row)


@app.post("/api/billing/webhook/sepay")
async def billing_webhook_sepay(request: Request) -> dict:
    if not verify_sepay_api_key(request.headers.get("Authorization", "")):
        raise HTTPException(status_code=401, detail="API Key webhook SePay không hợp lệ.")

    payload = await request.json()
    transfer_type = str(payload.get("transferType") or "in").lower()
    if transfer_type != "in":
        return {"success": True, "ignored": "not_incoming"}

    content = str(payload.get("content") or payload.get("description") or "")
    match = re.search(r"MS(\d{6,16})", content, re.IGNORECASE)
    if not match:
        return {"success": True, "ignored": "no_order_code"}

    order_code = int(match.group(1))
    amount_paid = int(payload.get("transferAmount") or 0)
    event_key = str(payload.get("id") or payload.get("referenceCode") or f"sp-{order_code}-{amount_paid}")

    result = mark_order_paid_idempotent(
        order_code=order_code,
        amount_paid=amount_paid,
        event_key=event_key,
        raw_payload=payload,
        provider="sepay",
    )
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("reason", "webhook_failed"))
    return {"success": True, "already_processed": bool(result.get("already_processed"))}


@app.post("/api/billing/webhook/payos")
async def billing_webhook_payos(request: Request) -> dict:
    payload = await request.json()
    if not verify_webhook_signature(payload):
        raise HTTPException(status_code=401, detail="Chữ ký webhook không hợp lệ.")

    data = payload.get("data") or {}
    order_code = data.get("orderCode")
    if not order_code:
        return {"success": True, "ignored": "missing_order_code"}

    code = str(payload.get("code") or data.get("code") or "")
    if code != "00":
        return {"success": True, "ignored": f"non_success_code_{code}"}

    event_key = str(data.get("reference") or f"wh-{order_code}-{data.get('amount')}")
    result = mark_order_paid_idempotent(
        order_code=int(order_code),
        amount_paid=int(data.get("amount") or 0),
        event_key=event_key,
        raw_payload=payload,
        provider="payos",
    )
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("reason", "webhook_failed"))
    return {"success": True, "already_processed": bool(result.get("already_processed"))}


# ================= ADMIN OVERVIEW =================

@app.get("/api/admin/overview")
def admin_overview(_: dict = Depends(require_admin)) -> dict:
    today = today_vn()
    with get_app_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM users")
            total_users = int(cur.fetchone()["cnt"])
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM subscriptions WHERE plan = 'plus' AND expires_at > NOW()"
            )
            active_plus = int(cur.fetchone()["cnt"])
            cur.execute(
                "SELECT COALESCE(SUM(amount_vnd), 0) AS total FROM orders WHERE status = 'paid'"
            )
            total_revenue = int(cur.fetchone()["total"])
            cur.execute(
                """
                SELECT COALESCE(SUM(ai_checks), 0) AS ai_today,
                       COALESCE(SUM(rule_checks), 0) AS rule_today
                FROM user_usage_daily
                WHERE usage_date_vn = %s
                """,
                (today,),
            )
            u = cur.fetchone()
    return {
        "total_users": total_users,
        "active_plus": active_plus,
        "total_revenue_vnd": total_revenue,
        "ai_checks_today": int(u["ai_today"]),
        "rule_checks_today": int(u["rule_today"]),
        "effective_plan_sample": get_effective_plan(None),
    }
