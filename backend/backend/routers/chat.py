import time
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import ChatMessage, User
from ..services import rag

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    prompt: str
    top_k: int | None = 8
    use_rag: bool = True


class RetrievedChunk(BaseModel):
    text: str
    score: float
    meta: dict


class ChatResponse(BaseModel):
    answer: str
    retrieved_chunks: List[RetrievedChunk] | None = None


class ChatHistoryItem(BaseModel):
    role: str
    content: str
    created_at: str

    class Config:
        orm_mode = True


def _fake_llm_answer(prompt: str) -> str:
    return f"LLM response: {prompt[:400]}"


def _build_rag_prompt(context: str, question: str) -> str:
    return (
        "You are a helpful assistant that only answers from the provided context. "
        "If the answer cannot be found in the context, say you don't know.\n""Context:\n" + context + "\nQuestion: " + question
    )


@router.post("", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    hits = []
    answer_prompt = payload.prompt
    if payload.use_rag:
        hits = rag.retrieve(current_user.id, payload.prompt, top_k=payload.top_k or 8)
        if not hits:
            raise HTTPException(status_code=400, detail="No ingested files available for RAG")
        context = rag.build_context(hits)
        answer_prompt = _build_rag_prompt(context, payload.prompt)
    start = time.time()
    answer_text = _fake_llm_answer(answer_prompt)
    latency = time.time() - start

    user_msg = ChatMessage(user_id=current_user.id, role="user", content=payload.prompt)
    assistant_msg = ChatMessage(user_id=current_user.id, role="assistant", content=answer_text)
    db.add_all([user_msg, assistant_msg])
    db.commit()

    serialized_hits = [RetrievedChunk(text=h["text"], score=h.get("rerank_score") or h.get("score", 0.0), meta=h["meta"]) for h in hits]
    return ChatResponse(answer=answer_text, retrieved_chunks=serialized_hits or None)


@router.get("/history", response_model=List[ChatHistoryItem])
def history(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == current_user.id)
        .order_by(ChatMessage.created_at.desc())
        .limit(50)
        .all()
    )
    return list(reversed(messages))
