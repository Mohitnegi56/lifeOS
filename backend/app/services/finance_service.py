from datetime import date
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.ml.expense_classifier import (
    EXPENSE_CATEGORIES,
    LabeledExpense,
    predict_expense_category,
)
from app.models.expense import Expense
from app.models.monthly_budget import MonthlyBudget
from app.schemas.finance import ExpenseCreate, ExpenseUpdate, MonthlyBudgetUpsert


def list_expenses(
    db: Session,
    user_id: int,
    year: int | None = None,
    month: int | None = None,
    category: str | None = None,
    transaction_type: str | None = None,
) -> list[Expense]:
    query = db.query(Expense).filter(Expense.user_id == user_id)
    if year is not None and month is not None:
        query = query.filter(
            func.extract("year", Expense.transaction_date) == year,
            func.extract("month", Expense.transaction_date) == month,
        )
    if category:
        query = query.filter(Expense.category == category)
    if transaction_type:
        query = query.filter(Expense.transaction_type == transaction_type)
    return query.order_by(Expense.transaction_date.desc(), Expense.id.desc()).all()


def get_expense(db: Session, user_id: int, expense_id: int) -> Expense | None:
    return db.query(Expense).filter(
        Expense.id == expense_id,
        Expense.user_id == user_id
    ).first()


def _resolve_category(
    db: Session,
    user_id: int,
    title: str,
    notes: str | None,
    category: str | None,
) -> tuple[str, str]:
    if category is None or not category.strip():
        examples: list[LabeledExpense] = list(
            db.query(Expense.title, Expense.notes, Expense.category)
            .filter(
                Expense.user_id == user_id,
                Expense.transaction_type == "expense",
                Expense.category_source == "user",
            )
            .order_by(Expense.transaction_date.desc(), Expense.id.desc())
            .limit(500)
            .all()
        )
        prediction = predict_expense_category(title, notes, examples)
        return prediction["category"], prediction["source"]
    normalized = category.strip()
    if normalized not in EXPENSE_CATEGORIES:
        raise ValueError("Choose a category from the supported category list.")
    return normalized, "user"


def create_expense(
    db: Session,
    user_id: int,
    data: ExpenseCreate
) -> Expense:
    category, category_source = _resolve_category(
        db,
        user_id,
        data.title,
        data.notes,
        data.category,
    )
    if data.transaction_type == "income" and data.category is None:
        category = "Other"
        category_source = "keyword_rules"
    expense = Expense(
        user_id=user_id,
        title=data.title.strip(),
        amount=data.amount,
        category=category,
        category_source=category_source,
        transaction_type=data.transaction_type,
        payment_method=data.payment_method,
        transaction_date=data.transaction_date,
        notes=data.notes,
    )
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


def update_expense(db: Session, expense: Expense, data: ExpenseUpdate) -> Expense:
    nullable_fields = {"category", "payment_method", "notes"}
    updates = {
        field: value
        for field, value in data.model_dump(exclude_unset=True).items()
        if value is not None or field in nullable_fields
    }
    for field in ("title", "category"):
        if field in updates and updates[field] is not None:
            updates[field] = updates[field].strip()

    if "category" in updates:
        category, category_source = _resolve_category(
            db,
            expense.user_id,
            updates.get("title", expense.title),
            updates.get("notes", expense.notes),
            updates["category"],
        )
        updates["category"] = category
        expense.category_source = category_source

    for field, value in updates.items():
        setattr(expense, field, value)
    db.commit()
    db.refresh(expense)
    return expense


def delete_expense(db: Session, expense: Expense) -> None:
    db.delete(expense)
    db.commit()


def classify(
    db: Session,
    user_id: int,
    title: str,
    notes: str | None = None,
) -> dict[str, object]:
    examples: list[LabeledExpense] = list(
        db.query(Expense.title, Expense.notes, Expense.category)
        .filter(
            Expense.user_id == user_id,
            Expense.transaction_type == "expense",
            Expense.category_source == "user",
        )
        .order_by(Expense.transaction_date.desc(), Expense.id.desc())
        .limit(500)
        .all()
    )
    return predict_expense_category(title, notes, examples)


def upsert_budget(
    db: Session,
    user_id: int,
    data: MonthlyBudgetUpsert
) -> MonthlyBudget:
    if data.category not in EXPENSE_CATEGORIES:
        raise ValueError("Choose a category from the supported category list.")
    budget = db.query(MonthlyBudget).filter(
        MonthlyBudget.user_id == user_id,
        MonthlyBudget.year == data.year,
        MonthlyBudget.month == data.month,
        MonthlyBudget.category == data.category,
    ).first()
    if budget is None:
        budget = MonthlyBudget(user_id=user_id, **data.model_dump())
        db.add(budget)
    else:
        budget.amount = data.amount
    db.commit()
    db.refresh(budget)
    return budget


def get_monthly_budgets(
    db: Session,
    user_id: int,
    year: int,
    month: int
) -> list[dict[str, object]]:
    budgets = db.query(MonthlyBudget).filter(
        MonthlyBudget.user_id == user_id,
        MonthlyBudget.year == year,
        MonthlyBudget.month == month,
    ).order_by(MonthlyBudget.category.asc()).all()
    spent_rows = (
        db.query(Expense.category, func.coalesce(func.sum(Expense.amount), 0))
        .filter(
            Expense.user_id == user_id,
            Expense.transaction_type == "expense",
            func.extract("year", Expense.transaction_date) == year,
            func.extract("month", Expense.transaction_date) == month,
        )
        .group_by(Expense.category)
        .all()
    )
    spent_by_category = {category: Decimal(amount) for category, amount in spent_rows}
    return [
        {
            "id": budget.id,
            "user_id": budget.user_id,
            "year": budget.year,
            "month": budget.month,
            "category": budget.category,
            "amount": budget.amount,
            "spent": spent_by_category.get(budget.category, Decimal("0.00")),
        }
        for budget in budgets
    ]


def get_budget(db: Session, user_id: int, budget_id: int) -> MonthlyBudget | None:
    return db.query(MonthlyBudget).filter(
        MonthlyBudget.id == budget_id,
        MonthlyBudget.user_id == user_id
    ).first()


def delete_budget(db: Session, budget: MonthlyBudget) -> None:
    db.delete(budget)
    db.commit()


def monthly_report(db: Session, user_id: int, year: int, month: int) -> dict[str, object]:
    base = db.query(
        Expense.transaction_type,
        func.coalesce(func.sum(Expense.amount), 0),
        func.count(Expense.id),
    ).filter(
        Expense.user_id == user_id,
        func.extract("year", Expense.transaction_date) == year,
        func.extract("month", Expense.transaction_date) == month,
    ).group_by(Expense.transaction_type).all()
    totals = {kind: (Decimal(amount), count) for kind, amount, count in base}
    expense_total = totals.get("expense", (Decimal("0.00"), 0))[0]
    income_total = totals.get("income", (Decimal("0.00"), 0))[0]
    categories = (
        db.query(Expense.category, func.coalesce(func.sum(Expense.amount), 0))
        .filter(
            Expense.user_id == user_id,
            Expense.transaction_type == "expense",
            func.extract("year", Expense.transaction_date) == year,
            func.extract("month", Expense.transaction_date) == month,
        )
        .group_by(Expense.category)
        .order_by(func.sum(Expense.amount).desc())
        .all()
    )
    return {
        "year": year,
        "month": month,
        "total_expenses": expense_total,
        "total_income": income_total,
        "net": income_total - expense_total,
        "transaction_count": sum(count for _, count in totals.values()),
        "categories": [
            {"category": category, "amount": Decimal(amount)}
            for category, amount in categories
        ],
    }


def current_month() -> tuple[int, int]:
    today = date.today()
    return today.year, today.month