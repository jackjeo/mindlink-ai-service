from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class KnowledgeDoc(BaseModel):
    id: Optional[str] = None
    doc_id: str
    app_id: str
    title: str
    content: str
    chunks: List[str] = []
    chunk_count: int = 0
    created_at: Optional[datetime] = None


class KnowledgeUploadResponse(BaseModel):
    doc_id: str
    title: str
    chunk_count: int


class KnowledgeSearchRequest(BaseModel):
    query: str
    app_id: str
    top_k: int = 5


class KnowledgeSearchResult(BaseModel):
    doc_id: str
    title: str
    chunk: str
    score: float
