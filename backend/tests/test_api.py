"""End-to-end API tests for MedSafe AI FastAPI backend (Auth, Quotas, ML Gating, Drugs)."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.auth import get_current_user  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)

FAKE_PLUS_USER = {
    "id": "test-plus-user",
    "email": "plus@test.local",
    "name": "Plus Tester",
    "picture": "",
    "role": "user",
    "sub_plan": "plus",
    "sub_expires_at": datetime.now(timezone.utc) + timedelta(days=30),
}

FAKE_FREE_USER = {
    "id": "test-free-user",
    "email": "free@test.local",
    "name": "Free Tester",
    "picture": "",
    "role": "user",
    "sub_plan": "free",
    "sub_expires_at": None,
}


@pytest.fixture
def as_plus_user():
    app.dependency_overrides[get_current_user] = lambda: FAKE_PLUS_USER
    with patch("app.main.try_consume_quota", return_value=(True, 1, 100)):
        yield
    app.dependency_overrides.clear()


@pytest.fixture
def as_free_user():
    app.dependency_overrides[get_current_user] = lambda: FAKE_FREE_USER
    with patch("app.main.try_consume_quota", return_value=(True, 1, 5)):
        yield
    app.dependency_overrides.clear()


def test_health() -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["vn_drugs"] == 55030
    assert data["ddinter_pairs"] == 160235
    assert data["ddinter_drugs"] == 1939
    assert data["rag_chunks"] > 0


def test_guest_blocked_from_resolve_and_analyze() -> None:
    app.dependency_overrides.clear()
    assert client.post("/api/resolve", json={"queries": ["Panadol"]}).status_code == 401
    assert client.post("/api/analyze", json={"drug_ids": [318], "include_ai": False}).status_code == 401


def test_free_user_quota_exceeded_returns_429() -> None:
    app.dependency_overrides[get_current_user] = lambda: FAKE_FREE_USER
    try:
        with (
            patch("app.main.try_consume_quota", return_value=(False, 5, 5)),
            patch(
                "app.main.get_user_usage_and_entitlements",
                return_value={
                    "usage": {"rule_checks": 2},
                    "limits": {"rule_checks_per_day": 15},
                },
            ),
        ):
            resp = client.post("/api/analyze", json={"drug_ids": [318], "include_ai": True})
            assert resp.status_code == 429
            detail = resp.json()["detail"]
            assert detail["code"] == "AI_QUOTA_EXCEEDED"
            assert detail["remaining_rule"] == 13
    finally:
        app.dependency_overrides.clear()


def test_resolve_typo_herbal(as_plus_user) -> None:
    resp = client.post("/api/resolve", json={"queries": ["hoat huyet nhat ?"]})
    assert resp.status_code == 200
    item = resp.json()["results"][0]
    assert item["status"] == "suggestion"
    assert len(item["candidates"]) > 0
    top = item["candidates"][0]
    assert "hoạt huyết nhất nhất" in top["ten_thuoc_short"].lower()
    assert top["is_herbal"] is True


def test_resolve_ambiguous_panadol(as_plus_user) -> None:
    resp = client.post("/api/resolve", json={"queries": ["Panadol"]})
    assert resp.status_code == 200
    item = resp.json()["results"][0]
    assert item["status"] == "ambiguous"
    assert len(item["candidates"]) >= 2


def test_analyze_duplicate_paracetamol(as_plus_user) -> None:
    res = client.post("/api/resolve", json={"queries": ["Panadol Extra", "Decolgen"]}).json()["results"]
    id_panadol = res[0]["candidates"][0]["id"]
    id_decolgen = res[1]["candidates"][0]["id"]

    resp = client.post("/api/analyze", json={"drug_ids": [id_panadol, id_decolgen], "include_ai": False})
    assert resp.status_code == 200
    data = resp.json()
    dup_names = {d["ingredient"] for d in data["duplicate_ingredients"]}
    assert "Acetaminophen" in dup_names


def test_analyze_major_ddi_warfarin_aspirin(as_plus_user) -> None:
    res = client.post("/api/resolve", json={"queries": ["Warfarin", "Aspirin"]}).json()["results"]
    id_warf = next(c["id"] for c in res[0]["candidates"] if c["mapped_ddinter"])
    id_asp = next(c["id"] for c in res[1]["candidates"] if c["mapped_ddinter"])

    resp = client.post("/api/analyze", json={"drug_ids": [id_warf, id_asp], "include_ai": False})
    assert resp.status_code == 200
    data = resp.json()
    assert any(it["level"] == "Major" for it in data["interactions"])
    assert len(data["evidence"]) > 0
    assert "DDInter" in data["explanation"]


def test_analyze_herbal_warning(as_plus_user) -> None:
    res = client.post("/api/resolve", json={"queries": ["Hoạt huyết nhất nhất", "Panadol Extra"]}).json()["results"]
    id_hh = res[0]["candidates"][0]["id"]
    id_pan = res[1]["candidates"][0]["id"]

    resp = client.post("/api/analyze", json={"drug_ids": [id_hh, id_pan], "include_ai": False})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["herbal_warnings"]) >= 1


def test_resolve_from_text(as_plus_user) -> None:
    resp = client.post("/api/resolve", json={"text": "Panadol Extra, Warfarin"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["extracted_queries"]) == 2
    assert len(data["results"]) == 2


def test_analyze_unknown_with_ml_prediction_plus_only(as_plus_user) -> None:
    res = client.post("/api/resolve", json={"queries": ["Panadol Extra", "Decolgen"]}).json()["results"]
    id_pan = res[0]["candidates"][0]["id"]
    id_dec = res[1]["candidates"][0]["id"]

    resp = client.post("/api/analyze", json={"drug_ids": [id_pan, id_dec], "include_ai": False})
    assert resp.status_code == 200
    data = resp.json()
    unknowns = [it for it in data["interactions"] if it["level"] == "Unknown"]
    assert len(unknowns) >= 1
    assert unknowns[0]["ml_pred_level"] in {"Minor", "Moderate", "Major"}
    assert unknowns[0]["ml_confidence"] is not None


def test_analyze_unknown_ml_stripped_for_free_user(as_free_user) -> None:
    res = client.post("/api/resolve", json={"queries": ["Panadol Extra", "Decolgen"]}).json()["results"]
    id_pan = res[0]["candidates"][0]["id"]
    id_dec = res[1]["candidates"][0]["id"]

    resp = client.post("/api/analyze", json={"drug_ids": [id_pan, id_dec], "include_ai": False})
    assert resp.status_code == 200
    data = resp.json()
    unknowns = [it for it in data["interactions"] if it["level"] == "Unknown"]
    assert len(unknowns) >= 1
    assert all(u["ml_pred_level"] is None and u["ml_confidence"] is None for u in unknowns)


def test_analyze_herbal_ginkgo_warfarin_ddi(as_plus_user) -> None:
    res = client.post(
        "/api/resolve", json={"queries": ["Hoạt huyết dưỡng não", "Warfarin"]}
    ).json()["results"]
    id_hhdn = next(c["id"] for c in res[0]["candidates"] if "Ginkgo biloba" in c["mapped_ddinter"])
    id_warf = next(c["id"] for c in res[1]["candidates"] if "Warfarin" in c["mapped_ddinter"])

    resp = client.post("/api/analyze", json={"drug_ids": [id_hhdn, id_warf], "include_ai": False})
    assert resp.status_code == 200
    data = resp.json()
    assert any(
        it["level"] == "Moderate"
        and {it["ingredient_a"], it["ingredient_b"]} == {"Ginkgo biloba", "Warfarin"}
        for it in data["interactions"]
    )
    assert len(data["herbal_warnings"]) >= 1


def test_western_drug_not_misclassified_herbal(as_plus_user) -> None:
    resp = client.post("/api/analyze", json={"drug_ids": [318], "include_ai": False})
    assert resp.status_code == 200
    drug = resp.json()["selected_drugs"][0]
    assert drug["is_herbal"] is False
    assert "Levofloxacin" in drug["mapped_ddinter"]


def test_drugs_autocomplete() -> None:
    resp = client.get("/api/drugs/autocomplete", params={"q": "panadol", "limit": 6})
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert 1 <= len(items) <= 6
    assert any("panadol" in item["ten_thuoc_short"].lower() for item in items)


def test_drugs_search_and_filters() -> None:
    resp = client.get(
        "/api/drugs/search",
        params={"q": "paracetamol", "page": 1, "limit": 10, "drug_type": "western", "active_only": True},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] > 0
    assert data["page"] == 1
    assert data["limit"] == 10
    assert len(data["items"]) <= 10
    assert all(item["is_herbal"] is False and item["is_het_han"] is False for item in data["items"])


def test_drug_detail_and_404() -> None:
    resp_ok = client.get("/api/drugs/318")
    assert resp_ok.status_code == 200
    detail = resp_ok.json()
    assert detail["id"] == 318
    assert detail["interaction_summary"]["total"] > 0
    assert len(detail["top_interactions"]) > 0

    resp_404 = client.get("/api/drugs/999999999")
    assert resp_404.status_code == 404


def test_interactions_by_ingredient_guest_capped() -> None:
    detail = client.get("/api/drugs/318").json()
    did = detail["mapped_ingredients"][0]["ddinter_id"]
    resp = client.get(f"/api/interactions/by-ingredient/{did}", params={"level": "Major", "limit": 50})
    assert resp.status_code == 200
    data = resp.json()
    assert data["ddinter_id"] == did
    assert len(data["items"]) <= 5


def test_billing_plans_public() -> None:
    resp = client.get("/api/billing/plans")
    assert resp.status_code == 200
    plans = resp.json()["plans"]
    assert {p["code"] for p in plans} == {"plus_month", "plus_year"}


def test_payos_webhook_rejects_bad_signature() -> None:
    resp = client.post(
        "/api/billing/webhook/payos",
        json={"code": "00", "data": {"orderCode": 123, "amount": 49000}, "signature": "invalid"},
    )
    assert resp.status_code == 401
