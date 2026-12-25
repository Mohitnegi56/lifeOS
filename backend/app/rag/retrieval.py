from sqlalchemy.orm import Session

from app.models.document_chunk import DocumentChunk
from app.models.document import Document
from app.rag.embeddings import embed_texts


def search_chunks(
    db: Session,
    user_id: int,
    query: str,
    limit: int,
) -> list[tuple[DocumentChunk, float]]:
    query = query.strip()
    if not query:
        return []
    query_vector = embed_texts([query])[0]
    distance = DocumentChunk.embedding.cosine_distance(query_vector)
    rows = (
        db.query(DocumentChunk, distance.label("distance"))
        .join(Document, Document.id == DocumentChunk.document_id)
        .filter(DocumentChunk.user_id == user_id)
        .order_by(distance.asc())
        .limit(limit)
        .all()
    )
    return [(chunk, float(score)) for chunk, score in rows]