"""Pydantic request and response models for MedSafe AI API."""

from __future__ import annotations

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    vn_drugs: int
    ddinter_drugs: int
    ddinter_pairs: int
    ingredient_alias: int
    rag_chunks: int
    ai_configured: bool
    ai_model: str


class ResolveRequest(BaseModel):
    queries: list[str] | None = Field(default=None, max_length=20)
    text: str | None = Field(default=None, max_length=2000)


class DrugCandidate(BaseModel):
    id: int
    so_dang_ky: str
    ten_thuoc: str
    ten_thuoc_short: str
    hoat_chat_raw: str
    ham_luong: str
    dang_bao_che: str
    is_het_han: bool
    is_herbal: bool
    ingredients_clean: list[str]
    mapped_ddinter: list[str]
    score: float


class ResolveItem(BaseModel):
    query: str
    status: str  # "exact" | "ambiguous" | "suggestion" | "not_found"
    message: str
    candidates: list[DrugCandidate]


class ResolveResponse(BaseModel):
    results: list[ResolveItem]
    extracted_queries: list[str] = Field(default_factory=list)
    extract_mode: str = "direct"


class AnalyzeRequest(BaseModel):
    drug_ids: list[int] = Field(..., min_length=1, max_length=20)
    include_ai: bool = True


class SelectedDrugSummary(BaseModel):
    id: int
    ten_thuoc_short: str
    so_dang_ky: str
    hoat_chat_raw: str
    ham_luong: str
    is_herbal: bool
    ingredients_clean: list[str]
    mapped_ddinter: list[str]
    unmapped_ingredients: list[str]


class DuplicateIngredient(BaseModel):
    ingredient: str
    ddinter_id: str | None = None
    drugs: list[str]


class InteractionItem(BaseModel):
    drug_a_vn: str
    drug_b_vn: str
    ingredient_a: str
    ingredient_b: str
    ddinter_id_a: str
    ddinter_id_b: str
    level: str  # Major | Moderate | Minor | Unknown
    level_vi: str
    ml_pred_level: str | None = None
    ml_confidence: float | None = None
    ml_model: str | None = None


class EvidenceItem(BaseModel):
    source: str
    title: str
    ingredient: str
    section: str
    snippet: str
    url: str = ""


class AnalyzeResponse(BaseModel):
    selected_drugs: list[SelectedDrugSummary]
    duplicate_ingredients: list[DuplicateIngredient]
    interactions: list[InteractionItem]
    herbal_warnings: list[str]
    unmapped_warnings: list[str]
    evidence: list[EvidenceItem]
    explanation: str
    ai_mode: str  # "groq" | "fallback"
    ai_note: str = ""


class GoogleAuthRequest(BaseModel):
    credential: str = Field(..., min_length=10)


class GoogleUserResponse(BaseModel):
    sub: str
    email: str
    name: str
    picture: str = ""
    role: str = "user"
    access_token: str = ""
    entitlements: dict | None = None


class CabinetProfileCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)


class CabinetItemCreate(BaseModel):
    profile_id: str | None = None
    drug_id: int
    ten_thuoc_short: str
    hoat_chat_raw: str = ""
    ham_luong: str = ""
    is_herbal: bool = False
    is_het_han: bool = False
    active: bool = True
    note: str = ""


class CabinetItemUpdate(BaseModel):
    active: bool | None = None
    note: str | None = None


class SessionUpsertRequest(BaseModel):
    id: str | None = None
    title: str = "Phiên kiểm tra mới"
    pinned: bool = False
    messages: list = Field(default_factory=list)


class BillingOrderCreate(BaseModel):
    plan_code: str = Field(..., pattern="^(plus_month|plus_year)$")


class DrugAutocompleteResponse(BaseModel):
    items: list[DrugCandidate]


class DrugSearchResponse(BaseModel):
    items: list[DrugCandidate]
    total: int
    page: int
    limit: int
    total_pages: int


class InteractionSummary(BaseModel):
    major: int = 0
    moderate: int = 0
    minor: int = 0
    unknown: int = 0
    total: int = 0


class IngredientInteractionItem(BaseModel):
    other_ddinter_id: str
    other_ingredient: str
    level: str
    level_vi: str
    ml_pred_level: str | None = None
    ml_confidence: float | None = None


class IngredientInteractionsResponse(BaseModel):
    ddinter_id: str
    ingredient: str
    summary: InteractionSummary
    items: list[IngredientInteractionItem]


class MappedIngredientInfo(BaseModel):
    vn_name: str
    ddinter_id: str
    ddinter_name: str


class DrugDetailResponse(BaseModel):
    id: int
    so_dang_ky: str
    ten_thuoc: str
    ten_thuoc_short: str
    hoat_chat_raw: str
    ham_luong: str
    dang_bao_che: str
    is_het_han: bool
    is_herbal: bool
    ingredients_clean: list[str]
    mapped_ingredients: list[MappedIngredientInfo]
    unmapped_ingredients: list[str]
    same_ingredient_drugs: list[DrugCandidate]
    interaction_summary: InteractionSummary
    top_interactions: list[IngredientInteractionItem]
    evidence: list[EvidenceItem]
