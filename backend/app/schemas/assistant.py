from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AgentProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AgentTaskProposal(AgentProposal):
    title: str = Field(min_length=1, max_length=200)
    priority: Literal["low", "medium", "high"] = "medium"
    due_at: datetime | None = None

    @field_validator("title")
    @classmethod
    def require_nonblank_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Task title must not be blank.")
        return value


class AgentExpenseProposal(AgentProposal):
    title: str = Field(min_length=1, max_length=200)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    category: str | None = Field(default=None, max_length=100)
    transaction_date: date = Field(default_factory=date.today)

    @field_validator("title")
    @classmethod
    def require_nonblank_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Expense title must not be blank.")
        return value


class AgentLearningTopicProposal(AgentProposal):
    title: str = Field(min_length=1, max_length=200)
    subject: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=4000)

    @field_validator("title", "subject")
    @classmethod
    def require_nonblank_value(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field must not be blank.")
        return value


class ConversationCreate(BaseModel):
    title: str = Field(default="New Conversation", min_length=1, max_length=200)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        return value.strip() or "New Conversation"


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    agent_type: str
    created_at: datetime
    updated_at: datetime


class ConversationMessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def require_nonblank_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message must not be blank.")
        return value


class ConversationMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    created_at: datetime
    message_metadata: dict[str, Any] | None


class AgentTurnResponse(BaseModel):
    conversation: ConversationResponse
    user_message: ConversationMessageResponse
    assistant_message: ConversationMessageResponse
    agents: list[str]
    pending_approval_id: int | None


class ApprovalDecision(BaseModel):
    decision: Literal["approve", "reject"]


class AgentApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    action: str
    payload: dict[str, Any]
    status: str
    result: str | None
    created_at: datetime
    resolved_at: datetime | None
