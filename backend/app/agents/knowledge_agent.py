from sqlalchemy.orm import Session

from app.rag.pipeline import answer_with_sources


def answer_document_question(
    db: Session,
    user_id: int,
    question: str,
) -> dict[str, object]:
    return answer_with_sources(db, user_id, question)