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
| `backend/main.py` | entrypoint FastAPI |
| `backend/chat/` | rotas de chat + pipeline de RAG |
| `backend/auth/` | autenticação (Supabase Auth) |
| `backend/db/` | clientes Pinecone e Supabase |
| `backend/ingest/` | ingestão da wiki PT → Pinecone (`python -m backend.ingest`) |
| `parked/` | código congelado (mod de jogo + scripts de ingestão antigos) |

## Licença

Código: MIT (ver `LICENSE`).
O conteúdo da base de conhecimento vem da Stardew Valley Wiki, sob
[CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/) — as respostas
do bot citam a página de origem.
