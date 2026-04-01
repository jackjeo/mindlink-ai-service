from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from enum import Enum


class MemoryType(str, Enum):
    SHORT = "short"
    MEDIUM = "medium"
    LONG = "long"


class Memory(BaseModel):
    id: Optional[str] = None
    user_id: str
    app_id: Optional[str] = None
    session_id: Optional[str] = None
    type: MemoryType
    content: str
    embedding: Optional[List[float]] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class MemoryCreate(BaseModel):
    user_id: str
    app_id: Optional[str] = None
    session_id: Optional[str] = None
    type: MemoryType
    content: str


class MemorySummarizeRequest(BaseModel):
    user_id: str
    app_id: Optional[str] = None
    memory_type: MemoryType = MemoryType.MEDIUM
