from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import os
from auth.routes import router as auth_router
from chat.routes import router as chat_router

# Carregar variáveis de ambiente
load_dotenv()

_token = (os.getenv("MOD_API_TOKEN") or "")
print(f"[BOOT] MOD_API_TOKEN carregado? {'SIM' if _token else 'NAO'} (len={len(_token)})")

# Configurações
DEBUG = os.getenv("DEBUG", "False").lower() in ("true", "1", "t")
CORS_ENABLED = os.getenv("CORS_ENABLED", "True").lower() in ("true", "1", "t")

# Inicializar aplicação FastAPI
app = FastAPI(
    title="ValleyBot API",
    description="API para o assistente de Stardew Valley",
    version="1.0.0",
    debug=DEBUG
)

# Configurar CORS
if CORS_ENABLED:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# Incluir rotas
app.include_router(auth_router)
app.include_router(chat_router)

# Rota raiz
@app.get("/")
async def root():
    return {
        "message": "ValleyBot API está funcionando!",
        "version": "1.0.0",
        "docs": "/docs"
    }

# Rota de verificação de saúde
@app.get("/health")
async def health_check():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=5000, reload=DEBUG)
