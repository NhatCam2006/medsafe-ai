"""RAG retrieval over local SQLite rag_chunks by ingredient_norm (QĐ 5948/QĐ-BYT + openFDA)."""

from __future__ import annotations

from app.db import get_conn
from app.schemas import DuplicateIngredient, EvidenceItem, InteractionItem, SelectedDrugSummary


def retrieve_evidence(
    selected_drugs: list[SelectedDrugSummary],
    duplicate_ingredients: list[DuplicateIngredient],
    interactions: list[InteractionItem],
    limit: int = 6,
) -> list[EvidenceItem]:
    target_ings: list[str] = []
    seen = set()

    for item in interactions:
        for ing in (item.ingredient_a, item.ingredient_b):
            n = ing.lower().strip()
            if n and n not in seen:
                seen.add(n)
                target_ings.append(n)

    for dup in duplicate_ingredients:
        n = dup.ingredient.lower().strip()
        if n and n not in seen:
            seen.add(n)
            target_ings.append(n)

    if not target_ings:
        for d in selected_drugs:
            for ing in d.mapped_ddinter:
                n = ing.lower().strip()
                if n and n not in seen:
                    seen.add(n)
                    target_ings.append(n)

    if not target_ings:
        return []

    evidence: list[EvidenceItem] = []
    seen_keys: set[tuple[str, str, str]] = set()

    with get_conn() as conn:
        placeholders = ",".join("?" for _ in target_ings)
        rows = conn.execute(
            f"""
            SELECT source, title, ingredient_norm, section, content, url
            FROM rag_chunks
            WHERE ingredient_norm IN ({placeholders})
            ORDER BY CASE WHEN source = 'qd5948' THEN 0 ELSE 1 END,
                     CASE section
                         WHEN 'drug_interactions' THEN 0
                         WHEN 'warnings' THEN 1
                         ELSE 2
                     END
            LIMIT ?
            """,
            (*target_ings, limit * 2),
        ).fetchall()

        for r in rows:
            key = (r["source"], r["ingredient_norm"], r["section"])
            if key in seen_keys:
                continue
            seen_keys.add(key)
            evidence.append(
                EvidenceItem(
                    source="QĐ 5948/QĐ-BYT" if r["source"] == "qd5948" else "openFDA",
                    title=r["title"],
                    ingredient=r["ingredient_norm"].title(),
                    section=r["section"],
                    snippet=r["content"],
                    url=r["url"] or "",
                )
            )
            if len(evidence) >= limit:
                break

    return evidence
