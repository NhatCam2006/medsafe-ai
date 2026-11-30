"""Build the offline-first SQLite database (data/medsafe.db) from data/clean/*.csv."""

from __future__ import annotations

import csv
import re
import sqlite3
import unicodedata
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CLEAN_DIR = ROOT_DIR / "data" / "clean"
DB_PATH = ROOT_DIR / "data" / "medsafe.db"


def to_ascii_norm(text: str) -> str:
    """Normalize Vietnamese/Unicode text to lowercase ASCII with single spaces."""
    if not text:
        return ""
    text = text.replace("đ", "d").replace("Đ", "d")
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return text.strip()


def short_drug_name(name: str) -> str:
    """Strip long trailing factory/registration parentheticals (>40 chars) for clean UI display."""
    if not name:
        return ""
    s = name.strip()
    while True:
        m = re.search(r"\s*\(([^()]{41,})\)\s*$", s)
        if not m:
            break
        s = s[: m.start()].strip()
    return s or name.strip()


def to_int_bool(val: str | bool | int) -> int:
    if isinstance(val, bool):
        return 1 if val else 0
    if isinstance(val, int):
        return 1 if val else 0
    return 1 if str(val).strip().lower() in {"true", "1", "yes"} else 0


def create_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        DROP TABLE IF EXISTS vn_drugs;
        DROP TABLE IF EXISTS ddinter_drugs;
        DROP TABLE IF EXISTS ddinter_pairs;
        DROP TABLE IF EXISTS ingredient_alias;
        DROP TABLE IF EXISTS rag_fts;
        DROP TABLE IF EXISTS rag_chunks;

        CREATE TABLE vn_drugs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            so_dang_ky TEXT,
            ten_thuoc TEXT,
            ten_thuoc_short TEXT,
            ten_thuoc_norm TEXT,
            ten_thuoc_ascii TEXT,
            is_het_han INTEGER DEFAULT 0,
            hoat_chat_raw TEXT,
            ham_luong TEXT,
            dang_bao_che TEXT,
            is_herbal INTEGER DEFAULT 0,
            ingredients_clean TEXT
        );

        CREATE INDEX idx_vn_drugs_ascii ON vn_drugs(ten_thuoc_ascii);
        CREATE INDEX idx_vn_drugs_norm ON vn_drugs(ten_thuoc_norm);
        CREATE INDEX idx_vn_drugs_hethan ON vn_drugs(is_het_han);

        CREATE TABLE ddinter_drugs (
            ddinter_id TEXT PRIMARY KEY,
            drug_name TEXT,
            drug_name_norm TEXT
        );
        CREATE INDEX idx_ddinter_drugs_norm ON ddinter_drugs(drug_name_norm);

        CREATE TABLE ddinter_pairs (
            id_a TEXT NOT NULL,
            id_b TEXT NOT NULL,
            drug_a TEXT NOT NULL,
            drug_b TEXT NOT NULL,
            level TEXT NOT NULL,
            PRIMARY KEY (id_a, id_b)
        );

        CREATE TABLE ingredient_alias (
            vn_name_norm TEXT PRIMARY KEY,
            ddinter_drug_name TEXT NOT NULL,
            ddinter_id TEXT NOT NULL,
            match_method TEXT
        );

        CREATE TABLE rag_chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            title TEXT NOT NULL,
            ingredient_norm TEXT NOT NULL,
            section TEXT NOT NULL,
            content TEXT NOT NULL,
            url TEXT DEFAULT ''
        );
        CREATE INDEX idx_rag_chunks_ing ON rag_chunks(ingredient_norm);
        CREATE INDEX idx_rag_chunks_src ON rag_chunks(source);

        CREATE VIRTUAL TABLE rag_fts USING fts5(
            title,
            ingredient_norm,
            section,
            content,
            content='rag_chunks',
            content_rowid='id'
        );
        """
    )


def load_vn_drugs(conn: sqlite3.Connection) -> int:
    path = CLEAN_DIR / "vn_drugs.csv"
    rows = []
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            ten_thuoc = (r.get("ten_thuoc") or "").strip()
            ten_short = short_drug_name(ten_thuoc)
            rows.append(
                (
                    (r.get("so_dang_ky") or "").strip(),
                    ten_thuoc,
                    ten_short,
                    (r.get("ten_thuoc_norm") or "").strip(),
                    to_ascii_norm(ten_short),
                    to_int_bool(r.get("is_het_han", "False")),
                    (r.get("hoat_chat_raw") or "").strip(),
                    (r.get("ham_luong") or "").strip(),
                    (r.get("dang_bao_che") or "").strip(),
                    to_int_bool(r.get("is_herbal", "False")),
                    (r.get("ingredients_clean") or "[]").strip(),
                )
            )
    conn.executemany(
        """
        INSERT INTO vn_drugs (
            so_dang_ky, ten_thuoc, ten_thuoc_short, ten_thuoc_norm, ten_thuoc_ascii,
            is_het_han, hoat_chat_raw, ham_luong, dang_bao_che, is_herbal, ingredients_clean
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    return len(rows)


def load_ddinter_drugs(conn: sqlite3.Connection) -> dict[str, tuple[str, str]]:
    path = CLEAN_DIR / "ddinter_drugs.csv"
    rows = []
    by_norm: dict[str, tuple[str, str]] = {}
    with path.open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            did = r["ddinter_id"].strip()
            name = r["drug_name"].strip()
            norm = r["drug_name_norm"].strip().lower()
            rows.append((did, name, norm))
            by_norm[norm] = (did, name)
    conn.executemany(
        "INSERT INTO ddinter_drugs (ddinter_id, drug_name, drug_name_norm) VALUES (?, ?, ?)",
        rows,
    )
    return by_norm


def load_ddinter_pairs(conn: sqlite3.Connection) -> int:
    path = CLEAN_DIR / "ddinter_pairs.csv"
    rows = []
    with path.open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            id_a = r["ddinter_id_a"].strip()
            drug_a = r["drug_a"].strip()
            id_b = r["ddinter_id_b"].strip()
            drug_b = r["drug_b"].strip()
            level = r["level"].strip()
            if id_a > id_b:
                id_a, id_b = id_b, id_a
                drug_a, drug_b = drug_b, drug_a
            rows.append((id_a, id_b, drug_a, drug_b, level))
    conn.executemany(
        "INSERT OR IGNORE INTO ddinter_pairs (id_a, id_b, drug_a, drug_b, level) VALUES (?, ?, ?, ?, ?)",
        rows,
    )
    return conn.execute("SELECT COUNT(*) FROM ddinter_pairs").fetchone()[0]


def load_ingredient_alias(
    conn: sqlite3.Connection, ddinter_by_norm: dict[str, tuple[str, str]]
) -> int:
    path = CLEAN_DIR / "ingredient_alias.csv"
    seen: dict[str, tuple[str, str, str]] = {}
    with path.open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            vn = r["vn_name_norm"].strip().lower()
            if vn:
                seen[vn] = (
                    r["ddinter_drug_name"].strip(),
                    r["ddinter_id"].strip(),
                    r["match_method"].strip(),
                )

    extra_variants = {
        "cafein": "caffeine",
        "caffein": "caffeine",
        "ceffein": "caffeine",
        "paracetamol": "acetaminophen",
        "aspirin": "acetylsalicylic acid",
        "salbutamol": "salbutamol",
        "albuterol": "salbutamol",
    }
    for vn_var, dd_norm in extra_variants.items():
        if vn_var not in seen and dd_norm in ddinter_by_norm:
            did, dname = ddinter_by_norm[dd_norm]
            seen[vn_var] = (dname, did, "vn_variant")

    rows = [(vn, dname, did, method) for vn, (dname, did, method) in seen.items()]
    conn.executemany(
        "INSERT INTO ingredient_alias (vn_name_norm, ddinter_drug_name, ddinter_id, match_method) VALUES (?, ?, ?, ?)",
        rows,
    )
    return len(rows)


def refresh_vn_and_aliases(conn: sqlite3.Connection) -> tuple[int, int]:
    """Reload only vn_drugs and ingredient_alias while preserving DDInter, ML predictions, and RAG."""
    dd_rows = conn.execute(
        "SELECT ddinter_id, drug_name, drug_name_norm FROM ddinter_drugs"
    ).fetchall()
    dd_by_norm = {r[2]: (r[0], r[1]) for r in dd_rows}
    conn.executescript(
        """
        DROP TABLE IF EXISTS vn_drugs;
        DROP TABLE IF EXISTS ingredient_alias;

        CREATE TABLE vn_drugs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            so_dang_ky TEXT,
            ten_thuoc TEXT,
            ten_thuoc_short TEXT,
            ten_thuoc_norm TEXT,
            ten_thuoc_ascii TEXT,
            is_het_han INTEGER DEFAULT 0,
            hoat_chat_raw TEXT,
            ham_luong TEXT,
            dang_bao_che TEXT,
            is_herbal INTEGER DEFAULT 0,
            ingredients_clean TEXT
        );
        CREATE INDEX idx_vn_drugs_ascii ON vn_drugs(ten_thuoc_ascii);
        CREATE INDEX idx_vn_drugs_norm ON vn_drugs(ten_thuoc_norm);
        CREATE INDEX idx_vn_drugs_hethan ON vn_drugs(is_het_han);

        CREATE TABLE ingredient_alias (
            vn_name_norm TEXT PRIMARY KEY,
            ddinter_drug_name TEXT NOT NULL,
            ddinter_id TEXT NOT NULL,
            match_method TEXT
        );
        """
    )
    vn_count = load_vn_drugs(conn)
    alias_count = load_ingredient_alias(conn, dd_by_norm)
    return vn_count, alias_count


def main() -> None:
    import sys

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    refresh_only = "--refresh-vn-only" in sys.argv
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        if refresh_only:
            vn_count, alias_count = refresh_vn_and_aliases(conn)
            conn.commit()
            print(f"Refreshed {DB_PATH} -> vn_drugs={vn_count}, ingredient_alias={alias_count} (DDInter, ML, RAG preserved)")
            return
        create_schema(conn)
        vn_count = load_vn_drugs(conn)
        dd_by_norm = load_ddinter_drugs(conn)
        pair_count = load_ddinter_pairs(conn)
        alias_count = load_ingredient_alias(conn, dd_by_norm)
        conn.commit()

    print(
        f"Built {DB_PATH} -> vn_drugs={vn_count}, ddinter_drugs={len(dd_by_norm)}, "
        f"ddinter_pairs={pair_count}, ingredient_alias={alias_count}"
    )


if __name__ == "__main__":
    main()
