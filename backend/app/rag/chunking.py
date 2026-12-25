from app.config import settings


def chunk_text(
    text: str,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[str]:
    size = chunk_size or settings.DOCUMENT_CHUNK_SIZE
    step_overlap = (
        settings.DOCUMENT_CHUNK_OVERLAP if overlap is None else overlap
    )
    if size <= 0 or step_overlap < 0 or step_overlap >= size:
        raise ValueError("Chunk overlap must be non-negative and smaller than chunk size.")

    normalized = " ".join(text.split())
    if not normalized:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(normalized):
        end = min(start + size, len(normalized))
        if end < len(normalized):
            boundary = normalized.rfind(" ", start, end)
            if boundary > start + size // 2:
                end = boundary
        chunk = normalized[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end == len(normalized):
            break
        start = max(start + 1, end - step_overlap)
    return chunks