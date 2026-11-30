"""Fetch openFDA Drug Label sections for high-priority ingredients and index into SQLite RAG."""

from __future__ import annotations

import json
import re
import sqlite3
import time
from pathlib import Path

import requests

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "medsafe.db"
RAW_OUT = ROOT_DIR / "data" / "raw" / "openfda_rag.json"

PRIORITY_INGREDIENTS = [
    "acetaminophen",
    "caffeine",
    "ibuprofen",
    "aspirin",
    "warfarin",
    "clopidogrel",
    "metformin",
    "atorvastatin",
    "amlodipine",
    "losartan",
    "omeprazole",
    "amoxicillin",
    "azithromycin",
    "ciprofloxacin",
    "diclofenac",
    "meloxicam",
    "celecoxib",
    "prednisolone",
    "dexamethasone",
    "chlorpheniramine",
    "pseudoephedrine",
    "cetirizine",
    "loratadine",
    "albuterol",
    "simvastatin",
    "rosuvastatin",
    "enalapril",
    "lisinopril",
    "furosemide",
    "hydrochlorothiazide",
    "spironolactone",
    "digoxin",
    "amiodarone",
    "fluoxetine",
    "sertraline",
    "diazepam",
    "tramadol",
    "codeine",
    "levothyroxine",
    "glimepiride",
    "allopurinol",
    "colchicine",
    "fluconazole",
    "metronidazole",
    "doxycycline",
    "clarithromycin",
    "rifampin",
    "phenylephrine",
    "naproxen",
    "pantoprazole",
]

OPENFDA_TO_DDINTER_NORM = {
    "aspirin": "acetylsalicylic acid",
    "albuterol": "salbutamol",
}


def clean_text(text: str, max_len: int = 1200) -> str:
    s = re.sub(r"\s+", " ", text or "").strip()
    if len(s) > max_len:
        s = s[: max_len - 3].rsplit(" ", 1)[0] + "..."
    return s


def fetch_label(ingredient: str) -> dict | None:
    url = "https://api.fda.gov/drug/label.json"
    params = {"search": f'openfda.generic_name:"{ingredient}"', "limit": 1}
    try:
        resp = requests.get(url, params=params, timeout=15)
        if resp.status_code != 200:
            return None
        data = resp.json()
        results = data.get("results") or []
        return results[0] if results else None
    except Exception:
        return None


def main() -> None:
    chunks: list[tuple[str, str, str, str, str, str]] = []
    raw_cache: dict[str, dict] = {}

    for ing in PRIORITY_INGREDIENTS:
        label = fetch_label(ing)
        if not label:
            continue
        raw_cache[ing] = {
            "id": label.get("id", ""),
            "effective_time": label.get("effective_time", ""),
        }
        norm_ing = OPENFDA_TO_DDINTER_NORM.get(ing, ing)
        title = f"openFDA Drug Label: {norm_ing.title()}"
        url = f"https://api.fda.gov/drug/label.json?search=openfda.generic_name:%22{ing}%22&limit=1"

        sections = [
            ("drug_interactions", label.get("drug_interactions")),
            ("warnings", label.get("warnings") or label.get("warnings_and_cautions")),
            ("contraindications", label.get("contraindications")),
        ]
        for sec_name, sec_val in sections:
            if not sec_val:
                continue
            text = " ".join(sec_val) if isinstance(sec_val, list) else str(sec_val)
            cleaned = clean_text(text)
            if len(cleaned) < 30:
                continue
            chunks.append(("openfda", title, norm_ing, sec_name, cleaned, url))
        time.sleep(0.15)

    RAW_OUT.parent.mkdir(parents=True, exist_ok=True)
    RAW_OUT.write_text(json.dumps(raw_cache, ensure_ascii=False, indent=2), encoding="utf-8")

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM rag_chunks WHERE source = 'openfda'")
        conn.executemany(
            """
            INSERT INTO rag_chunks (source, title, ingredient_norm, section, content, url)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            chunks,
        )
        conn.execute("INSERT INTO rag_fts(rag_fts) VALUES('rebuild')")
        conn.commit()

    print(f"Indexed {len(chunks)} openFDA RAG chunks from {len(raw_cache)} ingredients.")


if __name__ == "__main__":
    main()
