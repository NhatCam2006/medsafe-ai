"""Ingest Bộ Y tế QĐ 5948/QĐ-BYT PDFs from data/raw/qd5948/ into SQLite RAG."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import fitz  # PyMuPDF

ROOT_DIR = Path(__file__).resolve().parent.parent
QD_DIR = ROOT_DIR / "data" / "raw" / "qd5948"
DB_PATH = ROOT_DIR / "data" / "medsafe.db"


def chunk_text(text: str, size: int = 900, overlap: int = 100) -> list[str]:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    if not cleaned:
        return []
    chunks = []
    start = 0
    while start < len(cleaned):
        end = start + size
        chunks.append(cleaned[start:end])
        if end >= len(cleaned):
            break
        start = max(0, end - overlap)
    return chunks


def main() -> None:
    QD_DIR.mkdir(parents=True, exist_ok=True)
    pdfs = sorted(QD_DIR.glob("*.pdf"))
    if not pdfs:
        print(
            "Chưa có file PDF nào trong data/raw/qd5948/. "
            "Chép file PDF QĐ 5948/QĐ-BYT vào data/raw/qd5948/ rồi chạy lại script này."
        )
        return

    rows: list[tuple[str, str, str, str, str, str]] = []
    for pdf_path in pdfs:
        doc = fitz.open(pdf_path)
        full_text = "\n".join(page.get_text("text") for page in doc)
        for idx, ch in enumerate(chunk_text(full_text), start=1):
            rows.append(
                (
                    "qd5948",
                    f"QĐ 5948/QĐ-BYT ({pdf_path.name})",
                    "qd5948_general",
                    f"chunk_{idx}",
                    ch,
                    "",
                )
            )

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM rag_chunks WHERE source = 'qd5948'")
        conn.executemany(
            """
            INSERT INTO rag_chunks (source, title, ingredient_norm, section, content, url)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.execute("INSERT INTO rag_fts(rag_fts) VALUES('rebuild')")
        conn.commit()

    print(f"Indexed {len(rows)} QĐ 5948 RAG chunks from {len(pdfs)} PDF(s).")


if __name__ == "__main__":
    main()
