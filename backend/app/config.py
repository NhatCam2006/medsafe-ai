"""Application configuration and environment loading."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
DB_PATH = ROOT_DIR / "data" / "medsafe.db"

load_dotenv(BACKEND_DIR / ".env", override=True)
load_dotenv(ROOT_DIR / ".env")

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_EXTRACT_MODEL = (
    os.getenv("GROQ_EXTRACT_MODEL", "openai/gpt-oss-20b").strip() or "openai/gpt-oss-20b"
)
GROQ_REPORT_MODEL = (
    os.getenv("GROQ_REPORT_MODEL", "openai/gpt-oss-120b").strip() or "openai/gpt-oss-120b"
)
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()

# Persistent Postgres database (Neon Free Tier) for users, quotas, cabinet, sessions, orders
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

# Server-side JWT signing secret
JWT_SECRET = os.getenv("JWT_SECRET", "").strip()
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_DAYS = int(os.getenv("JWT_EXPIRE_DAYS", "7") or "7")

# Explicit CORS origins (never use '*' with allow_credentials=True)
_raw_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,https://medsafe-ai-self.vercel.app",
)
ALLOWED_ORIGINS = [o.strip().rstrip("/") for o in _raw_origins.split(",") if o.strip()]

APP_BASE_URL = os.getenv("APP_BASE_URL", "http://localhost:5173").strip().rstrip("/")

# Admin accounts (comma-separated emails)
_raw_admins = os.getenv("ADMIN_EMAILS", "")
ADMIN_EMAILS = {e.strip().lower() for e in _raw_admins.split(",") if e.strip()}

# Demo checkout toggle (when True, orders can be confirmed locally/in demo without real bank link)
DEMO_BILLING_ENABLED = os.getenv("DEMO_BILLING_ENABLED", "false").strip().lower() in {"1", "true", "yes"}

# SePay VietQR credentials (no NFC Cas ID required)
SEPAY_BANK_CODE = os.getenv("SEPAY_BANK_CODE", "").strip()
SEPAY_ACCOUNT_NUMBER = os.getenv("SEPAY_ACCOUNT_NUMBER", "").strip()
SEPAY_ACCOUNT_NAME = os.getenv("SEPAY_ACCOUNT_NAME", "").strip()
SEPAY_WEBHOOK_API_KEY = os.getenv("SEPAY_WEBHOOK_API_KEY", "").strip()

# payOS VietQR credentials (optional fallback)
PAYOS_CLIENT_ID = os.getenv("PAYOS_CLIENT_ID", "").strip()
PAYOS_API_KEY = os.getenv("PAYOS_API_KEY", "").strip()
PAYOS_CHECKSUM_KEY = os.getenv("PAYOS_CHECKSUM_KEY", "").strip()
PAYOS_API_BASE = os.getenv("PAYOS_API_BASE", "https://api-merchant.payos.vn").strip().rstrip("/")
