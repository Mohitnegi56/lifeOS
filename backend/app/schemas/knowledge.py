from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    file_name: str
    file_type: str
    file_size: int
    status: str
    created_at: datetime


class KnowledgeQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=4000)

    @field_validator("question")
    @classmethod
    def require_nonblank_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Question must not be blank.")
        return value


class KnowledgeSource(BaseModel):
    document_id: int
    file_name: str
    chunk_index: int
    content: str
    similarity: float


class KnowledgeAnswer(BaseModel):
    answer: str
    sources: list[KnowledgeSource]
