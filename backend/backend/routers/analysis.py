import time
from typing import List

import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import AnalysisRun, User
from ..services import rag

router = APIRouter(prefix="/analysis", tags=["analysis"])


class AnalysisRequest(BaseModel):
    prompt: str
    top_k: int | None = 8


class AnswerPayload(BaseModel):
    answer: str
    latency: float
    tokens: int


class MetricsPayload(BaseModel):
    cosine_similarity: float
    avg_retrieved_similarity: float


class AnalysisResponse(BaseModel):
    baseline: AnswerPayload
    rag: AnswerPayload
    metrics: MetricsPayload
    retrieved_chunks: List[dict]


class AnalysisHistoryItem(BaseModel):
    id: int
    prompt: str
    created_at: str
    cosine_similarity: float | None = None
    avg_retrieved_similarity: float | None = None

    class Config:
        orm_mode = True


class AnalysisDetail(AnalysisHistoryItem):
    baseline_answer: str | None
    rag_answer: str | None


class RetrievedChunk(BaseModel):
    text: str
    score: float
    meta: dict


@router.post("/compare", response_model=AnalysisResponse)
def compare(
    payload: AnalysisRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.top_k and payload.top_k <= 0:
        raise HTTPException(status_code=400, detail="top_k must be positive")

    start_baseline = time.time()
    baseline_answer = f"Baseline answer: {payload.prompt}"[:800]
    baseline_latency = time.time() - start_baseline

    hits = rag.retrieve(current_user.id, payload.prompt, top_k=payload.top_k or 8)
    if not hits:
        raise HTTPException(status_code=400, detail="No ingested files available for RAG")
    context = rag.build_context(hits)
    start_rag = time.time()
    rag_answer = f"RAG answer (context-aware): {payload.prompt}\n{context}"[:1200]
    rag_latency = time.time() - start_rag

    embed_baseline = rag.embed_query(baseline_answer)
    embed_rag = rag.embed_query(rag_answer)
    cosine_similarity = float(np.dot(embed_baseline, embed_rag))
    avg_retrieved_similarity = float(np.mean([h.get("rerank_score") or h.get("score", 0.0) for h in hits])) if hits else 0.0

    run = AnalysisRun(
        user_id=current_user.id,
        prompt=payload.prompt,
        baseline_answer=baseline_answer,
        rag_answer=rag_answer,
        baseline_latency=baseline_latency,
        rag_latency=rag_latency,
        baseline_tokens=len(baseline_answer.split()),
        rag_tokens=len(rag_answer.split()),
        cosine_similarity=cosine_similarity,
        avg_retrieved_similarity=avg_retrieved_similarity,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    retrieved_chunks = [RetrievedChunk(text=h["text"], score=h.get("rerank_score") or h.get("score", 0.0), meta=h["meta"]).dict() for h in hits]

    return AnalysisResponse(
        baseline=AnswerPayload(answer=baseline_answer, latency=baseline_latency, tokens=len(baseline_answer.split())),
        rag=AnswerPayload(answer=rag_answer, latency=rag_latency, tokens=len(rag_answer.split())),
        metrics=MetricsPayload(cosine_similarity=cosine_similarity, avg_retrieved_similarity=avg_retrieved_similarity),
        retrieved_chunks=retrieved_chunks,
    )


@router.get("/history", response_model=List[AnalysisHistoryItem])
def history(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    runs = (
        db.query(AnalysisRun)
        .filter(AnalysisRun.user_id == current_user.id)
        .order_by(AnalysisRun.created_at.desc())
        .limit(50)
        .all()
    )
    return list(runs)


@router.get("/{run_id}", response_model=AnalysisDetail)
def detail(run_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    run = (
        db.query(AnalysisRun)
        .filter(AnalysisRun.id == run_id, AnalysisRun.user_id == current_user.id)
        .first()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run
