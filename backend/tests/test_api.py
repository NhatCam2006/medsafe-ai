"""End-to-end API tests for MedSafe AI FastAPI backend."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app  # noqa: E402

client = TestClient(app)


def test_health() -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["vn_drugs"] == 55030
    assert data["ddinter_pairs"] == 160235
    assert data["ddinter_drugs"] == 1939
    assert data["rag_chunks"] > 0


def test_resolve_typo_herbal() -> None:
    resp = client.post("/api/resolve", json={"queries": ["hoat huyet nhat ?"]})
    assert resp.status_code == 200
    item = resp.json()["results"][0]
    assert item["status"] == "suggestion"
    assert len(item["candidates"]) > 0
    top = item["candidates"][0]
    assert "hoạt huyết nhất nhất" in top["ten_thuoc_short"].lower()
    assert top["is_herbal"] is True


def test_resolve_ambiguous_panadol() -> None:
    resp = client.post("/api/resolve", json={"queries": ["Panadol"]})
    assert resp.status_code == 200
    item = resp.json()["results"][0]
    assert item["status"] == "ambiguous"
    assert len(item["candidates"]) >= 2


def test_analyze_duplicate_paracetamol() -> None:
    res = client.post("/api/resolve", json={"queries": ["Panadol Extra", "Decolgen"]}).json()["results"]
    id_panadol = res[0]["candidates"][0]["id"]
    id_decolgen = res[1]["candidates"][0]["id"]

    resp = client.post("/api/analyze", json={"drug_ids": [id_panadol, id_decolgen], "include_ai": False})
    assert resp.status_code == 200
    data = resp.json()
    dup_names = {d["ingredient"] for d in data["duplicate_ingredients"]}
    assert "Acetaminophen" in dup_names


def test_analyze_major_ddi_warfarin_aspirin() -> None:
    res = client.post("/api/resolve", json={"queries": ["Warfarin", "Aspirin"]}).json()["results"]
    id_warf = next(c["id"] for c in res[0]["candidates"] if c["mapped_ddinter"])
    id_asp = next(c["id"] for c in res[1]["candidates"] if c["mapped_ddinter"])

    resp = client.post("/api/analyze", json={"drug_ids": [id_warf, id_asp], "include_ai": False})
    assert resp.status_code == 200
    data = resp.json()
    assert any(it["level"] == "Major" for it in data["interactions"])
    assert len(data["evidence"]) > 0
    assert "DDInter" in data["explanation"]


def test_analyze_herbal_warning() -> None:
    res = client.post("/api/resolve", json={"queries": ["Hoạt huyết nhất nhất", "Panadol Extra"]}).json()["results"]
    id_hh = res[0]["candidates"][0]["id"]
    id_pan = res[1]["candidates"][0]["id"]

    resp = client.post("/api/analyze", json={"drug_ids": [id_hh, id_pan], "include_ai": False})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["herbal_warnings"]) >= 1


def test_resolve_from_text() -> None:
    resp = client.post("/api/resolve", json={"text": "Panadol Extra, Warfarin"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["extracted_queries"]) == 2
    assert len(data["results"]) == 2


def test_analyze_unknown_with_ml_prediction() -> None:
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


def test_analyze_herbal_ginkgo_warfarin_ddi() -> None:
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


def test_western_drug_not_misclassified_herbal() -> None:
    resp = client.post("/api/analyze", json={"drug_ids": [318], "include_ai": False})
    assert resp.status_code == 200
    drug = resp.json()["selected_drugs"][0]
    assert drug["is_herbal"] is False
    assert "Levofloxacin" in drug["mapped_ddinter"]
