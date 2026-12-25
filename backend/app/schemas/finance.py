from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


TransactionType = Literal["expense", "income"]


class ExpenseCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    category: str | None = Field(default=None, max_length=100)
    transaction_type: TransactionType = "expense"
    payment_method: str | None = Field(default=None, max_length=50)
    transaction_date: date
    notes: str | None = None

    @field_validator("title")
    @classmethod
    def require_nonblank_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Transaction title must not be blank.")
        return value


class ExpenseUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    category: str | None = Field(default=None, max_length=100)
    transaction_type: TransactionType | None = None
    payment_method: str | None = Field(default=None, max_length=50)
    transaction_date: date | None = None
    notes: str | None = None

    @field_validator("title")
    @classmethod
    def require_nonblank_title_if_provided(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("Transaction title must not be blank.")
        return value


class ExpenseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    title: str
    amount: Decimal
    category: str
    category_source: str
    transaction_type: str
    payment_method: str | None
    transaction_date: date
    notes: str | None
    created_at: datetime


class ExpenseClassifyRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    notes: str | None = None


class ExpenseClassifyResponse(BaseModel):
    category: str
    source: str
    confidence: float | None
    training_samples: int


class MonthlyBudgetUpsert(BaseModel):
    year: int = Field(ge=2000, le=2100)
    month: int = Field(ge=1, le=12)
    category: str = Field(min_length=1, max_length=100)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class MonthlyBudgetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    year: int
    month: int
    category: str
    amount: Decimal
    spent: Decimal = Decimal("0.00")


class CategorySpending(BaseModel):
    category: str
    amount: Decimal


class MonthlyReportResponse(BaseModel):
    year: int
    month: int
    total_expenses: Decimal
    total_income: Decimal
    net: Decimal
    transaction_count: int
    categories: list[CategorySpending]

