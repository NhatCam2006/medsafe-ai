"""Deterministic rule engine: duplicate active ingredients, DDInter DDI, and herbal/missing-data flags."""

from __future__ import annotations

import json
from collections import defaultdict

from app.db import get_conn
from app.schemas import DuplicateIngredient, InteractionItem, SelectedDrugSummary

LEVEL_ORDER = {"Major": 0, "Moderate": 1, "Minor": 2, "Unknown": 3}
LEVEL_VI_MAP = {
    "Major": "Nghiêm trọng (Major)",
    "Moderate": "Trung bình (Moderate)",
    "Minor": "Nhẹ (Minor)",
    "Unknown": "Có ghi nhận tương tác, chưa rõ mức độ (Unknown) — nên hỏi bác sĩ/dược sĩ",
}


def run_deterministic_checks(drug_ids: list[int]) -> dict:
    unique_ids = list(dict.fromkeys(drug_ids))
    placeholders = ",".join("?" for _ in unique_ids)

    with get_conn() as conn:
        drug_rows = conn.execute(
            f"""
            SELECT id, so_dang_ky, ten_thuoc_short, hoat_chat_raw, ham_luong, is_herbal, ingredients_clean
            FROM vn_drugs
            WHERE id IN ({placeholders})
            """,
            unique_ids,
        ).fetchall()

        alias_rows = conn.execute(
            "SELECT vn_name_norm, ddinter_drug_name, ddinter_id FROM ingredient_alias"
        ).fetchall()
        dd_rows = conn.execute(
            "SELECT drug_name_norm, ddinter_id, drug_name FROM ddinter_drugs"
        ).fetchall()

        alias_map = {r["vn_name_norm"]: (r["ddinter_id"], r["ddinter_drug_name"]) for r in alias_rows}
        dd_direct = {r["drug_name_norm"]: (r["ddinter_id"], r["drug_name"]) for r in dd_rows}

        selected_drugs: list[SelectedDrugSummary] = []
        # Map drug_id -> list of (ddinter_id, ddinter_name)
        drug_dd_map: dict[int, list[tuple[str, str]]] = {}
        # Track ingredient -> set of drug names for duplicate detection
        ing_to_drugs: dict[tuple[str, str | None], list[str]] = defaultdict(list)

        herbal_warnings: list[str] = []
        unmapped_warnings: list[str] = []

        for r in drug_rows:
            try:
                ings = json.loads(r["ingredients_clean"] or "[]")
            except Exception:
                ings = []

            mapped_pairs: list[tuple[str, str]] = []
            mapped_names: list[str] = []
            unmapped: list[str] = []
            seen_dd_for_drug: set[str] = set()

            for ing in ings:
                norm = ing.lower().strip()
                hit = alias_map.get(norm) or dd_direct.get(norm)
                if hit:
                    did, dname = hit
                    if did not in seen_dd_for_drug:
                        seen_dd_for_drug.add(did)
                        mapped_pairs.append((did, dname))
                        mapped_names.append(dname)
                        ing_to_drugs[(dname, did)].append(r["ten_thuoc_short"])
                else:
                    unmapped.append(ing)
                    ing_to_drugs[(ing, None)].append(r["ten_thuoc_short"])

            drug_dd_map[r["id"]] = mapped_pairs
            is_herbal = bool(r["is_herbal"])

            if is_herbal:
                if mapped_names:
                    herbal_warnings.append(
                        f"'{r['ten_thuoc_short']}' là thuốc Đông dược / có thành phần dược liệu — đã đối chiếu thành phần có trong DDInter ({', '.join(mapped_names)}); các vị dược liệu khác chưa có đủ dữ liệu tương tác chuẩn."
                    )
                else:
                    herbal_warnings.append(
                        f"'{r['ten_thuoc_short']}' là thuốc Đông dược / dược liệu — chưa có đủ dữ liệu tương tác chuẩn trong DDInter."
                    )
            elif unmapped:
                unmapped_warnings.append(
                    f"'{r['ten_thuoc_short']}' có hoạt chất chưa ánh xạ được sang DDInter: {', '.join(unmapped)}."
                )
            elif not mapped_pairs:
                unmapped_warnings.append(
                    f"'{r['ten_thuoc_short']}' chưa có dữ liệu hoạt chất chuẩn trong DAV — chưa thể kiểm tra đầy đủ tương tác."
                )

            selected_drugs.append(
                SelectedDrugSummary(
                    id=r["id"],
                    ten_thuoc_short=r["ten_thuoc_short"],
                    so_dang_ky=r["so_dang_ky"] or "",
                    hoat_chat_raw=r["hoat_chat_raw"] or "",
                    ham_luong=r["ham_luong"] or "",
                    is_herbal=is_herbal,
                    ingredients_clean=ings,
                    mapped_ddinter=mapped_names,
                    unmapped_ingredients=unmapped,
                )
            )

        duplicate_ingredients = [
            DuplicateIngredient(ingredient=ing_name, ddinter_id=did, drugs=drugs_list)
            for (ing_name, did), drugs_list in ing_to_drugs.items()
            if len(drugs_list) >= 2
        ]

        has_ml_table = bool(
            conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='ddi_predictions'"
            ).fetchone()
        )

        # Pairwise DDI lookup
        interactions: list[InteractionItem] = []
        seen_pair_keys: set[tuple[int, int, str, str]] = set()
        n = len(selected_drugs)
        for i in range(n):
            for j in range(i + 1, n):
                d1 = selected_drugs[i]
                d2 = selected_drugs[j]
                for id1, name1 in drug_dd_map.get(d1.id, []):
                    for id2, name2 in drug_dd_map.get(d2.id, []):
                        if id1 == id2:
                            continue
                        a_id, b_id = (id1, id2) if id1 < id2 else (id2, id1)
                        pair_row = conn.execute(
                            "SELECT drug_a, drug_b, level FROM ddinter_pairs WHERE id_a = ? AND id_b = ?",
                            (a_id, b_id),
                        ).fetchone()
                        if not pair_row:
                            continue
                        dedup_key = (d1.id, d2.id, a_id, b_id)
                        if dedup_key in seen_pair_keys:
                            continue
                        seen_pair_keys.add(dedup_key)
                        lvl = pair_row["level"]
                        ml_pred = ml_conf = ml_mod = None
                        if lvl == "Unknown" and has_ml_table:
                            ml_row = conn.execute(
                                "SELECT pred_level, confidence, model_name FROM ddi_predictions WHERE id_a = ? AND id_b = ?",
                                (a_id, b_id),
                            ).fetchone()
                            if ml_row:
                                ml_pred = ml_row["pred_level"]
                                ml_conf = float(ml_row["confidence"])
                                ml_mod = ml_row["model_name"]
                        interactions.append(
                            InteractionItem(
                                drug_a_vn=d1.ten_thuoc_short,
                                drug_b_vn=d2.ten_thuoc_short,
                                ingredient_a=name1,
                                ingredient_b=name2,
                                ddinter_id_a=id1,
                                ddinter_id_b=id2,
                                level=lvl,
                                level_vi=LEVEL_VI_MAP.get(lvl, lvl),
                                ml_pred_level=ml_pred,
                                ml_confidence=ml_conf,
                                ml_model=ml_mod,
                            )
                        )

        interactions.sort(key=lambda x: (LEVEL_ORDER.get(x.level, 9), x.drug_a_vn, x.drug_b_vn))

    return {
        "selected_drugs": selected_drugs,
        "duplicate_ingredients": duplicate_ingredients,
        "interactions": interactions,
        "herbal_warnings": herbal_warnings,
        "unmapped_warnings": unmapped_warnings,
    }
