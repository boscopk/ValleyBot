from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.admin.routes import router as admin_router
from backend.body_limit import BodyLimitMiddleware
from backend.security_headers import SecurityHeadersMiddleware
from backend.errors import ErrorBoundaryMiddleware, install_error_handlers
from backend.auth.routes import router as auth_router
from backend.chat.routes import router as chat_router
from backend.feedback.routes import router as feedback_router
from backend.payments.routes import router as donations_router
from backend.config import settings
from backend.models import HealthResponse, RootResponse

API_PREFIX = "/api/v1"

TAGS_METADATA = [
    {"name": "chat", "description": "Conversa com o assistente (RAG + LLM). `/send` funciona para visitante e logado."},
    {"name": "auth", "description": "Operações de um usuário já autenticado pelo Supabase Auth (perfil, avatar, feedback)."},
    {"name": "admin", "description": "Rotas restritas a administradores (`is_admin` no perfil)."},
    {"name": "feedback", "description": "Feedback do app (bug, sugestão, comentário). Visitante e logado podem enviar."},
    {"name": "donations", "description": "Doações via Pix (Mercado Pago). Visitante e logado podem doar."},
]

app = FastAPI(
    title="ValleyBot API",
    description=(
        "API do assistente de Stardew Valley (RAG + LLM).\n\n"
        f"Todos os endpoints de negócio ficam sob `{API_PREFIX}`. "
        "`/` e `/health` ficam na raiz, sem versão, para health checks.\n\n"
        "Autenticação: o front faz login no Supabase e envia o access token em "
        "`Authorization: Bearer <token>`."
    ),
    version="1.0.0",
    debug=settings.DEBUG,
    openapi_tags=TAGS_METADATA,
    contact={"name": "ValleyBot", "url": "https://github.com/boscopk/ValleyBot"},
    license_info={"name": "MIT", "url": "https://opensource.org/licenses/MIT"},
)

install_error_handlers(app)

# Antes do CORS = fica por dentro dele (o último add_middleware é o mais externo):
# assim 413 e 500 também saem com os headers de CORS e o front consegue ler.
app.add_middleware(ErrorBoundaryMiddleware)
app.add_middleware(BodyLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

if settings.CORS_ENABLED:
    # Origens explícitas (nunca "*" junto de allow_credentials — o browser rejeita).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS or ["http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

api_v1 = APIRouter(prefix=API_PREFIX)
api_v1.include_router(auth_router)
api_v1.include_router(chat_router)
api_v1.include_router(admin_router)
api_v1.include_router(donations_router)
api_v1.include_router(feedback_router)
app.include_router(api_v1)


@app.get("/", response_model=RootResponse, tags=["infra"], summary="Ping da API")
async def root():
    return {"message": "ValleyBot API está funcionando!", "version": app.version, "docs": "/docs"}


@app.get("/health", response_model=HealthResponse, tags=["infra"], summary="Health check")
async def health_check():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="0.0.0.0", port=5000, reload=settings.DEBUG)
