from datetime import datetime
from typing import Optional, List, Dict, Any

from pydantic import BaseModel, Field


# ─────────────────────────────────────────────────────────
# Document Schemas
# ─────────────────────────────────────────────────────────

class DocumentResponse(BaseModel):
    id: str
    filename: str
    file_type: str
    title: Optional[str] = None
    status: str
    error_message: Optional[str] = None
    chunk_count: int
    created_at: datetime
    
    class Config:
        from_attributes = True


class DocumentListResponse(BaseModel):
    items: List[DocumentResponse]
    total: int


# ─────────────────────────────────────────────────────────
# RAG / Search Schemas
# ─────────────────────────────────────────────────────────

class SearchRequest(BaseModel):
    query: str
    top_k: int = 5
    # Optional constraints could go here (e.g., specific document_id)


class EvidenceMetadata(BaseModel):
    document_id: str
    filename: str
    page_number: Optional[int] = None
    chunk_id: str
    score: float


class Evidence(BaseModel):
    text: str
    metadata: EvidenceMetadata


class SearchResponse(BaseModel):
    query: str
    results: List[Evidence]
    latency_ms: float


class AskRequest(BaseModel):
    query: str
    top_k: int = 5
    temperature: float = 0.3
    # Optional context bounds


class AskResponse(BaseModel):
    query: str
    answer: str
    sources: List[Evidence]
    generation_latency_ms: float
    retrieval_latency_ms: float
    model: str
