from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import os
from auth.routes import router as auth_router
from chat.routes import router as chat_router
from system.routes import router as system_router
from models import APIInfo, HealthCheck

# Carregar variáveis de ambiente
load_dotenv()

# Configurações
DEBUG = os.getenv("DEBUG", "False").lower() in ("true", "1", "t")
CORS_ENABLED = os.getenv("CORS_ENABLED", "True").lower() in ("true", "1", "t")

# Inicializar aplicação FastAPI
app = FastAPI(
    title="ValleyBot API",
    description="""
    ## API para o assistente de Stardew Valley 🌾
    
    Esta API fornece funcionalidades completas para interagir com o ValleyBot, 
    um assistente especializado em Stardew Valley que utiliza RAG (Retrieval-Augmented Generation) 
    para fornecer respostas precisas e contextualizadas sobre o jogo.
    
    ### Funcionalidades principais:
    
    * **🔐 Autenticação**: Sistema completo de registro, login e gerenciamento de usuários
    * **💬 Chat**: Conversas inteligentes com o assistente usando IA e busca vetorial
    * **📊 Sistema**: Monitoramento e estatísticas do sistema RAG
    * **📝 Histórico**: Gerenciamento de conversas e contexto
    
    ### Tecnologias utilizadas:
    
    * **FastAPI**: Framework web moderno e rápido
    * **RAG**: Retrieval-Augmented Generation para respostas contextualizadas
    * **FAISS**: Busca vetorial eficiente
    * **OpenAI**: Geração de respostas inteligentes
    * **Neon DB**: Banco de dados PostgreSQL serverless
    
    ### Como usar:
    
    1. **Registre-se** ou faça **login** usando os endpoints de autenticação
    2. **Envie mensagens** para o assistente usando `/chat/send`
    3. **Consulte o histórico** de conversas em `/chat/history`
    4. **Monitore o sistema** usando os endpoints em `/system`
    """,
    version="2.0.0",
    debug=DEBUG,
    contact={
        "name": "ValleyBot Team",
        "email": "contato@valleybot.com",
    },
    license_info={
        "name": "MIT License",
        "url": "https://opensource.org/licenses/MIT",
    },
    servers=[
        {
            "url": "http://localhost:5000",
            "description": "Servidor de desenvolvimento"
        },
        {
            "url": "https://api.valleybot.com",
            "description": "Servidor de produção"
        }
    ]
)

# Configurar CORS
if CORS_ENABLED:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Em produção, especifique os domínios permitidos
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# Incluir rotas
app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(system_router)

# Rota raiz
@app.get(
    "/",
    summary="Informações da API",
    description="Retorna informações básicas sobre a ValleyBot API",
    response_description="Informações da API incluindo versão e links úteis",
    response_model=APIInfo,
    tags=["info"]
)
async def root():
    """
    ## Bem-vindo à ValleyBot API! 🌾
    
    Esta é a API principal do ValleyBot, seu assistente especializado em Stardew Valley.
    
    ### Links úteis:
    - **Documentação interativa**: `/docs`
    - **Documentação alternativa**: `/redoc`
    - **Status do sistema**: `/system/status`
    """
    return {
        "message": "ValleyBot API está funcionando!",
        "version": "2.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
        "system_status": "/system/status",
        "description": "API para o assistente de Stardew Valley"
    }

# Rota de verificação de saúde
@app.get(
    "/health",
    summary="Verificação de saúde",
    description="Endpoint para verificar se a API está funcionando corretamente",
    response_description="Status de saúde da API",
    response_model=HealthCheck,
    tags=["info"]
)
async def health_check():
    """
    ## Verificação de saúde da API
    
    Este endpoint é usado para monitoramento e verificação de que a API está respondendo corretamente.
    Útil para sistemas de monitoramento, load balancers e health checks.
    """
    return {
        "status": "ok",
        "message": "API funcionando normalmente",
        "timestamp": "2024-01-01T00:00:00Z"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=5000, reload=DEBUG)
