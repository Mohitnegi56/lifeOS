from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.ml.expense_classifier import EXPENSE_CATEGORIES
from app.models.user import User
from app.schemas.finance import (
    ExpenseClassifyRequest,
    ExpenseClassifyResponse,
    ExpenseCreate,
    ExpenseResponse,
    ExpenseUpdate,
    MonthlyBudgetResponse,
    MonthlyBudgetUpsert,
    MonthlyReportResponse,
)
from app.services import finance_service


router = APIRouter(prefix="/finance", tags=["Finance"])


@router.get("/categories", response_model=list[str])
def list_categories():
    return list(EXPENSE_CATEGORIES)


@router.post("/classify", response_model=ExpenseClassifyResponse)
def classify_expense(
    data: ExpenseClassifyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return finance_service.classify(
        db,
        current_user.id,
        data.title,
        data.notes,
    )


@router.get("/reports/monthly", response_model=MonthlyReportResponse)
def monthly_report(
    year: int | None = Query(default=None, ge=2000, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    today = date.today()
    report_year = year or today.year
    report_month = month or today.month
    return finance_service.monthly_report(
        db, current_user.id, report_year, report_month
    )


@router.get("/budgets", response_model=list[MonthlyBudgetResponse])
def list_budgets(
    year: int | None = Query(default=None, ge=2000, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    today = date.today()
    if (year is None) != (month is None):
        raise HTTPException(
            status_code=422,
            detail="Provide both year and month, or neither.",
        )
    return finance_service.get_monthly_budgets(
        db,
        current_user.id,
        year or today.year,
        month or today.month,
    )


@router.put("/budgets", response_model=MonthlyBudgetResponse)
def upsert_budget(
    data: MonthlyBudgetUpsert,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        budget = finance_service.upsert_budget(db, current_user.id, data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    result = finance_service.get_monthly_budgets(
        db, current_user.id, budget.year, budget.month
    )
    return next(row for row in result if row["id"] == budget.id)


@router.delete("/budgets/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_budget(
    budget_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    budget = finance_service.get_budget(db, current_user.id, budget_id)
    if budget is None:
        raise HTTPException(status_code=404, detail="Monthly budget not found.")
    finance_service.delete_budget(db, budget)


@router.get("/expenses", response_model=list[ExpenseResponse])
def list_expenses(
    year: int | None = Query(default=None, ge=2000, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    category: str | None = None,
    transaction_type: str | None = Query(default=None, pattern="^(expense|income)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if (year is None) != (month is None):
        raise HTTPException(
            status_code=422,
            detail="Provide both year and month, or neither.",
        )
    return finance_service.list_expenses(
        db,
        current_user.id,
        year,
        month,
        category,
        transaction_type,
    )


@router.post(
    "/expenses",
    response_model=ExpenseResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_expense(
    data: ExpenseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return finance_service.create_expense(db, current_user.id, data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/expenses/{expense_id}", response_model=ExpenseResponse)
def get_expense(
    expense_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    expense = finance_service.get_expense(db, current_user.id, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found.")
    return expense


@router.patch("/expenses/{expense_id}", response_model=ExpenseResponse)
def update_expense(
    expense_id: int,
    data: ExpenseUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    expense = finance_service.get_expense(db, current_user.id, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found.")
    try:
        return finance_service.update_expense(db, expense, data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(
    expense_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    expense = finance_service.get_expense(db, current_user.id, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found.")
    finance_service.delete_expense(db, expense)