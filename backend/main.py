from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.admin.routes import router as admin_router
from backend.auth.routes import router as auth_router
from backend.chat.routes import router as chat_router
from backend.config import settings

app = FastAPI(
    title="ValleyBot API",
    description="API do assistente de Stardew Valley (RAG + LLM).",
    version="1.0.0",
    debug=settings.DEBUG,
)

if settings.CORS_ENABLED:
    # Origens explícitas (nunca "*" junto de allow_credentials — o browser rejeita).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS or ["http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(admin_router)


@app.get("/")
async def root():
    return {"message": "ValleyBot API está funcionando!", "version": "1.0.0", "docs": "/docs"}


@app.get("/health")
async def health_check():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="0.0.0.0", port=5000, reload=settings.DEBUG)
