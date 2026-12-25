from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePath

from fastapi import UploadFile
from pypdf import PdfReader
from pypdf.errors import PdfReadError, PdfStreamError
from starlette.concurrency import run_in_threadpool

from app.config import settings
from app.rag.chunking import chunk_text
from app.rag.embeddings import embed_texts


@dataclass(frozen=True)
class IngestedDocument:
    file_name: str
    file_type: str
    file_size: int
    extracted_text: str
    chunks: list[str]
    embeddings: list[list[float]]


class DocumentIngestionError(ValueError):
    pass


async def ingest_upload(upload: UploadFile) -> IngestedDocument:
    file_name = PurePath(upload.filename or "").name
    contents = await upload.read(settings.DOCUMENT_MAX_UPLOAD_BYTES + 1)
    return await run_in_threadpool(process_upload, file_name, contents)


def process_upload(file_name: str, contents: bytes) -> IngestedDocument:
    file_name = PurePath(file_name).name
    suffix = PurePath(file_name).suffix.casefold()
    if suffix not in {".pdf", ".txt"}:
        raise DocumentIngestionError("Only PDF and TXT documents are supported.")

    if not contents:
        raise DocumentIngestionError("The uploaded file is empty.")
    if len(contents) > settings.DOCUMENT_MAX_UPLOAD_BYTES:
        raise DocumentIngestionError("The uploaded document exceeds the 10 MB limit.")

    if suffix == ".txt":
        if b"\x00" in contents:
            raise DocumentIngestionError("The TXT file contains binary data.")
        try:
            text = contents.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise DocumentIngestionError("TXT files must use UTF-8 encoding.") from exc
        file_type = "text/plain"
    else:
        if b"%PDF-" not in contents[:1024]:
            raise DocumentIngestionError("The uploaded file is not a valid PDF.")
        try:
            reader = PdfReader(BytesIO(contents), strict=True)
            if reader.is_encrypted:
                raise DocumentIngestionError("Encrypted PDFs are not supported.")
            if len(reader.pages) > settings.DOCUMENT_MAX_PAGES:
                raise DocumentIngestionError(
                    f"PDFs are limited to {settings.DOCUMENT_MAX_PAGES} pages."
                )
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except DocumentIngestionError:
            raise
        except (PdfReadError, PdfStreamError, ValueError, OSError) as exc:
            raise DocumentIngestionError("Could not extract text from this PDF.") from exc
        file_type = "application/pdf"

    text = text.strip()
    if not text:
        raise DocumentIngestionError(
            "No extractable text was found. Scanned PDFs need OCR before upload."
        )
    chunks = chunk_text(text)
    if len(chunks) > settings.DOCUMENT_MAX_CHUNKS:
        raise DocumentIngestionError(
            f"Document is too large after extraction (limit: {settings.DOCUMENT_MAX_CHUNKS} chunks)."
        )
    embeddings = embed_texts(chunks)
    return IngestedDocument(
        file_name=file_name[:255],
        file_type=file_type,
        file_size=len(contents),
        extracted_text=text,
        chunks=chunks,
        embeddings=embeddings,
    )