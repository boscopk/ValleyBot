# Segurança

## Reportando uma vulnerabilidade

Se você encontrar uma vulnerabilidade de segurança neste projeto, **não abra uma
issue pública**. Em vez disso, use a aba **Security → Report a vulnerability**
deste repositório no GitHub (GitHub Security Advisories), que cria uma conversa
privada entre você e o mantenedor até o problema ser corrigido.

## Modelo de confiança / autorização

Este backend usa a **service_role key** do Supabase no client (`backend/db/supabase.py`),
de propósito. Isso significa que **toda chamada ao banco ignora Row Level
Security (RLS)** — as policies de RLS que existem nas migrations (`backend/db/migrations/`)
são só defesa em profundidade, não a barreira real de autorização.

**A autorização de verdade acontece em código**, em duas camadas:

1. O JWT do Supabase é validado em `backend/auth/security.py` (localmente via
   `SUPABASE_JWT_SECRET`, ou remotamente contra a API do Supabase) — disso sai
   um `user_id` confiável, nunca aceito vindo do corpo da requisição.
2. Toda rota que lê/escreve um recurso de um usuário específico (chat,
   mensagem, perfil) escopa a query por esse `user_id` verificado, e rotas que
   dependem de um `chat_id`/recurso de terceiro fazem uma checagem explícita de
   dono antes de agir (ver `_assert_owns_chat` em `backend/chat/routes.py`).

**Se você for contribuir com uma rota nova que lê ou escreve dado de usuário:**
não existe rede de segurança do banco pegando um erro de escopo — um `.eq("user_id", ...)`
esquecido ou um `chat_id`/`feedback_id` aceito sem checar dono vira acesso
indevido direto, não um erro de permissão do Postgres. Siga o padrão já
existente (checar dono antes de qualquer leitura/escrita, nunca confiar em um
id de recurso vindo do client sem validar contra o usuário autenticado) e, se
possível, peça revisão antes de mergear.

## Rate limiting

`/api/v1/chat/send` tem limite tanto para visitante (`GUEST_RATE_LIMIT`, por
IP) quanto para usuário logado (`AUTH_RATE_LIMIT`, por `user_id`) — ver
`backend/rate_limit.py`. Isso existe porque cada mensagem custa uma chamada de
LLM de verdade; sem limite para logado, criar uma conta grátis seria uma forma
trivial de estourar custo/cota das chaves de API configuradas.

## Segredos

Nunca commite `.env` (já está no `.gitignore`). Se uma chave de API for
exposta por engano em qualquer lugar (commit, log, issue), trate-a como
comprometida e revogue/rotacione na origem (Supabase, Google AI Studio, Groq,
OpenAI, Anthropic, Pinecone) — não é suficiente só removê-la do arquivo.
