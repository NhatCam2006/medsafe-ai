"""FastAPI entrypoint for MedSafe AI."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.config import GOOGLE_CLIENT_ID, GROQ_API_KEY, GROQ_REPORT_MODEL
from app.db import get_conn
from app.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    GoogleAuthRequest,
    GoogleUserResponse,
    HealthResponse,
    ResolveRequest,
    ResolveResponse,
)
from app.services.checker import run_deterministic_checks
from app.services.llm import extract_drug_queries, generate_explanation
from app.services.rag import retrieve_evidence
from app.services.resolver import resolve_queries

app = FastAPI(title="MedSafe AI API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    with get_conn() as conn:
        vn_drugs = conn.execute("SELECT COUNT(*) FROM vn_drugs").fetchone()[0]
        ddinter_drugs = conn.execute("SELECT COUNT(*) FROM ddinter_drugs").fetchone()[0]
        ddinter_pairs = conn.execute("SELECT COUNT(*) FROM ddinter_pairs").fetchone()[0]
        ingredient_alias = conn.execute("SELECT COUNT(*) FROM ingredient_alias").fetchone()[0]
        rag_chunks = conn.execute("SELECT COUNT(*) FROM rag_chunks").fetchone()[0]

    return HealthResponse(
        status="ok",
        vn_drugs=vn_drugs,
        ddinter_drugs=ddinter_drugs,
        ddinter_pairs=ddinter_pairs,
        ingredient_alias=ingredient_alias,
        rag_chunks=rag_chunks,
        ai_configured=bool(GROQ_API_KEY),
        ai_model=GROQ_REPORT_MODEL,
    )


@app.post("/api/auth/google", response_model=GoogleUserResponse)
def auth_google(req: GoogleAuthRequest) -> GoogleUserResponse:
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(
            status_code=503,
            detail="Backend chưa cấu hình GOOGLE_CLIENT_ID.",
        )
    try:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token

        info = id_token.verify_oauth2_token(
            req.credential,
            google_requests.Request(),
            GOOGLE_CLIENT_ID,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=401,
            detail=f"Token Google không hợp lệ: {exc}",
        ) from exc

    return GoogleUserResponse(
        sub=str(info.get("sub", "")),
        email=str(info.get("email", "")),
        name=str(info.get("name") or info.get("email") or "User"),
        picture=str(info.get("picture") or ""),
    )


@app.post("/api/resolve", response_model=ResolveResponse)
def resolve(req: ResolveRequest) -> ResolveResponse:
    if req.queries:
        cleaned = [q.strip() for q in req.queries if q and q.strip()]
        if not cleaned:
            raise HTTPException(status_code=422, detail="Danh sách thuốc không hợp lệ.")
        return ResolveResponse(
            results=resolve_queries(cleaned),
            extracted_queries=cleaned,
            extract_mode="direct",
        )

    if req.text and req.text.strip():
        extracted, mode = extract_drug_queries(req.text.strip())
        if not extracted:
            return ResolveResponse(results=[], extracted_queries=[], extract_mode=mode)
        return ResolveResponse(
            results=resolve_queries(extracted),
            extracted_queries=extracted,
            extract_mode=mode,
        )

    raise HTTPException(status_code=422, detail="Vui lòng nhập tên thuốc hoặc nội dung cần kiểm tra.")


@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze(req: AnalyzeRequest) -> AnalyzeResponse:
    checks = run_deterministic_checks(req.drug_ids)
    evidence = retrieve_evidence(
        checks["selected_drugs"],
        checks["duplicate_ingredients"],
        checks["interactions"],
    )
    explanation, ai_mode, ai_note = generate_explanation(
        checks["selected_drugs"],
        checks["duplicate_ingredients"],
        checks["interactions"],
        checks["herbal_warnings"],
        checks["unmapped_warnings"],
        evidence,
        include_ai=req.include_ai,
    )
    return AnalyzeResponse(
        selected_drugs=checks["selected_drugs"],
        duplicate_ingredients=checks["duplicate_ingredients"],
        interactions=checks["interactions"],
        herbal_warnings=checks["herbal_warnings"],
        unmapped_warnings=checks["unmapped_warnings"],
        evidence=evidence,
        explanation=explanation,
        ai_mode=ai_mode,
        ai_note=ai_note,
    )
