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

### RLS: a chave pública não acessa nenhuma tabela

A chave publicável do Supabase vai no JS do front — é pública por natureza, e
qualquer pessoa pode chamar a API REST do Supabase direto com ela. Por isso
**toda tabela em `public` tem RLS ligada e nenhuma policy**
(`0008_rls_lockdown.sql`): a chave pública não lê nem escreve nada. O front só
usa o Supabase pra autenticação; dados passam sempre pelo backend.

Na auditoria de dez/2026 as tabelas legadas (`chat_history`, `messages`,
`feedback`, `user_logs`, `user_stats`, `users`) estavam sem RLS e `profiles`
tinha leitura pública (com e-mail) — tudo legível sem login. **Toda tabela nova
precisa de `enable row level security` na própria migration que a cria**, e a
conferência é:

```sql
select tablename from pg_tables where schemaname = 'public' and not rowsecurity;
-- tem que voltar vazio
```

## Entrada do usuário

- Corpo das requisições: máx. 1 MB (6 MB no upload de avatar), recusado com
  `413` antes de ser lido inteiro (`backend/body_limit.py`).
- Avatar: o tipo e a extensão saem dos bytes do arquivo (PNG/JPEG/WEBP/GIF),
  nunca do `content_type` ou do nome enviados pelo cliente; até 5 MB, lido
  com teto (`backend/auth/avatar.py`).
- Perfil: `username` 3–20, `bio` ≤ 280, `avatar_url` só https do nosso Storage
  ou do Google (outra URL viraria um pixel que vaza o IP de quem vê o perfil).
- Chat: `history`/`messages` com schema estrito (role user/assistant, ≤ 2000
  caracteres) — contra prompt injection.

## Front (Vercel)

`frontend/vercel.json` manda CSP (só scripts do próprio domínio; conexões só
pro backend e o Supabase), `X-Frame-Options: DENY`, `nosniff`, HSTS,
`Referrer-Policy` e `Permissions-Policy`. **Domínio externo novo** (API, CDN,
imagem) precisa entrar na CSP, senão o navegador bloqueia.

Vulnerabilidades conhecidas aceitas (dez/2026): `react-router` 6.x e `zod` 3.x
têm avisos no `npm audit` corrigidos só nas versões maiores (v7/v4). Não se
aplicam ao uso daqui — sem SSR/data router, navegação só pra rotas internas, e
o resto (ReDoS, memória) roda no navegador da própria pessoa.

## Rate limiting

`/api/v1/chat/send` tem limite tanto para visitante (`GUEST_RATE_LIMIT`, por
IP) quanto para usuário logado (`AUTH_RATE_LIMIT`, por `user_id`) — ver
`backend/rate_limit.py`. Isso existe porque cada mensagem custa uma chamada de
LLM de verdade; sem limite para logado, criar uma conta grátis seria uma forma
trivial de estourar custo/cota das chaves de API configuradas.

Outros limites: feedback (`FEEDBACK_RATE_LIMIT`), Pix (`DONATION_RATE_LIMIT`),
importação de conversa (`CHAT_IMPORT_RATE_LIMIT`) e troca de avatar
(`AVATAR_RATE_LIMIT`). Os contadores ficam em memória: zeram quando o serviço
reinicia (no plano free do Render, ao "dormir"). Como segunda barreira, mantenha
**limite de gasto configurado no painel de cada provedor de LLM**.

## Segredos

Nunca commite `.env` (já está no `.gitignore`). Se uma chave de API for
exposta por engano em qualquer lugar (commit, log, issue), trate-a como
comprometida e revogue/rotacione na origem (Supabase, Google AI Studio, Groq,
OpenAI, Anthropic, Pinecone) — não é suficiente só removê-la do arquivo.
