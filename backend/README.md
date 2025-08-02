# ValleyBot API 🌾

## Visão Geral

A ValleyBot API é uma API REST moderna construída com FastAPI que fornece funcionalidades completas para interagir com o assistente de Stardew Valley. A API utiliza RAG (Retrieval-Augmented Generation) para fornecer respostas precisas e contextualizadas sobre o jogo.

## Migração do Flask para FastAPI

Este projeto foi migrado do Flask para FastAPI para aproveitar as seguintes vantagens:

- **Performance superior**: FastAPI é uma das frameworks web mais rápidas para Python
- **Documentação automática**: Swagger/OpenAPI integrado
- **Validação automática**: Usando Pydantic para validação de dados
- **Suporte nativo a async/await**: Melhor performance para operações I/O
- **Type hints**: Melhor experiência de desenvolvimento

## Estrutura do Projeto

```
backend/
├── auth/                   # Módulo de autenticação
│   ├── routes.py          # Rotas de autenticação
│   └── security.py        # Funções de segurança
├── chat/                  # Módulo de chat
│   ├── routes.py          # Rotas de chat
│   └── pipeline.py        # Pipeline de processamento
├── db/                    # Módulo de banco de dados
│   ├── neon.py            # Conexão com Neon DB
│   └── supabase.py        # Conexão com Supabase (legado)
├── rag/                   # Módulo RAG (novo)
│   ├── embeddings.py      # Gerenciamento de embeddings
│   └── history.py         # Gerenciamento de histórico
├── system/                # Módulo de sistema (novo)
│   └── routes.py          # Rotas de sistema
├── main.py                # Aplicação principal FastAPI
├── models.py              # Modelos Pydantic
└── requirements.txt       # Dependências
```

## Funcionalidades

### 🔐 Autenticação
- Registro de usuários
- Login com email/senha
- Autenticação OAuth
- Gerenciamento de perfis
- Tokens JWT

### 💬 Chat
- Conversas com o assistente
- Histórico de conversas
- Gerenciamento de chats
- Pipeline RAG integrado

### 📊 Sistema
- Status do sistema
- Estatísticas de embeddings
- Estatísticas de histórico
- Monitoramento de saúde

## Tecnologias Utilizadas

- **FastAPI**: Framework web moderno
- **Pydantic**: Validação de dados
- **Neon DB**: Banco de dados PostgreSQL serverless
- **FAISS**: Busca vetorial
- **OpenAI**: Geração de respostas
- **Sentence Transformers**: Embeddings
- **Uvicorn**: Servidor ASGI

## Instalação e Execução

1. **Instalar dependências**:
```bash
pip install -r requirements.txt
```

2. **Configurar variáveis de ambiente**:
```bash
cp .env.example .env
# Editar .env com suas configurações
```

3. **Executar a aplicação**:
```bash
# Desenvolvimento
uvicorn main:app --reload --host 0.0.0.0 --port 5000

# Produção
uvicorn main:app --host 0.0.0.0 --port 5000
```

## Documentação da API

A documentação interativa da API está disponível em:

- **Swagger UI**: `http://localhost:5000/docs`
- **ReDoc**: `http://localhost:5000/redoc`

## Endpoints Principais

### Informações
- `GET /` - Informações da API
- `GET /health` - Verificação de saúde

### Autenticação
- `POST /auth/register` - Registro de usuário
- `POST /auth/login` - Login
- `GET /auth/profile` - Perfil do usuário

### Chat
- `POST /chat/send` - Enviar mensagem
- `GET /chat/history` - Histórico de conversas
- `GET /chat/chats` - Lista de chats

### Sistema
- `GET /system/status` - Status do sistema
- `GET /system/embeddings/stats` - Estatísticas de embeddings
- `GET /system/history/stats` - Estatísticas de histórico

## Modelos de Dados

A API utiliza modelos Pydantic para validação e documentação automática:

- **ChatRequest**: Requisições de chat
- **ChatResponse**: Respostas de chat
- **HistoryResponse**: Resposta do histórico
- **SystemStatus**: Status do sistema
- **UserProfile**: Perfil do usuário

## Configuração

### Variáveis de Ambiente

```env
# Neon DB
NEON_DATABASE_URL=your_neon_database_url

# OpenAI
OPENAI_API_KEY=your_openai_key

# JWT
SECRET_KEY=your_secret_key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Debug
DEBUG=true
```

## Migração de Dados

### Migração do Supabase para Neon DB

Se você tem dados no Supabase e quer migrar para Neon DB:

1. **Preparar o ambiente**:
```bash
# Configurar a variável de ambiente do Neon DB
export NEON_DATABASE_URL="postgresql://user:password@host/database"
```

2. **Inicializar as tabelas**:
```bash
cd backend
python scripts/migrate_to_neon.py --init-only
```

3. **Importar backup do Supabase**:
```bash
# Se você tem um arquivo .gz de backup
python scripts/migrate_to_neon.py --backup-file backup.sql.gz

# Ou arquivo SQL normal
python scripts/migrate_to_neon.py --backup-file backup.sql
```

4. **Verificar a migração**:
```bash
python scripts/migrate_to_neon.py --verify
```

### Migração do Flask

Se você está migrando do Flask, certifique-se de:

1. Atualizar as URLs dos endpoints no frontend
2. Verificar a compatibilidade dos modelos de dados
3. Testar todas as funcionalidades
4. Atualizar a documentação

## Contribuição

1. Fork o projeto
2. Crie uma branch para sua feature
3. Commit suas mudanças
4. Push para a branch
5. Abra um Pull Request

## Licença

Este projeto está licenciado sob a MIT License.
