from fastapi import FastAPI

from app.routers import admins, auth, chat, knowledge, unanswered

app = FastAPI(title="Chatbot RAG UMKM")
app.include_router(auth.router)
app.include_router(admins.router)
app.include_router(knowledge.router)
app.include_router(chat.router)
app.include_router(unanswered.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
