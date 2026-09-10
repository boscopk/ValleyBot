# ValleyBot

Assistente de **Stardew Valley** em português — um chat estilo ChatGPT, com login e
histórico de conversas, que responde qualquer dúvida sobre o jogo usando RAG
(busca numa base de conhecimento + LLM).

Projeto **open source**, público, mantido por doações.

> Este repositório é **só o backend** (API HTTP). O front-end web é um projeto separado
> que consome esta API. O mod de jogo antigo foi congelado em [`parked/`](parked/).

## Como funciona

```
pergunta do usuário
      │
      ▼
embedding local (sentence-transformers)  ──►  busca vetorial (Pinecone)
      │                                              │
      │                          trechos relevantes da wiki / fórum PT
      ▼                                              │
   prompt (persona + contexto RAG + histórico)  ◄────┘
      │
      ▼
     LLM  ──►  resposta em PT-BR
```

- **API:** FastAPI (`backend/main.py`)
- **Base de conhecimento:** Pinecone (vetores dos textos da [Stardew Valley Wiki](https://pt.stardewvalleywiki.com) + fórum oficial)
- **Embeddings:** `sentence-transformers`, rodando localmente (sem custo de API)
- **Dados de usuário:** Supabase (auth, histórico de chats, mensagens, estatísticas)
- **LLM:** configurável por env (ver `.env.example`)

## Rodando localmente

```bash
python -m venv .venv && . .venv/Scripts/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # e preencha as chaves
uvicorn backend.main:app --reload --port 5000
```

Docs interativas da API: http://localhost:5000/docs

## API

Todos os endpoints de negócio ficam sob **`/api/v1`** (`/api/v1/chat/send`,
`/api/v1/auth/me`, …). `GET /` e `GET /health` ficam na raiz, sem versão.

Referência: [`docs/API.md`](docs/API.md) · schema em [`docs/openapi.json`](docs/openapi.json)
(regenerar: `python -c "import json,backend.main;open('docs/openapi.json','w',encoding='utf-8').write(json.dumps(backend.main.app.openapi(),ensure_ascii=False,indent=2)+'\n')"`).

## Testes

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest
```

Nenhum teste toca em rede — Supabase, LLM e RAG são mockados. CI roda em cada push
(`.github/workflows/tests.yml`).

## Ingestão da base de conhecimento

Enumera **todas** as páginas de conteúdo da [Stardew Valley Wiki PT](https://pt.stardewvalleywiki.com)
pela MediaWiki API, faz *wipe* total do índice Pinecone e reconstrói do zero.

```bash
python -m backend.ingest                       # rebuild completo (pede confirmação do wipe)
python -m backend.ingest --dry-run --limit 30  # baixa/limpa/chunka 30 páginas em backend/data/ingest_preview/ pra revisar
python -m backend.ingest --help                # todas as opções
```

> Fórum oficial e fallback da wiki EN ainda não entram nesta etapa.

## Estrutura

| Caminho | O quê |
|---|---|
| `backend/main.py` | entrypoint FastAPI; monta tudo sob `/api/v1` |
| `backend/chat/` | rotas de chat + pipeline de RAG |
| `backend/auth/` | autenticação (Supabase Auth) |
| `backend/db/` | clientes Pinecone e Supabase |
| `backend/ingest/` | ingestão da wiki PT → Pinecone (`python -m backend.ingest`) |
| `tests/` | suite pytest (rotas + rate limit), tudo mockado |
| `docs/` | `API.md` + snapshot `openapi.json` |
| `parked/` | código congelado (mod de jogo + scripts de ingestão antigos) |

## Licença

Código: MIT (ver `LICENSE`).
O conteúdo da base de conhecimento vem da Stardew Valley Wiki, sob
[CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/) — as respostas
do bot citam a página de origem.
