"""Read-only drug directory, autocomplete, detail, and ingredient interaction queries."""

from __future__ import annotations

import json
import math
from typing import Literal

from app.db import get_conn
from app.schemas import (
    DrugCandidate,
    DrugDetailResponse,
    EvidenceItem,
    IngredientInteractionItem,
    IngredientInteractionsResponse,
    InteractionSummary,
    MappedIngredientInfo,
)
from app.services.checker import LEVEL_ORDER, LEVEL_VI_MAP
from app.services.resolver import to_ascii_norm


def _parse_ingredients(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return [str(x) for x in parsed] if isinstance(parsed, list) else []
    except Exception:
        return []


def _load_alias_lookup(conn) -> tuple[dict[str, tuple[str, str]], dict[str, tuple[str, str]]]:
    alias_rows = conn.execute(
        "SELECT vn_name_norm, ddinter_id, ddinter_drug_name FROM ingredient_alias"
    ).fetchall()
    dd_rows = conn.execute(
        "SELECT drug_name_norm, ddinter_id, drug_name FROM ddinter_drugs"
    ).fetchall()
    alias_map = {r["vn_name_norm"]: (r["ddinter_id"], r["ddinter_drug_name"]) for r in alias_rows}
    dd_direct = {r["drug_name_norm"]: (r["ddinter_id"], r["drug_name"]) for r in dd_rows}
    return alias_map, dd_direct


def _row_to_candidate(
    r,
    alias_map: dict[str, tuple[str, str]],
    dd_direct: dict[str, tuple[str, str]],
    score: float = 100.0,
) -> DrugCandidate:
    ings = _parse_ingredients(r["ingredients_clean"])
    mapped: list[str] = []
    seen: set[str] = set()
    for ing in ings:
        norm = ing.lower().strip()
        hit = alias_map.get(norm) or dd_direct.get(norm)
        if hit and hit[1] not in seen:
            seen.add(hit[1])
            mapped.append(hit[1])
    return DrugCandidate(
        id=r["id"],
        so_dang_ky=r["so_dang_ky"] or "",
        ten_thuoc=r["ten_thuoc"] or "",
        ten_thuoc_short=r["ten_thuoc_short"] or "",
        hoat_chat_raw=r["hoat_chat_raw"] or "",
        ham_luong=r["ham_luong"] or "",
        dang_bao_che=r["dang_bao_che"] or "",
        is_het_han=bool(r["is_het_han"]),
        is_herbal=bool(r["is_herbal"]),
        ingredients_clean=ings,
        mapped_ddinter=mapped,
        score=score,
    )


def autocomplete_drugs(q: str, limit: int = 8) -> list[DrugCandidate]:
    q_clean = (q or "").strip()
    if len(q_clean) < 1:
        return []
    q_norm = to_ascii_norm(q_clean)
    if not q_norm:
        return []

    like_prefix = f"{q_norm}%"
    like_contains = f"%{q_norm}%"
    raw_like = f"%{q_clean}%"

    with get_conn() as conn:
        alias_map, dd_direct = _load_alias_lookup(conn)
        rows = conn.execute(
            """
            SELECT id, so_dang_ky, ten_thuoc, ten_thuoc_short, ten_thuoc_ascii,
                   hoat_chat_raw, ham_luong, dang_bao_che, is_het_han, is_herbal, ingredients_clean,
                   CASE
                     WHEN ten_thuoc_ascii = ? THEN 0
                     WHEN ten_thuoc_ascii LIKE ? THEN 1
                     WHEN ten_thuoc_ascii LIKE ? THEN 2
                     ELSE 3
                   END AS rank_bucket
            FROM vn_drugs
            WHERE ten_thuoc_ascii LIKE ?
               OR hoat_chat_raw LIKE ?
               OR so_dang_ky LIKE ?
            ORDER BY rank_bucket ASC, is_het_han ASC, LENGTH(ten_thuoc_short) ASC
            LIMIT ?
            """,
            (q_norm, like_prefix, like_contains, like_contains, raw_like, raw_like, max(limit * 4, 32)),
        ).fetchall()

    deduped: list[DrugCandidate] = []
    seen: set[tuple[str, str]] = set()
    for r in rows:
        key = (r["ten_thuoc_ascii"] or r["ten_thuoc_short"] or "", r["ingredients_clean"] or "[]")
        if key in seen:
            continue
        seen.add(key)
        score = 100.0 if r["rank_bucket"] == 0 else (92.0 if r["rank_bucket"] == 1 else 80.0)
        deduped.append(_row_to_candidate(r, alias_map, dd_direct, score=score))
        if len(deduped) >= limit:
            break
    return deduped


def search_drugs(
    q: str = "",
    page: int = 1,
    limit: int = 20,
    drug_type: Literal["all", "western", "herbal"] = "all",
    active_only: bool = False,
) -> dict:
    page = max(1, page)
    limit = max(1, min(limit, 50))
    offset = (page - 1) * limit

    conditions: list[str] = []
    params: list = []

    q_clean = (q or "").strip()
    q_norm = to_ascii_norm(q_clean)
    if q_clean:
        if q_norm:
            conditions.append("(ten_thuoc_ascii LIKE ? OR hoat_chat_raw LIKE ? OR so_dang_ky LIKE ?)")
            params.extend([f"%{q_norm}%", f"%{q_clean}%", f"%{q_clean}%"])
        else:
            conditions.append("(hoat_chat_raw LIKE ? OR so_dang_ky LIKE ? OR ten_thuoc LIKE ?)")
            params.extend([f"%{q_clean}%", f"%{q_clean}%", f"%{q_clean}%"])

    if drug_type == "western":
        conditions.append("is_herbal = 0")
    elif drug_type == "herbal":
        conditions.append("is_herbal = 1")

    if active_only:
        conditions.append("is_het_han = 0")

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    order_params: list = []
    if q_norm:
        order_sql = """
            ORDER BY
              CASE
                WHEN ten_thuoc_ascii = ? THEN 0
                WHEN ten_thuoc_ascii LIKE ? THEN 1
                WHEN ten_thuoc_ascii LIKE ? THEN 2
                ELSE 3
              END ASC,
              is_het_han ASC,
              LENGTH(ten_thuoc_short) ASC
        """
        order_params = [q_norm, f"{q_norm}%", f"%{q_norm}%"]
    else:
        order_sql = "ORDER BY is_het_han ASC, ten_thuoc_short ASC"

    with get_conn() as conn:
        alias_map, dd_direct = _load_alias_lookup(conn)
        total = conn.execute(
            f"SELECT COUNT(*) FROM vn_drugs {where_sql}",
            params,
        ).fetchone()[0]
        rows = conn.execute(
            f"""
            SELECT id, so_dang_ky, ten_thuoc, ten_thuoc_short,
                   hoat_chat_raw, ham_luong, dang_bao_che, is_het_han, is_herbal, ingredients_clean
            FROM vn_drugs
            {where_sql}
            {order_sql}
            LIMIT ? OFFSET ?
            """,
            [*params, *order_params, limit, offset],
        ).fetchall()

    total_pages = max(1, math.ceil(total / limit)) if total else 1
    items = [_row_to_candidate(r, alias_map, dd_direct) for r in rows]
    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


def _fetch_ingredient_summary_and_items(
    conn,
    ddinter_ids: list[str],
    level_filter: str | None = None,
    limit: int = 15,
) -> tuple[InteractionSummary, list[IngredientInteractionItem]]:
    if not ddinter_ids:
        return InteractionSummary(), []

    unique_ids = list(dict.fromkeys(ddinter_ids))
    placeholders = ",".join("?" for _ in unique_ids)

    counts = {"Major": 0, "Moderate": 0, "Minor": 0, "Unknown": 0}
    count_rows = conn.execute(
        f"""
        SELECT level, COUNT(*) AS cnt
        FROM ddinter_pairs
        WHERE id_a IN ({placeholders}) OR id_b IN ({placeholders})
        GROUP BY level
        """,
        [*unique_ids, *unique_ids],
    ).fetchall()
    for r in count_rows:
        lvl = r["level"]
        if lvl in counts:
            counts[lvl] += int(r["cnt"])

    summary = InteractionSummary(
        major=counts["Major"],
        moderate=counts["Moderate"],
        minor=counts["Minor"],
        unknown=counts["Unknown"],
        total=sum(counts.values()),
    )

    level_clause = ""
    query_params: list = [*unique_ids, *unique_ids]
    if level_filter and level_filter in LEVEL_ORDER:
        level_clause = "AND p.level = ?"
        query_params.append(level_filter)

    rows = conn.execute(
        f"""
        SELECT p.id_a, p.id_b, p.drug_a, p.drug_b, p.level,
               ml.pred_level, ml.confidence
        FROM ddinter_pairs p
        LEFT JOIN ddi_predictions ml ON ml.id_a = p.id_a AND ml.id_b = p.id_b
        WHERE (p.id_a IN ({placeholders}) OR p.id_b IN ({placeholders}))
        {level_clause}
        ORDER BY
          CASE p.level
            WHEN 'Major' THEN 0
            WHEN 'Moderate' THEN 1
            WHEN 'Minor' THEN 2
            ELSE 3
          END ASC,
          p.drug_a ASC,
          p.drug_b ASC
        LIMIT ?
        """,
        [*query_params, max(limit * 2, limit)],
    ).fetchall()

    self_set = set(unique_ids)
    items: list[IngredientInteractionItem] = []
    seen_other: set[tuple[str, str]] = set()
    for r in rows:
        if r["id_a"] in self_set and r["id_b"] not in self_set:
            other_id, other_name = r["id_b"], r["drug_b"]
        elif r["id_b"] in self_set and r["id_a"] not in self_set:
            other_id, other_name = r["id_a"], r["drug_a"]
        else:
            other_id, other_name = r["id_b"], r["drug_b"]
        dedup_key = (other_id, r["level"])
        if dedup_key in seen_other:
            continue
        seen_other.add(dedup_key)
        lvl = r["level"]
        items.append(
            IngredientInteractionItem(
                other_ddinter_id=other_id,
                other_ingredient=other_name,
                level=lvl,
                level_vi=LEVEL_VI_MAP.get(lvl, lvl),
                ml_pred_level=r["pred_level"],
                ml_confidence=round(float(r["confidence"]), 3) if r["confidence"] is not None else None,
            )
        )
        if len(items) >= limit:
            break

    return summary, items


def get_drug_detail(drug_id: int) -> DrugDetailResponse | None:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT id, so_dang_ky, ten_thuoc, ten_thuoc_short,
                   hoat_chat_raw, ham_luong, dang_bao_che, is_het_han, is_herbal, ingredients_clean
            FROM vn_drugs
            WHERE id = ?
            """,
            (drug_id,),
        ).fetchone()
        if not row:
            return None

        alias_map, dd_direct = _load_alias_lookup(conn)
        ings = _parse_ingredients(row["ingredients_clean"])

        mapped_ingredients: list[MappedIngredientInfo] = []
        unmapped_ingredients: list[str] = []
        dd_ids: list[str] = []
        seen_dd: set[str] = set()
        for ing in ings:
            norm = ing.lower().strip()
            hit = alias_map.get(norm) or dd_direct.get(norm)
            if hit:
                did, dname = hit
                if did not in seen_dd:
                    seen_dd.add(did)
                    dd_ids.append(did)
                    mapped_ingredients.append(
                        MappedIngredientInfo(vn_name=ing, ddinter_id=did, ddinter_name=dname)
                    )
            else:
                unmapped_ingredients.append(ing)

        # Same active ingredient drugs (up to 8, prefer active registration)
        same_ingredient_drugs: list[DrugCandidate] = []
        if ings:
            primary_ing = ings[0].strip()
            same_rows = conn.execute(
                """
                SELECT id, so_dang_ky, ten_thuoc, ten_thuoc_short, ten_thuoc_ascii,
                       hoat_chat_raw, ham_luong, dang_bao_che, is_het_han, is_herbal, ingredients_clean
                FROM vn_drugs
                WHERE id != ? AND LOWER(ingredients_clean) LIKE ?
                ORDER BY is_het_han ASC, LENGTH(ten_thuoc_short) ASC
                LIMIT 30
                """,
                (drug_id, f'%"{primary_ing.lower()}"%'),
            ).fetchall()
            seen_names: set[str] = {str(row["ten_thuoc_short"]).lower()}
            for sr in same_rows:
                sname = (sr["ten_thuoc_short"] or "").lower()
                if sname in seen_names:
                    continue
                seen_names.add(sname)
                same_ingredient_drugs.append(_row_to_candidate(sr, alias_map, dd_direct))
                if len(same_ingredient_drugs) >= 8:
                    break

        summary, top_interactions = _fetch_ingredient_summary_and_items(
            conn, dd_ids, level_filter=None, limit=15
        )

        # OpenFDA evidence chunks for mapped ingredients
        evidence: list[EvidenceItem] = []
        ing_norms = list({m.ddinter_name.lower().strip() for m in mapped_ingredients} | {i.lower().strip() for i in ings})
        if ing_norms:
            placeholders = ",".join("?" for _ in ing_norms)
            ev_rows = conn.execute(
                f"""
                SELECT source, title, ingredient_norm, section, content, url
                FROM rag_chunks
                WHERE LOWER(ingredient_norm) IN ({placeholders})
                LIMIT 6
                """,
                ing_norms,
            ).fetchall()
            for er in ev_rows:
                snippet = (er["content"] or "").strip()
                if len(snippet) > 420:
                    snippet = snippet[:417].rstrip() + "..."
                evidence.append(
                    EvidenceItem(
                        source=er["source"],
                        title=er["title"],
                        ingredient=er["ingredient_norm"],
                        section=er["section"],
                        snippet=snippet,
                        url=er["url"] or "",
                    )
                )

    return DrugDetailResponse(
        id=row["id"],
        so_dang_ky=row["so_dang_ky"] or "",
        ten_thuoc=row["ten_thuoc"] or "",
        ten_thuoc_short=row["ten_thuoc_short"] or "",
        hoat_chat_raw=row["hoat_chat_raw"] or "",
        ham_luong=row["ham_luong"] or "",
        dang_bao_che=row["dang_bao_che"] or "",
        is_het_han=bool(row["is_het_han"]),
        is_herbal=bool(row["is_herbal"]),
        ingredients_clean=ings,
        mapped_ingredients=mapped_ingredients,
        unmapped_ingredients=unmapped_ingredients,
        same_ingredient_drugs=same_ingredient_drugs,
        interaction_summary=summary,
        top_interactions=top_interactions,
        evidence=evidence,
    )


def get_ingredient_interactions(
    ddinter_id: str,
    level: str | None = None,
    limit: int = 50,
) -> IngredientInteractionsResponse | None:
    did = (ddinter_id or "").strip()
    if not did:
        return None
    with get_conn() as conn:
        row = conn.execute(
            "SELECT ddinter_id, drug_name FROM ddinter_drugs WHERE ddinter_id = ?",
            (did,),
        ).fetchone()
        if not row:
            return None
        summary, items = _fetch_ingredient_summary_and_items(
            conn,
            [did],
            level_filter=level if level in LEVEL_ORDER else None,
            limit=max(1, min(limit, 100)),
        )
    return IngredientInteractionsResponse(
        ddinter_id=row["ddinter_id"],
        ingredient=row["drug_name"],
        summary=summary,
        items=items,
    )
