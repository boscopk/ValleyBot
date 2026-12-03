# ValleyBot API — referência

API HTTP do assistente de Stardew Valley (RAG + LLM). Este documento é o resumo
para quem consome a API (ex.: o front-end). A referência viva e interativa está em:

- **Swagger UI:** `GET /docs`
- **ReDoc:** `GET /redoc`
- **Schema OpenAPI:** `GET /openapi.json` (snapshot versionado em [`docs/openapi.json`](openapi.json))

## Base

| | |
|---|---|
| Base URL (dev) | `http://localhost:5000` |
| Prefixo de versão | **`/api/v1`** — todos os endpoints de negócio |
| Fora da versão | `GET /` (ping) e `GET /health` — para health check / probes |
| Formato | JSON em tudo, exceto `POST /api/v1/auth/avatar` (multipart). Corpo máx. 1 MB (6 MB no avatar) → `413` |

## Autenticação

O login (email/senha, OAuth) acontece no **front, direto com o Supabase Auth**.
O front recebe o *access token* (JWT) e o envia em toda chamada autenticada:

```
Authorization: Bearer <supabase access token>
```

O backend só **verifica** o token e carrega o perfil de `public.profiles`.
Sem header válido, rotas protegidas respondem `401`. Rotas de admin exigem, além
do login, `is_admin = true` no perfil (senão `403`).

## Erros

Formato padrão do FastAPI:

```json
{ "detail": "mensagem legível" }
```

Erros de validação de corpo vêm como `422` com `detail` sendo uma lista de campos.
O rate limit de visitante responde `429` com header `Retry-After: <segundos>`.

## Endpoints

### Infra (sem versão)

| Método | Caminho | Auth | Descrição |
|---|---|---|---|
| GET | `/` | — | Ping; devolve `{message, version, docs}` |
| GET | `/health` | — | `{ "status": "ok" }` |

### Chat — `/api/v1/chat`

| Método | Caminho | Auth | Corpo | Resposta |
|---|---|---|---|---|
| POST | `/send` | opcional | `ChatSendRequest` | `ChatSendResponse` |
| POST | `/import` | obrigatória | `ChatImportRequest` | 201 `ChatImportResponse` |
| GET | `/history` | obrigatória | — | `ChatHistory[]` |
| GET | `/messages/{chat_id}` | obrigatória | — | `Message[]` |
| DELETE | `/history/{chat_id}` | obrigatória | — | `{ message }` |
| POST | `/ingame` | header `X-Game-Token` | `{ message, player? }` | `ChatSendResponse` |

**`POST /api/v1/chat/send`** — o endpoint principal.

- **Visitante** (sem `Authorization`): resposta efêmera, nada é salvo. Sujeito a
  rate limit por IP (`GUEST_RATE_LIMIT`, padrão `20/hour`). O front pode enviar
  `history` (`[{role, content}]`) para dar contexto.
- **Logado**: cria um chat novo (ou usa `chat_id`), salva as mensagens e as
  estatísticas; o histórico vem do banco.

```jsonc
// request
{ "message": "Quais os melhores presentes pra Abigail?", "chat_id": null, "history": null }
// response
{ "response": "A Abigail adora Ametista, ...", "chat_id": "…uuid…", "guest": false }
```

**`POST /api/v1/chat/import`** — salva na conta a conversa feita como visitante.
O front guarda a conversa do visitante no navegador e chama isto logo depois do
login/cadastro; vira um chat novo no histórico (título gerado pelo LLM a partir
da 1ª troca). `messages`: 2 a 40 itens `{role: "user"|"assistant", content}`
(até 2000 caracteres cada), com ao menos uma pergunta e uma resposta (senão
`400`). Rate limit por usuário (`CHAT_IMPORT_RATE_LIMIT`, padrão `10/hour`).
**Idempotente por `import_id`** (uuid gerado pelo front por conversa): repetir
com o mesmo id devolve o chat já criado, nunca duplica — índice único
`(user_id, import_id)` em `chat_history` (migration `0007_chat_import_id.sql`).

```jsonc
// request
{ "import_id": "…uuid…", "messages": [{ "role": "user", "content": "..." }, { "role": "assistant", "content": "..." }] }
// response (201)
{ "chat_id": "…uuid…", "title": "Presentes favoritos da Abigail" }
```

### Conta do usuário — `/api/v1/auth` (todas exigem `Authorization`)

| Método | Caminho | Corpo | Resposta |
|---|---|---|---|
| GET | `/me` | — | `MeResponse` |
| PUT | `/profile` | `UserProfileUpdate` (`username` 3–20, `bio` ≤ 280, `avatar_url` só do Storage/Google) | perfil atualizado |
| POST | `/avatar` | multipart `file` (PNG/JPEG/WEBP/GIF, ≤ 5 MB; tipo conferido pelo conteúdo) | `{ avatar_url }` |

### Feedback — `/api/v1/feedback` (visitante ou logado)

| Método | Caminho | Auth | Corpo | Resposta |
|---|---|---|---|---|
| POST | `/api/v1/feedback` | opcional | `FeedbackCreate` (`type`: bug/feature/general, `content` 10–1000, `title?` ≤80) | `Feedback` (201) |

Sem `Authorization` o feedback fica sem autor (`user_id` nulo) e o rate limit
(`FEEDBACK_RATE_LIMIT`, padrão `5/hour`) é por IP; logado, por conta.

### Doações — `/api/v1/donations` (Pix via API de Orders do Mercado Pago, visitante ou logado)

| Método | Caminho | Auth | Corpo | Resposta |
|---|---|---|---|---|
| POST | `/pix` | opcional | `{ amount, email? }` | `DonationPixResponse` (201) |
| GET | `/{donation_id}` | — | — | `DonationStatusResponse` |
| POST | `/webhook` | assinatura do MP | notificação do MP | `{ ok: true }` |

- **`POST /pix`**: cria a doação como `pending` e uma order Pix no Mercado Pago.
  Devolve `qr_code` (copia-e-cola), `qr_code_base64` (PNG) e `expires_at`.
  Visitante precisa mandar `email` (exigência do MP no Pix; não é armazenado);
  logado usa o e-mail da conta. Valor entre `DONATION_MIN_AMOUNT` e
  `DONATION_MAX_AMOUNT`; rate limit por IP (`DONATION_RATE_LIMIT`). `503` se o
  `MERCADOPAGO_ACCESS_TOKEN` não estiver configurado.
- **`GET /{donation_id}`**: o front consulta a cada poucos segundos. Enquanto
  estiver `pending`, o backend confere a order direto no MP, então funciona
  mesmo sem webhook (dev local). Status: `pending` | `completed` | `failed` | `refunded`.
- **`POST /webhook`**: chamado pelo MP (configurar no painel com o evento
  "Order"; na API de Orders a URL não vai na criação). Com
  `MERCADOPAGO_WEBHOOK_SECRET`, valida o header `x-signature` (HMAC-SHA256). Em
  qualquer caso o status só muda depois de reconsultar a order na API do MP e
  conferir `external_reference` e valor pago; o corpo da notificação nunca decide nada.

### Admin — `/api/v1/admin` (exige `Authorization` + `is_admin`)

| Método | Caminho | Query | Resposta |
|---|---|---|---|
| GET | `/users` | `skip`, `limit` | `UserProfile[]` |
| GET | `/stats` | — | `SystemStats` |
| GET | `/donations` | `skip`, `limit` | `Donation[]` |
| GET | `/feedback` | `status?`, `skip`, `limit` | `Feedback[]` |
| PUT | `/feedback/{feedback_id}` | `status` | `{ status, feedback_id }` |
| GET | `/metrics/usage` | `days` (1–180, padrão 30) | `UsageMetrics`: série diária de perguntas (visitante/logado), novos usuários, doações pagas |
| GET | `/metrics/ai` | `days` (1–90, padrão 7) | `AIHealthMetrics`: provedor que respondeu, fallback, erros, latência média/p95, sem contexto, bloqueios de rate limit |
| GET | `/metrics/donations` | — | `DonationMetrics`: Pix gerados vs pagos, ticket médio, visitante/logado, por mês |
| GET | `/metrics/gaps` | `days`, `limit` | `KnowledgeGap[]`: perguntas em que a busca não achou trecho relevante |

As métricas vêm da tabela `usage_events` (migration 0006), gravada em segundo
plano a cada pergunta do chat e a cada bloqueio de rate limit. Não guarda IP; o
texto da pergunta só é guardado quando é lacuna (score abaixo de `RAG_GAP_SCORE`).
Dias agrupados no horário de Brasília.

## Schemas

Os schemas completos (campos, tipos, exemplos) estão em `GET /openapi.json` /
`components.schemas`. Os principais: `ChatSendRequest`, `ChatSendResponse`,
`ChatImportRequest`, `ChatImportResponse`,
`MeResponse`, `UserProfile`, `UserProfileUpdate`, `ChatHistory`, `Message`,
`Feedback`, `Donation`, `DonationPixRequest`, `DonationPixResponse`,
`DonationStatusResponse`, `SystemStats`.

## Regenerar o snapshot

```bash
python -c "import json, backend.main; open('docs/openapi.json','w',encoding='utf-8').write(json.dumps(backend.main.app.openapi(), ensure_ascii=False, indent=2) + '\n')"
```
