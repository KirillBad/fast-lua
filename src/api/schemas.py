from typing import Annotated, Any
from uuid import uuid7
from annotated_types import MinLen
from pydantic import BaseModel, Field


class GeneratePayload(BaseModel):
    request_id: str | None = Field(default_factory=lambda: str(uuid7()))
    prompt: Annotated[str, MinLen(1)]


class CodeResponse(BaseModel):
    code: Annotated[str, MinLen(1)]


class HistoryResponse(BaseModel):
    request_id: str
    history: list[dict[str, Any]]
