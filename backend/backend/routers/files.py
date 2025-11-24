import os
import uuid
from pathlib import Path
from typing import List, Tuple

import mammoth
import numpy as np
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import File as FileModel, User
from ..services import rag

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "files"

router = APIRouter(prefix="/files", tags=["files"])


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def chunk_text(text: str, chunk_size: int = 350, overlap: int = 100) -> List[Tuple[str, int, int]]:
    chunks = []
    start = 0
    text_length = len(text)
    while start < text_length:
        end = min(start + chunk_size, text_length)
        chunk = text[start:end]
        chunks.append((chunk, start, end))
        start = end - overlap
        if start < 0:
            start = 0
    return chunks


def extract_text_from_pdf(path: Path) -> List[str]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return pages


def extract_text_from_docx(path: Path) -> str:
    import docx

    document = docx.Document(str(path))
    paragraphs = [p.text for p in document.paragraphs]
    return "\n".join(paragraphs)


class FileItem(BaseModel):
    id: int
    original_name: str
    size_bytes: int
    mime_type: str
    created_at: str
    ingested: bool

    class Config:
        orm_mode = True


@router.post("/upload", response_model=FileItem)
def upload_file(
    uploaded_file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_data_dir()
    file_extension = uploaded_file.filename.split(".")[-1].lower()
    if file_extension not in {"pdf", "docx", "doc", "txt"}:
        raise HTTPException(status_code=400, detail="Unsupported file type")
    stored_name = f"{uuid.uuid4()}_{uploaded_file.filename}"
    stored_path = DATA_DIR / stored_name
    with stored_path.open("wb") as f:
        f.write(uploaded_file.file.read())
    file_record = FileModel(
        user_id=current_user.id,
        original_name=uploaded_file.filename,
        stored_name=stored_name,
        size_bytes=stored_path.stat().st_size,
        mime_type=uploaded_file.content_type or "application/octet-stream",
    )
    db.add(file_record)
    db.commit()
    db.refresh(file_record)
    return FileItem(
        id=file_record.id,
        original_name=file_record.original_name,
        size_bytes=file_record.size_bytes,
        mime_type=file_record.mime_type,
        created_at=str(file_record.created_at),
        ingested=False,
    )


def _prepare_pdf_chunks(path: Path) -> List[Tuple[str, int, int, int]]:
    pages = extract_text_from_pdf(path)
    chunks = []
    for page_num, text in enumerate(pages, start=1):
        cumulative_offset = 0
        for chunk, start, end in chunk_text(text):
            chunks.append((chunk, page_num, cumulative_offset + start, cumulative_offset + end))
        cumulative_offset += len(text)
    return chunks


def _prepare_docx_chunks(path: Path) -> List[Tuple[str, int, int, int]]:
    text = extract_text_from_docx(path)
    chunks = []
    for chunk, start, end in chunk_text(text):
        chunks.append((chunk, 1, start, end))
    return chunks


def _prepare_txt_chunks(path: Path) -> List[Tuple[str, int, int, int]]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    chunks = []
    for chunk, start, end in chunk_text(text):
        chunks.append((chunk, 1, start, end))
    return chunks


@router.post("/{file_id}/ingest")
def ingest_file(
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    file_record = db.query(FileModel).filter(FileModel.id == file_id, FileModel.user_id == current_user.id).first()
    if not file_record:
        raise HTTPException(status_code=404, detail="File not found")
    stored_path = DATA_DIR / file_record.stored_name
    if not stored_path.exists():
        raise HTTPException(status_code=404, detail="Stored file missing")

    file_extension = file_record.stored_name.split(".")[-1].lower()
    if file_extension == "pdf":
        chunks = _prepare_pdf_chunks(stored_path)
    elif file_extension in {"docx", "doc"}:
        chunks = _prepare_docx_chunks(stored_path)
    else:
        chunks = _prepare_txt_chunks(stored_path)

    texts = [c[0] for c in chunks]
    metas = []
    for idx, (chunk_text_value, page, start, end) in enumerate(chunks):
        metas.append(
            {
                "user_id": current_user.id,
                "file_id": file_record.id,
                "file": file_record.original_name,
                "page": page,
                "chunk_id": idx,
                "start": start,
                "end": end,
                "text": chunk_text_value,
            }
        )

    rag.add_embeddings(texts, metas)

    return {"file_id": file_record.id, "chunks_ingested": len(chunks)}


@router.get("", response_model=List[FileItem])
def list_files(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    files = db.query(FileModel).filter(FileModel.user_id == current_user.id).all()
    meta_store, _ = rag.filter_metadata_for_user(current_user.id)
    ingested_ids = {m.get("file_id") for m in meta_store}
    items = []
    for f in files:
        items.append(
            FileItem(
                id=f.id,
                original_name=f.original_name,
                size_bytes=f.size_bytes,
                mime_type=f.mime_type,
                created_at=str(f.created_at),
                ingested=f.id in ingested_ids,
            )
        )
    return items


@router.delete("/{file_id}")
def delete_file(file_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    file_record = db.query(FileModel).filter(FileModel.id == file_id, FileModel.user_id == current_user.id).first()
    if not file_record:
        raise HTTPException(status_code=404, detail="File not found")
    stored_path = DATA_DIR / file_record.stored_name
    if stored_path.exists():
        stored_path.unlink()
    rag.remove_entries_for_file(current_user.id, file_record.id)
    db.delete(file_record)
    db.commit()
    return {"status": "deleted"}


class PreviewResponse(BaseModel):
    kind: str
    url: str | None = None
    html: str | None = None
    text: str | None = None


@router.get("/{file_id}/preview", response_model=PreviewResponse)
def preview_file(file_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    file_record = db.query(FileModel).filter(FileModel.id == file_id, FileModel.user_id == current_user.id).first()
    if not file_record:
        raise HTTPException(status_code=404, detail="File not found")
    stored_path = DATA_DIR / file_record.stored_name
    ext = file_record.stored_name.split(".")[-1].lower()
    if ext == "pdf":
        return PreviewResponse(kind="pdf", url=f"/files/{file_id}/download")
    if ext in {"doc", "docx"}:
        with stored_path.open("rb") as f:
            result = mammoth.convert_to_html(f)
        return PreviewResponse(kind="docx", html=result.value)
    if ext == "txt":
        return PreviewResponse(kind="txt", text=stored_path.read_text(encoding="utf-8", errors="ignore"))
    raise HTTPException(status_code=400, detail="Unsupported file type")


@router.get("/{file_id}/download")
def download_file(file_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    file_record = db.query(FileModel).filter(FileModel.id == file_id, FileModel.user_id == current_user.id).first()
    if not file_record:
        raise HTTPException(status_code=404, detail="File not found")
    stored_path = DATA_DIR / file_record.stored_name
    if not stored_path.exists():
        raise HTTPException(status_code=404, detail="File missing")
    return FileResponse(str(stored_path), filename=file_record.original_name)
