from datetime import date

from sqlalchemy.orm import Session

from app.services.finance_service import monthly_report


def monthly_finance_overview(db: Session, user_id: int) -> dict[str, object]:
    today = date.today()
    return monthly_report(db, user_id, today.year, today.month)