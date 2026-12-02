# 🌾 ValleyBot

![tests](https://github.com/boscopk/ValleyBot/actions/workflows/tests.yml/badge.svg)
![frontend](https://github.com/boscopk/ValleyBot/actions/workflows/frontend.yml/badge.svg)
![license](https://img.shields.io/badge/license-MIT-green)

Assistente de **Stardew Valley** em português — um chat estilo ChatGPT, com login e
histórico de conversas, que responde qualquer dúvida sobre o jogo usando RAG (busca
numa base de conhecimento + LLM): presentes dos moradores, cultivos por estação,
festivais, pesca, mineração, e por aí vai.

Projeto open source, gratuito, mantido por doações voluntárias.

## Sobre o projeto

Esse projeto nasceu com dois objetivos, igualmente genuínos:

1. **Ajudar a comunidade brasileira de Stardew Valley.** A wiki e o fórum em português
   têm a informação, mas espalhada e nem sempre fácil de achar na hora da dúvida. O
   ValleyBot busca nesse conteúdo e responde direto, na língua e no tom de um morador
   de Pelican Town.
2. **Estudo prático de desenvolvimento assistido por agentes de IA.** Praticamente todo
   o código deste repositório — API, pipeline de RAG, autenticação, hardening de
   segurança, integração entre front e back — foi construído em conversas com o
   **Claude Code**, como exercício real de orquestrar agentes de código numa aplicação
   de ponta a ponta (não um toy project). Issues, decisões de arquitetura e até os
   erros de produção fazem parte de propósito dessa documentação viva.

Se você chegou aqui querendo só jogar com o bot, é só abrir o app. Se chegou querendo
ver como um projeto assim fica usando Claude Code no dia a dia, o histórico de commits
e o `SECURITY.md` contam bastante dessa história.

## Como funciona

```
front (React)
      │
      ▼
pergunta do usuário ──► POST /api/v1/chat/send
      │
      ▼
embedding local (sentence-transformers)  ──►  busca vetorial (Pinecone)
      │                                              │
      │                          trechos relevantes da wiki / fórum PT
      ▼                                              │
   prompt (persona + contexto RAG + histórico)  ◄────┘
      │
      ▼
  LLM (Gemini / Groq / OpenAI / Anthropic — fallback automático entre provedores)
      │
      ▼
  resposta em PT-BR ──► salva no Supabase (se logado) ──► front
```

## Estrutura (monorepo)

| Caminho | O quê |
|---|---|
| [`backend/`](backend) | API FastAPI — RAG, chat, auth, admin ([referência da API](docs/API.md)) |
| [`frontend/`](frontend) | App web React/Vite consumido pela API ([detalhes](frontend/README.md)) |
| `tests/` | Suite pytest do backend (rotas, rate limit, LLM) — tudo mockado, nada toca em rede |
| `docs/` | `API.md` + snapshot do OpenAPI do backend |
| `parked/` | Código congelado: mod de jogo antigo (C#/SMAPI) e scripts de ingestão anteriores |
| `SECURITY.md` | Como reportar vulnerabilidade + modelo de confiança/autorização do backend |

## Stack

**Backend:** FastAPI · Supabase (Auth, Postgres, Storage) · Pinecone (vetores) ·
`sentence-transformers` (embeddings locais, sem custo de API) · LLM configurável
(Gemini / Groq / OpenAI / Anthropic, com fallback automático entre provedores)

**Frontend:** Vite 5 + React 18 + TypeScript · shadcn/ui (Radix) + Tailwind CSS ·
TanStack Query · `@supabase/supabase-js`

## Rodando localmente

### Backend

```bash
python -m venv .venv && . .venv/Scripts/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # e preencha as chaves
uvicorn backend.main:app --reload --port 5000
```

Docs interativas: http://localhost:5000/docs · referência completa em
[`docs/API.md`](docs/API.md).

### Frontend

```bash
cd frontend
npm install
cp .env.example .env        # e preencha (URL do back, chaves do Supabase)
npm run dev                 # http://localhost:5173
```

Detalhes em [`frontend/README.md`](frontend/README.md).

## Testes

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest
```

Nenhum teste toca em rede — Supabase, LLM e RAG são mockados. CI roda em cada push
(`.github/workflows/tests.yml` pro backend, `frontend.yml` pro front).

## Ingestão da base de conhecimento

Enumera **todas** as páginas de conteúdo da [Stardew Valley Wiki PT](https://pt.stardewvalleywiki.com)
pela MediaWiki API, faz *wipe* total do índice Pinecone e reconstrói do zero.

```bash
python -m backend.ingest                       # rebuild completo (pede confirmação do wipe)
python -m backend.ingest --dry-run --limit 30  # baixa/limpa/chunka 30 páginas pra revisar
python -m backend.ingest --help                # todas as opções
```

> Fórum oficial e fallback da wiki EN ainda não entram nesta etapa.

## Segurança

Reportar vulnerabilidade, rate limiting e o modelo de confiança do backend (por que o
client do Supabase usa `service_role` e onde a autorização de verdade acontece) estão
documentados em [`SECURITY.md`](SECURITY.md).

## Apoiando o projeto

O ValleyBot é e continuará gratuito. Quem quiser ajudar a manter a base de
conhecimento e as chamadas de LLM no ar pode doar via Pix direto pelo app
(tela de perfil → Apoiar o projeto).

## Licença

Código: [MIT](LICENSE).
O conteúdo da base de conhecimento vem da Stardew Valley Wiki, sob
[CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/) — as respostas
do bot citam a página de origem.
