"""Ingest LightGBM Unknown DDI severity predictions into data/medsafe.db."""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT_DIR / "data" / "clean" / "ddi_unknown_predictions.csv"
DB_PATH = ROOT_DIR / "data" / "medsafe.db"


def main() -> None:
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"Missing predictions CSV: {CSV_PATH}")

    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ddi_predictions (
            id_a TEXT NOT NULL,
            id_b TEXT NOT NULL,
            pred_level TEXT NOT NULL,
            prob_minor REAL NOT NULL,
            prob_moderate REAL NOT NULL,
            prob_major REAL NOT NULL,
            confidence REAL NOT NULL,
            model_name TEXT NOT NULL,
            PRIMARY KEY (id_a, id_b)
        )
        """
    )

    rows: list[tuple[str, str, str, float, float, float, float, str]] = []
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            a, b = r["id_a"].strip(), r["id_b"].strip()
            id_a, id_b = (a, b) if a <= b else (b, a)
            rows.append(
                (
                    id_a,
                    id_b,
                    r["pred_level"].strip(),
                    float(r["prob_minor"]),
                    float(r["prob_moderate"]),
                    float(r["prob_major"]),
                    float(r["confidence"]),
                    r["model_name"].strip(),
                )
            )

    conn.executemany(
        """
        INSERT OR REPLACE INTO ddi_predictions
        (id_a, id_b, pred_level, prob_minor, prob_moderate, prob_major, confidence, model_name)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM ddi_predictions").fetchone()[0]
    conn.close()
    print(f"Ingested {len(rows):,} rows into ddi_predictions (total in DB: {total:,}).")


if __name__ == "__main__":
    main()
