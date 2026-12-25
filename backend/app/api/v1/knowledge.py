from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.user import User
from app.rag.ingestion import DocumentIngestionError, ingest_upload
from app.rag.pipeline import answer_with_sources
from app.schemas.knowledge import (
    DocumentResponse,
    KnowledgeAnswer,
    KnowledgeQuestion,
)


router = APIRouter(prefix="/knowledge", tags=["Knowledge"])


@router.get("/documents", response_model=list[DocumentResponse])
def list_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(Document)
        .filter(Document.user_id == current_user.id)
        .order_by(Document.created_at.desc())
        .all()
    )


@router.post(
    "/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        ingested = await ingest_upload(file)
    except DocumentIngestionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (OSError, RuntimeError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Local embedding model is unavailable. Check backend network access "
                "and the configured EMBEDDING_MODEL."
            ),
        ) from exc

    document = Document(
        user_id=current_user.id,
        title=ingested.file_name.rsplit(".", 1)[0][:200] or "Untitled document",
        file_name=ingested.file_name,
        file_path="database://extracted-text",
        file_type=ingested.file_type,
        file_size=ingested.file_size,
        extracted_text=ingested.extracted_text,
        status="ready",
    )
    db.add(document)
    db.flush()
    document.chunks = [
        DocumentChunk(
            user_id=current_user.id,
            chunk_index=index,
            content=chunk,
            embedding=vector,
            source_label=ingested.file_name,
        )
        for index, (chunk, vector) in enumerate(
            zip(ingested.chunks, ingested.embeddings)
        )
    ]
    db.commit()
    db.refresh(document)
    return document


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    document = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id,
    ).first()
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    db.delete(document)
    db.commit()


@router.post("/ask", response_model=KnowledgeAnswer)
def ask_knowledge(
    data: KnowledgeQuestion,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return answer_with_sources(db, current_user.id, data.question)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc