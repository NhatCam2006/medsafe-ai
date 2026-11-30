"""Vietnamese explanation generator and drug extractor using Groq (with deterministic fallback)."""

from __future__ import annotations

import json
import re

from app.config import (
    GROQ_API_KEY,
    GROQ_EXTRACT_MODEL,
    GROQ_REPORT_MODEL,
)
from app.schemas import DuplicateIngredient, EvidenceItem, InteractionItem, SelectedDrugSummary


def _call_groq(
    model: str,
    messages: list[dict[str, str]],
    timeout_s: float,
    temperature: float = 0.0,
    max_tokens: int = 512,
    json_object: bool = False,
) -> str:
    import httpx

    payload: dict = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "reasoning_effort": "low",
    }
    if json_object:
        payload["response_format"] = {"type": "json_object"}

    resp = httpx.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json",
            "User-Agent": "MedSafeAI/1.0",
        },
        json=payload,
        timeout=timeout_s,
    )
    resp.raise_for_status()
    data = resp.json()
    return (data["choices"][0]["message"]["content"] or "").strip()


def _dedupe_queries(items: list[str], limit: int = 20) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        s = re.sub(r"\s+", " ", str(item)).strip(" \t\r\n.,;:-")
        if not s:
            continue
        key = s.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
        if len(out) >= limit:
            break
    return out


def _fallback_split_drugs(text: str) -> list[str]:
    parts = re.split(r"[\n,;]+|\s+\+\s+", text or "")
    return _dedupe_queries(parts)


def extract_drug_queries(text: str) -> tuple[list[str], str]:
    """Extract drug/herb names from natural Vietnamese text using Groq (with rule fallback)."""
    cleaned = (text or "").strip()
    if not cleaned:
        return [], "fallback"

    if not GROQ_API_KEY:
        return _fallback_split_drugs(cleaned), "fallback"

    try:
        raw = _call_groq(
            model=GROQ_EXTRACT_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": 'Trích nguyên văn tên thuốc/hoạt chất/Đông dược có trong câu (không dịch, không tự thêm, bỏ liều/giờ uống). VD: "uống hoạt huyết nhất nhất với panadol" -> {"drugs":["hoạt huyết nhất nhất","panadol"]}. Trả JSON {"drugs":[...]}.',
                },
                {"role": "user", "content": cleaned},
            ],
            timeout_s=10.0,
            temperature=0.0,
            max_tokens=400,
            json_object=True,
        )
        parsed = json.loads(raw)
        items = parsed.get("drugs", []) if isinstance(parsed, dict) else parsed
        if isinstance(items, list):
            return _dedupe_queries([str(x) for x in items]), "groq"
    except Exception:
        pass

    return _fallback_split_drugs(cleaned), "fallback"


def _build_fallback_explanation(
    selected_drugs: list[SelectedDrugSummary],
    duplicates: list[DuplicateIngredient],
    interactions: list[InteractionItem],
    herbal_warnings: list[str],
    unmapped_warnings: list[str],
    evidence: list[EvidenceItem],
) -> str:
    lines: list[str] = []
    lines.append(f"Đã kiểm tra {len(selected_drugs)} thuốc bạn chọn:")

    if duplicates:
        lines.append("\n1. Cảnh báo TRÙNG HOẠT CHẤT:")
        for d in duplicates:
            lines.append(f"- Hoạt chất **{d.ingredient}** xuất hiện trong: {', '.join(d.drugs)} (nguy cơ quá liều nếu dùng chung).")

    if interactions:
        lines.append("\n2. Tương tác thuốc phát hiện (theo DDInter 2.0):")
        for it in interactions:
            ml_note = ""
            if it.ml_pred_level and it.ml_confidence is not None:
                ml_note = f" [Ước lượng ML tham khảo ({it.ml_model}): {it.ml_pred_level} ({round(it.ml_confidence * 100)}%), chưa xác nhận lâm sàng]"
            lines.append(f"- **{it.drug_a_vn}** ({it.ingredient_a}) + **{it.drug_b_vn}** ({it.ingredient_b}): **{it.level_vi}**.{ml_note}")
    else:
        lines.append("\n2. Tương tác thuốc: Không ghi nhận cặp tương tác nào trong dữ liệu DDInter 2.0 cho các hoạt chất đã ánh xạ.")

    if herbal_warnings or unmapped_warnings:
        lines.append("\n3. Lưu ý thiếu dữ liệu / Đông dược:")
        for w in herbal_warnings + unmapped_warnings:
            lines.append(f"- {w}")

    if evidence:
        lines.append("\n4. Nguồn tham khảo đã trích xuất:")
        for ev in evidence[:3]:
            lines.append(f"- [{ev.source}] {ev.ingredient} ({ev.section})")

    lines.append("\nThông tin chỉ mang tính tham khảo, không thay thế chẩn đoán hay chỉ định của bác sĩ/dược sĩ. Không tự ý ngưng hoặc đổi thuốc khi chưa hỏi ý kiến chuyên môn.")
    return "\n".join(lines)


def generate_explanation(
    selected_drugs: list[SelectedDrugSummary],
    duplicates: list[DuplicateIngredient],
    interactions: list[InteractionItem],
    herbal_warnings: list[str],
    unmapped_warnings: list[str],
    evidence: list[EvidenceItem],
    include_ai: bool = True,
) -> tuple[str, str, str]:
    fallback = _build_fallback_explanation(
        selected_drugs, duplicates, interactions, herbal_warnings, unmapped_warnings, evidence
    )
    if not include_ai:
        return fallback, "fallback", "Đã tắt chế độ AI theo yêu cầu."

    if not GROQ_API_KEY:
        return (
            fallback,
            "fallback",
            "Đang dùng chế độ tóm tắt tự động (chưa cấu hình GROQ_API_KEY trong backend/.env).",
        )

    sys_prompt = (
        "Bạn là MedSafe AI. Giải thích ngắn gọn bằng tiếng Việt (Markdown ###, -, **), không chào hỏi, bám sát dữ liệu.\n"
        "Cấm: bịa tương tác, chẩn đoán, kê đơn, khuyên tự đổi/ngưng thuốc.\n"
        "Nếu có trùng hoạt chất: nhấn mạnh nguy cơ quá liều, không viết câu trấn an kiểu 'không gây nguy hiểm'. "
        "Nếu có ml_uoc_luong: ghi rõ chỉ là dự báo ML tham khảo, chưa xác nhận lâm sàng. Dịch triệu chứng dễ hiểu (vd nervousness=bồn chồn).\n"
        "Gồm 4 mục ngắn: 1) Mức độ an toàn chung 2) Trùng hoạt chất & tương tác 3) Đông dược/thiếu dữ liệu (nếu có) 4) Nguồn & khuyên hỏi bác sĩ/dược sĩ."
    )

    payload: dict = {"thuoc": [d.ten_thuoc_short for d in selected_drugs]}
    if duplicates:
        payload["trung"] = [{"hc": d.ingredient, "thuoc": d.drugs} for d in duplicates]
    if interactions:
        payload["tuong_tac"] = [
            {
                "cap": f"{i.drug_a_vn} ({i.ingredient_a}) + {i.drug_b_vn} ({i.ingredient_b})",
                "muc": i.level_vi,
                **(
                    {"ml_uoc_luong": f"{i.ml_pred_level} ({round((i.ml_confidence or 0)*100)}%)"}
                    if i.ml_pred_level
                    else {}
                ),
            }
            for i in interactions
        ]
    warnings_all = herbal_warnings + unmapped_warnings
    if warnings_all:
        payload["canh_bao"] = warnings_all
    if evidence:
        payload["dan_chung"] = [
            {"nguon": e.source, "hc": e.ingredient, "trich": e.snippet[:260]}
            for e in evidence[:4]
        ]

    try:
        text = _call_groq(
            model=GROQ_REPORT_MODEL,
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            timeout_s=30.0,
            temperature=0.2,
            max_tokens=900,
        )
        if text:
            return text, "groq", f"Diễn giải bởi {GROQ_REPORT_MODEL}"
    except Exception as exc:
        return fallback, "fallback", f"Lỗi gọi Groq API ({exc}); đã chuyển sang tóm tắt tự động."

    return fallback, "fallback", "Không nhận được phản hồi từ Groq; đã dùng tóm tắt tự động."
