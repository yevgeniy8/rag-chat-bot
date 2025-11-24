# LLM Chat Study

A full-stack Retrieval-Augmented Generation (RAG) playground with a FastAPI backend and React + Vite frontend. Users can upload and ingest documents into a FAISS vector store, compare baseline vs. RAG responses, and chat with context-aware retrieval. JWT authentication scopes data per user.

## Project structure
- `backend/` – FastAPI application (Python 3.11+) with SQLite, FAISS, sentence-transformers, and JWT auth.
- `frontend/` – React 18 + Vite + TypeScript + Tailwind UI with routes for Home, Files, Analysis, Chat, and Auth.

## Running the backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
The API will be available at `http://localhost:8000` with CORS enabled for `http://localhost:5173`.

## Running the frontend
```bash
cd frontend
npm install
npm run dev
```
Open the Vite dev server at `http://localhost:5173`.

## Notes
- Uploaded files are stored under `backend/backend/data/files` with per-user metadata tracked in SQLite and a FAISS index.
- The retrieval pipeline uses `sentence-transformers/all-mpnet-base-v2` for embeddings and a cross-encoder reranker for improved relevance.
- JWT tokens are issued via `/auth/login`; attach them as `Authorization: Bearer <token>` for protected endpoints.
