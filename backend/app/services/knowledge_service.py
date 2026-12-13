"""
Knowledge base (RAG) for one business.

Upload -> extract text (PDF, DOCX, XLSX, CSV, TXT/MD) -> split into
overlapping chunks -> embed each chunk with Gemini -> store. At answer
time the customer's question is embedded and the closest chunks
(cosine similarity) are given to the AI as reference material.

Vectors are stored as JSON text so the same code runs on SQLite and
PostgreSQL; similarity is computed in Python, which is fast enough for
the few thousand chunks a small business has.
"""

import csv
import io
import json
import logging
import math
import re
import uuid
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.llm_client import GeminiClient
from app.config.settings import get_settings
from app.models.ai_agent import KnowledgeChunk, KnowledgeDocument

logger = logging.getLogger("app.services.knowledge")

CHUNK_SIZE = 1200  # characters
CHUNK_OVERLAP = 200
MAX_CHARS = 400_000  # per document, keeps embedding cost bounded
MIN_SCORE = 0.45  # below this a chunk is not considered relevant

EXTENSIONS = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".xlsx": "xlsx",
    ".xlsm": "xlsx",
    ".csv": "csv",
    ".txt": "text",
    ".md": "text",
}


def _extension(filename: str) -> str:
    match = re.search(r"(\.[A-Za-z0-9]+)$", filename or "")
    return match.group(1).lower() if match else ""


def extract_text(filename: str, data: bytes) -> str:
    kind = EXTENSIONS.get(_extension(filename))
    if kind is None:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported file type. Use PDF, DOCX, XLSX, CSV, TXT or MD.",
        )
    try:
        if kind == "pdf":
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data))
            return "\n\n".join((page.extract_text() or "") for page in reader.pages)
        if kind == "docx":
            import docx

            document = docx.Document(io.BytesIO(data))
            parts = [p.text for p in document.paragraphs]
            for table in document.tables:
                for row in table.rows:
                    parts.append(" | ".join(cell.text.strip() for cell in row.cells))
            return "\n".join(parts)
        if kind == "xlsx":
            from openpyxl import load_workbook

            workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            parts = []
            for sheet in workbook.worksheets:
                rows = list(sheet.iter_rows(values_only=True))
                if not rows:
                    continue
                header = [str(c).strip() if c is not None else "" for c in rows[0]]
                parts.append(f"# {sheet.title}")
                for row in rows[1:]:
                    cells = [
                        f"{header[i] or f'col{i + 1}'}: {value}"
                        for i, value in enumerate(row)
                        if value is not None and str(value).strip() != "" and i < len(header)
                    ]
                    if cells:
                        parts.append("; ".join(cells))
            return "\n".join(parts)
        text = data.decode("utf-8-sig", errors="replace")
        if kind == "csv":
            reader = csv.reader(io.StringIO(text))
            rows = list(reader)
            if not rows:
                return ""
            header = rows[0]
            return "\n".join(
                "; ".join(f"{header[i] if i < len(header) else f'col{i + 1}'}: {v}" for i, v in enumerate(row) if v.strip())
                for row in rows[1:]
            )
        return text
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Could not read %s: %s", filename, exc)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The file could not be read. Is it damaged?") from exc


def split_into_chunks(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """Splits on paragraph boundaries where possible, with overlap so facts at a boundary are not cut in half."""
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        return []
    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    chunks: List[str] = []
    current = ""
    for paragraph in paragraphs:
        while len(paragraph) > size:  # a single very long paragraph
            head, paragraph = paragraph[:size], paragraph[size - overlap :]
            if current:
                chunks.append(current)
                current = ""
            chunks.append(head)
        if len(current) + len(paragraph) + 1 > size and current:
            chunks.append(current)
            current = current[-overlap:] + "\n" + paragraph
        else:
            current = f"{current}\n{paragraph}" if current else paragraph
    if current.strip():
        chunks.append(current)
    return [c.strip() for c in chunks if c.strip()]


def _cosine(a: List[float], b: List[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


class KnowledgeService:
    def __init__(self, session: AsyncSession, business_id: uuid.UUID, llm: Optional[GeminiClient] = None) -> None:
        self.session = session
        self.business_id = business_id
        self._llm = llm

    @property
    def llm(self) -> GeminiClient:
        if self._llm is None:
            self._llm = GeminiClient()
        return self._llm

    async def list_documents(self) -> List[KnowledgeDocument]:
        rows = await self.session.scalars(
            select(KnowledgeDocument)
            .where(KnowledgeDocument.business_id == self.business_id)
            .order_by(KnowledgeDocument.created_at.desc())
        )
        return list(rows)

    async def add_document(self, filename: str, content_type: str, data: bytes, text: Optional[str] = None) -> KnowledgeDocument:
        """Extracts, chunks and embeds a document. The document row records failure instead of raising for AI errors."""
        max_bytes = get_settings().knowledge_max_upload_mb * 1024 * 1024
        if len(data) > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File too large ({get_settings().knowledge_max_upload_mb} MB max)",
            )
        if text is None:
            text = extract_text(filename, data)
        text = text[:MAX_CHARS]
        chunks = split_into_chunks(text)
        if not chunks:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No text found in this file (scanned PDFs need OCR first).",
            )

        document = KnowledgeDocument(
            business_id=self.business_id,
            filename=filename[:255],
            content_type=(content_type or "application/octet-stream")[:100],
            size_bytes=len(data),
            status="processing",
            char_count=len(text),
        )
        self.session.add(document)
        await self.session.commit()

        try:
            vectors = await self.llm.embed(chunks, task_type="RETRIEVAL_DOCUMENT")
        except Exception as exc:
            document.status = "failed"
            document.error = "Embedding failed. Check the Gemini API key and try again."[:255]
            await self.session.commit()
            logger.warning("Embedding failed for document %s: %s", document.id, exc)
            return document

        for position, (chunk, vector) in enumerate(zip(chunks, vectors)):
            self.session.add(
                KnowledgeChunk(
                    document_id=document.id,
                    business_id=self.business_id,
                    position=position,
                    content=chunk,
                    embedding=json.dumps([round(v, 6) for v in vector]),
                )
            )
        document.status = "ready"
        document.chunk_count = len(chunks)
        await self.session.commit()
        await self.session.refresh(document)
        return document

    async def delete_document(self, document_id: uuid.UUID) -> None:
        document = await self.session.get(KnowledgeDocument, document_id)
        if document is None or document.business_id != self.business_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
        await self.session.execute(delete(KnowledgeChunk).where(KnowledgeChunk.document_id == document.id))
        await self.session.delete(document)
        await self.session.commit()

    async def search(self, query: str, top_k: int = 4) -> List[dict]:
        """Most relevant chunks for a question: [{content, score, filename, document_id}]."""
        query = (query or "").strip()
        if not query:
            return []
        rows = (
            await self.session.execute(
                select(KnowledgeChunk.content, KnowledgeChunk.embedding, KnowledgeDocument.filename, KnowledgeDocument.id)
                .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
                .where(KnowledgeChunk.business_id == self.business_id, KnowledgeDocument.status == "ready")
            )
        ).all()
        if not rows:
            return []
        [query_vector] = await self.llm.embed([query[:2000]], task_type="RETRIEVAL_QUERY")
        scored = [
            {"content": content, "score": round(_cosine(query_vector, json.loads(embedding)), 4), "filename": filename, "document_id": doc_id}
            for content, embedding, filename, doc_id in rows
        ]
        scored.sort(key=lambda r: r["score"], reverse=True)
        return [r for r in scored[:top_k] if r["score"] >= MIN_SCORE]
