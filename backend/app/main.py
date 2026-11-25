from fastapi import FastAPI

from app.routers import admins, auth, conversations, knowledge, unanswered

app = FastAPI(title="Chatbot RAG UMKM")
app.include_router(auth.router)
app.include_router(admins.router)
app.include_router(knowledge.router)
app.include_router(conversations.router)
app.include_router(unanswered.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
