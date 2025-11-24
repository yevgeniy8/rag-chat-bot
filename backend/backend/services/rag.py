import json
from pathlib import Path
from typing import Dict, List, Tuple

import faiss
import numpy as np
from sentence_transformers import CrossEncoder, SentenceTransformer

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "index"
INDEX_PATH = DATA_DIR / "index.faiss"
META_PATH = DATA_DIR / "metadata.json"

EMBED_MODEL_NAME = "sentence-transformers/all-mpnet-base-v2"
RERANK_MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"

_embedding_model: SentenceTransformer | None = None
_rerank_model: CrossEncoder | None = None


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def get_embedding_model() -> SentenceTransformer:
    global _embedding_model
    if _embedding_model is None:
        _embedding_model = SentenceTransformer(EMBED_MODEL_NAME)
    return _embedding_model


def get_rerank_model() -> CrossEncoder:
    global _rerank_model
    if _rerank_model is None:
        _rerank_model = CrossEncoder(RERANK_MODEL_NAME)
    return _rerank_model


def load_metadata() -> List[Dict]:
    ensure_data_dir()
    if META_PATH.exists():
        with open(META_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_metadata(meta: List[Dict]) -> None:
    ensure_data_dir()
    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(meta, f)


def _empty_index(dim: int) -> faiss.IndexFlatIP:
    index = faiss.IndexFlatIP(dim)
    return index


def load_index(dim: int) -> faiss.IndexFlatIP:
    ensure_data_dir()
    if INDEX_PATH.exists():
        return faiss.read_index(str(INDEX_PATH))
    index = _empty_index(dim)
    faiss.write_index(index, str(INDEX_PATH))
    return index


def persist_index(index: faiss.Index) -> None:
    ensure_data_dir()
    faiss.write_index(index, str(INDEX_PATH))


def embed_texts(texts: List[str]) -> np.ndarray:
    model = get_embedding_model()
    embeddings = model.encode(texts, convert_to_numpy=True, normalize_embeddings=True)
    return embeddings


def embed_query(text: str) -> np.ndarray:
    return embed_texts([text])[0]


def rebuild_index(metas: List[Dict]) -> None:
    model = get_embedding_model()
    dim = model.get_sentence_embedding_dimension()
    index = _empty_index(dim)
    if metas:
        vectors = [np.array(m["vector"], dtype=np.float32) for m in metas]
        index.add(np.vstack(vectors))
    persist_index(index)


def add_embeddings(texts: List[str], metas: List[Dict]) -> None:
    model = get_embedding_model()
    dim = model.get_sentence_embedding_dimension()
    index = load_index(dim)
    vectors = embed_texts(texts)
    for i, vec in enumerate(vectors):
        metas[i]["vector"] = vec.tolist()
    meta_store = load_metadata()
    meta_store.extend(metas)
    save_metadata(meta_store)
    index.add(vectors)
    persist_index(index)


def vector_search(user_id: int, query_vector: np.ndarray, top_k: int = 10) -> List[Dict]:
    meta_store = load_metadata()
    if not meta_store:
        return []
    dim = len(query_vector)
    index = load_index(dim)
    D, I = index.search(np.array([query_vector]), top_k)
    results = []
    for score, idx in zip(D[0], I[0]):
        if idx == -1:
            continue
        if idx >= len(meta_store):
            continue
        meta = meta_store[idx]
        if meta.get("user_id") != user_id:
            continue
        results.append({"score": float(score), "meta": meta, "text": meta.get("text", "")})
    return results


def rerank(query: str, hits: List[Dict], top_k: int = 5) -> List[Dict]:
    if not hits:
        return []
    model = get_rerank_model()
    pairs = [(query, h["text"]) for h in hits]
    scores = model.predict(pairs)
    rescored = []
    for h, score in zip(hits, scores):
        rescored.append({**h, "rerank_score": float(score)})
    rescored.sort(key=lambda x: x["rerank_score"], reverse=True)
    return rescored[:top_k]


def retrieve(user_id: int, query: str, top_k: int = 8) -> List[Dict]:
    query_vec = embed_query(query)
    coarse = vector_search(user_id, query_vec, top_k=25)
    ranked = rerank(query, coarse, top_k=top_k)
    return ranked


def build_context(hits: List[Dict]) -> str:
    lines = []
    for idx, hit in enumerate(hits, start=1):
        meta = hit.get("meta", {})
        file_name = meta.get("file") or meta.get("file_id")
        page = meta.get("page", "?")
        snippet = " ".join(hit.get("text", "").split())
        lines.append(f"[{idx}] (file: {file_name}, page: {page}) {snippet}")
    return "\n".join(lines)


def filter_metadata_for_user(user_id: int, file_id: int | None = None) -> Tuple[List[Dict], List[int]]:
    meta_store = load_metadata()
    metas = []
    indices = []
    for idx, meta in enumerate(meta_store):
        if meta.get("user_id") != user_id:
            continue
        if file_id is not None and meta.get("file_id") != file_id:
            continue
        metas.append(meta)
        indices.append(idx)
    return metas, indices


def remove_entries_for_file(user_id: int, file_id: int) -> None:
    meta_store = load_metadata()
    filtered = [m for m in meta_store if not (m.get("user_id") == user_id and m.get("file_id") == file_id)]
    save_metadata(filtered)
    rebuild_index(filtered)
