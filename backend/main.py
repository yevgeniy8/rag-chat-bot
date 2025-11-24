from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.database import Base, engine
from backend.routers import analysis, auth, chat, files

Base.metadata.create_all(bind=engine)

app = FastAPI(title="LLM Chat Study API")

origins = ["http://localhost:5173"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(files.router)
app.include_router(chat.router)
app.include_router(analysis.router)


@app.get("/")
def read_root():
    return {"message": "LLM Chat Study backend running"}
