from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class Message(BaseModel):
    role: str
    content: str
    timestamp: Optional[datetime] = None


class Session(BaseModel):
    id: Optional[str] = None
    session_id: str
    app_id: str
    user_id: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class SessionHistory(BaseModel):
    session_id: str
    messages: List[Message]
