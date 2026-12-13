"""AI agents and knowledge base."""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class AIAgentWrite(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = Field(default=None, max_length=255)
    system_prompt: str = Field(min_length=1, max_length=8000)
    model: Optional[str] = Field(default=None, max_length=80)
    temperature: float = Field(default=0.7, ge=0, le=2)
    use_knowledge: bool = True
    use_catalog: bool = True
    handoff_keywords: Optional[str] = Field(default=None, max_length=255)
    is_default: bool = False
    is_active: bool = True


class AIAgentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: Optional[str] = None
    system_prompt: str
    model: Optional[str] = None
    temperature: float
    use_knowledge: bool
    use_catalog: bool
    handoff_keywords: Optional[str] = None
    is_default: bool
    is_active: bool
    created_at: datetime
    conversation_count: int = 0


class AgentTestRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class AgentTestResponse(BaseModel):
    reply: str
    handoff: bool
    sources: list[dict]


class KnowledgeDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    status: str
    error: Optional[str] = None
    chunk_count: int
    char_count: int
    created_at: datetime


class KnowledgeText(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=200_000)


class KnowledgeSearch(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
