"""Drug name resolution & fuzzy matching ('Ý bạn là...?') on local vn_drugs."""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache

from rapidfuzz import fuzz, process

from app.db import get_conn
from app.schemas import DrugCandidate, ResolveItem


def to_ascii_norm(text: str) -> str:
    if not text:
        return ""
    text = text.replace("đ", "d").replace("Đ", "d")
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return text.strip()


@lru_cache(maxsize=1)
def _load_drug_index() -> tuple[list[tuple], list[str], dict[str, str]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, so_dang_ky, ten_thuoc, ten_thuoc_short, ten_thuoc_ascii,
                   is_het_han, hoat_chat_raw, ham_luong, dang_bao_che, is_herbal, ingredients_clean
            FROM vn_drugs
            """
        ).fetchall()
        alias_rows = conn.execute(
            "SELECT vn_name_norm, ddinter_drug_name FROM ingredient_alias"
        ).fetchall()

    records = [tuple(r) for r in rows]
    ascii_names = [r[4] or "" for r in records]
    alias_map = {r[0]: r[1] for r in alias_rows}
    return records, ascii_names, alias_map


def _map_ingredients(ing_list: list[str], alias_map: dict[str, str]) -> list[str]:
    mapped = []
    seen = set()
    for ing in ing_list:
        dname = alias_map.get(ing.lower().strip())
        if dname and dname not in seen:
            seen.add(dname)
            mapped.append(dname)
    return mapped


def resolve_single_query(query: str, limit: int = 8) -> ResolveItem:
    q_clean = (query or "").strip()
    q_norm = to_ascii_norm(q_clean)
    if not q_norm:
        return ResolveItem(
            query=q_clean,
            status="not_found",
            message="Vui lòng nhập tên thuốc hợp lệ.",
            candidates=[],
        )

    records, ascii_names, alias_map = _load_drug_index()

    # Collect exact/prefix matches first, then RapidFuzz WRatio
    scored: dict[int, float] = {}
    for idx, name_ascii in enumerate(ascii_names):
        if name_ascii == q_norm:
            scored[idx] = 100.0
        elif name_ascii.startswith(q_norm + " ") or name_ascii.startswith(q_norm):
            scored[idx] = max(scored.get(idx, 0.0), 92.0)

    fuzzy_hits = process.extract(q_norm, ascii_names, scorer=fuzz.WRatio, limit=50)
    for _, score, idx in fuzzy_hits:
        if score >= 60.0:
            scored[idx] = max(scored.get(idx, 0.0), float(score))

    if not scored:
        return ResolveItem(
            query=q_clean,
            status="not_found",
            message=f"Không tìm thấy thuốc phù hợp với '{q_clean}' trong dữ liệu DAV.",
            candidates=[],
        )

    # Sort by: (1) active registration (is_het_han == 0), (2) non-herbal has ingredients, (3) score desc, (4) shorter name
    ranked_indices = sorted(
        scored.keys(),
        key=lambda i: (
            records[i][5],
            1 if (not records[i][9] and (records[i][10] or "[]") == "[]") else 0,
            -round(scored[i], 2),
            len(records[i][3] or ""),
        ),
    )

    # Deduplicate by (ten_thuoc_ascii, ingredients_clean)
    deduped: list[DrugCandidate] = []
    seen_keys: set[tuple[str, str]] = set()
    for idx in ranked_indices:
        rec = records[idx]
        key = (rec[4], rec[10] or "[]")
        if key in seen_keys:
            continue
        seen_keys.add(key)
        try:
            ing_list = json.loads(rec[10] or "[]")
        except Exception:
            ing_list = []
        deduped.append(
            DrugCandidate(
                id=rec[0],
                so_dang_ky=rec[1] or "",
                ten_thuoc=rec[2] or "",
                ten_thuoc_short=rec[3] or rec[2] or "",
                hoat_chat_raw=rec[6] or "",
                ham_luong=rec[7] or "",
                dang_bao_che=rec[8] or "",
                is_het_han=bool(rec[5]),
                is_herbal=bool(rec[9]),
                ingredients_clean=ing_list,
                mapped_ddinter=_map_ingredients(ing_list, alias_map),
                score=round(scored[idx], 1),
            )
        )
        if len(deduped) >= limit:
            break

    top = deduped[0]
    exact_matches = [c for c in deduped if to_ascii_norm(c.ten_thuoc_short) == q_norm]
    prefix_variants = [
        c
        for c in deduped
        if to_ascii_norm(c.ten_thuoc_short).startswith(q_norm)
        and to_ascii_norm(c.ten_thuoc_short) != q_norm
    ]

    if exact_matches and prefix_variants:
        status = "ambiguous"
        message = (
            f"Tìm thấy nhiều biến thể cho '{q_clean}' (ví dụ: thường vs Extra). "
            "Vui lòng chọn đúng loại bạn đang dùng:"
        )
    elif exact_matches or top.score >= 97.0:
        status = "exact"
        message = "Khớp chính xác tên thuốc."
    else:
        status = "suggestion"
        message = f"Ý bạn là '{top.ten_thuoc_short}'? Vui lòng chọn đúng thuốc bên dưới:"

    return ResolveItem(query=q_clean, status=status, message=message, candidates=deduped)


def resolve_queries(queries: list[str]) -> list[ResolveItem]:
    return [resolve_single_query(q) for q in queries if q and q.strip()]
