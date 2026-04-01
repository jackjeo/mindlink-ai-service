from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class Skill(BaseModel):
    id: Optional[str] = None
    app_id: str
    user_id: str
    name: str
    description: str
    trigger: List[str]
    code: str
    memory_template: Optional[str] = None
    permissions: List[str] = []
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class SkillCreate(BaseModel):
    app_id: str
    user_id: str
    name: str
    description: str
    trigger: List[str]
    code: str
    memory_template: Optional[str] = None
    permissions: List[str] = []


class SkillUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    trigger: Optional[List[str]] = None
    code: Optional[str] = None
    memory_template: Optional[str] = None
    permissions: Optional[List[str]] = None


class SkillExecuteRequest(BaseModel):
    params: dict = Field(default_factory=dict)
    context: dict = Field(default_factory=dict)


class SkillExecuteResult(BaseModel):
    success: bool
    result: Optional[dict] = None
    error: Optional[str] = None
    memory_written: Optional[str] = None
