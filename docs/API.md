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

Todo erro sai no mesmo formato (`backend/errors.py`):

```jsonc
{
  "detail": "Mensagem em PT-BR, pronta pra mostrar ao usuário",
  "code": "llm_unavailable",   // estável: o front decide o que fazer por ele
  "retryable": true,           // tentar de novo pode dar certo?
  "error_id": "A1B2C3D4"       // só em erro inesperado (500): o log tem o traceback com o mesmo id
}
```

| Status | `code` | `retryable` | Quando |
|---|---|---|---|
| 400 | `invalid_input` | não | entrada inválida detectada pela rota |
| 401 / 403 / 404 | `unauthorized` / `forbidden` / `not_found` | não | |
| 404 | `message_not_found` | não | `/chat/edit`: a pergunta não existe (mais) nesta conversa |
| 409 | `cancelled` | não | a pessoa clicou em Parar (`/chat/cancel`) |
| 413 | `too_large` | não | corpo acima do limite |
| 422 | `invalid_input` | não | validação; `detail` é a 1ª mensagem em PT-BR ("Mensagem: pode ter no máximo 2000 caracteres") e `errors` traz a lista `[{field, message}]` |
| 429 | `rate_limited` | sim | rate limit; header `Retry-After: <segundos>` |
| 500 | `internal` | sim | exceção não tratada; vem com `error_id` |
| 502 | `upstream_error` | sim | serviço externo (Mercado Pago) falhou |
| 503 | `llm_unavailable` | sim | os dois provedores de IA falharam ou estouraram `LLM_TIMEOUT_SECONDS` (padrão 25s cada) |
| 503 | `db_unavailable` | sim | Supabase não respondeu |

Erros sempre saem com os headers de CORS (o `ErrorBoundaryMiddleware` fica por
dentro do CORS), então o front enxerga o status real em vez de "falha de rede".
Nenhum erro devolve stack trace ou texto em inglês.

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
| POST | `/cancel` | opcional | `{ client_id }` | 204 |
| POST | `/edit` | obrigatória | `ChatEditRequest` | `ChatSendResponse` |
| POST | `/import` | obrigatória | `ChatImportRequest` | 201 `ChatImportResponse` |
| GET | `/history` | obrigatória | — | `ChatHistory[]` |
| GET | `/messages/{chat_id}` | obrigatória | — | `Message[]` |
| PATCH | `/history/{chat_id}` | obrigatória | `{ title?, mods? }` (pelo menos um) | `ChatHistory` — renomeia e/ou grava o "Meu jogo" da conversa; só `mods` não sobe a conversa no histórico |
| DELETE | `/history/{chat_id}` | obrigatória | — | `{ message }` |
| POST | `/ingame` | header `X-Game-Token` | `{ message, player? }` | `ChatSendResponse` |

**`POST /api/v1/chat/send`** — o endpoint principal.

- **Visitante** (sem `Authorization`): resposta efêmera, nada é salvo. Sujeito a
  rate limit por IP (`GUEST_RATE_LIMIT`, padrão `20/hour`; IPv6 conta pela
  rede /64, pra trocar de endereço não furar o limite) e a um **teto somando
  todos os visitantes** (`GUEST_GLOBAL_PER_MINUTE`/`_PER_HOUR`, padrão 30/600) —
  passou dele, visitante recebe `429` e logado segue normal. O front pode enviar
  `history` (`[{role, content}]`, até 20 itens; pergunta até 2000 caracteres,
  resposta do bot até 6000) para dar contexto.
- **Logado**: cria um chat novo (ou usa `chat_id`), salva as mensagens e as
  estatísticas; o histórico vem do banco. Pergunta e resposta são gravadas
  juntas, só depois que a resposta existe (nunca fica pergunta órfã).
- **Idempotente por `client_id`** (uuid opcional gerado pelo front por
  mensagem): se a mesma mensagem chegar de novo (retry depois de queda de rede,
  reload no meio, servidor reiniciado), o back devolve a resposta já salva sem
  chamar o LLM nem gastar rate limit — índice único `(user_id, client_id)` em
  `messages` (migration `0009_messages_client_id.sql`).
- Se a IA falhar, responde `503 llm_unavailable` (não salva nada); antes
  devolvia um "Desculpe..." como se fosse resposta.
- **Mods** (`mods`, opcional): mods instalados no jogo do usuário — `sve`
  (Stardew Valley Expanded) e/ou `rsv` (Ridgeside Village); outro valor → `422`.
  A busca passa a incluir a wiki de cada mod (namespace próprio no Pinecone, ver
  README, "Ingestão"); trechos de mod entram no material como
  `[SVE] Olivia` e nas fontes como `SVE · Olivia`. Sem `mods`, nenhum conteúdo de
  mod entra — a não ser que a pergunta seja claramente sobre um (cita o mod ou
  algo que só existe nele): aí ele é buscado só pra essa resposta e volta em
  `suggest_mods`, pro front oferecer ligar. **O backend nunca liga mod sozinho.**
  Logado: os mods ficam salvos na conversa (`chat_history.mods`, migration
  `0012_mods.sql`); omitir `mods` numa conversa existente usa os salvos, mandar
  `[]` volta pro jogo base.

```jsonc
// request
{ "message": "Quais os melhores presentes pra Abigail?", "chat_id": null, "history": null, "client_id": "…uuid…", "mods": ["sve"] }
// response
{ "response": "A Abigail adora Ametista, ...", "chat_id": "…uuid…", "guest": false, "suggest_mods": [] }
```

**`POST /api/v1/chat/cancel`** — botão "Parar" do chat. Recebe o mesmo
`client_id` do `/chat/send`: interrompe a geração em andamento (para de gastar
IA), descarta a resposta se ela ficar pronta depois e, se já tinha sido salva,
apaga a pergunta e a resposta (e a conversa, se ficar vazia). O `/chat/send`
correspondente responde `409 cancelled`. Visitante ou logado; a marcação é por
(conta, client_id), então ninguém cancela a mensagem de outra pessoa. Fica em
memória do processo por 10 min (o Render roda uma instância; com várias,
teria que ir pro banco). Idempotente.

**`POST /api/v1/chat/edit`** — edita uma pergunta já enviada (só logado).
Troca a pergunta indicada pelo texto novo e **apaga tudo que vinha depois dela**;
a resposta é gerada só com o histórico de antes da pergunta (a IA não "lembra"
do que foi apagado). A pergunta é indicada por `message_id` (id no banco) ou
`target_client_id` (o `client_id` com que foi enviada — as mensagens da sessão
atual o front só conhece assim). O banco só muda depois que a resposta existe,
numa transação só (função `replace_chat_tail`, migration
`0010_edit_message.sql`): se a IA falhar (`503`) ou a pessoa clicar em Parar
(`/chat/cancel` com o `client_id` novo → `409`), a conversa fica como estava.
Idempotente por `client_id`, conta no rate limit como um envio. O título da
conversa não muda. Aceita `mods` igual ao `/send` (omitido = os da conversa).

```jsonc
// request
{ "chat_id": "…", "message": "texto novo", "client_id": "…uuid novo…", "message_id": "…", "target_client_id": null }
// response — igual ao /send
{ "response": "…", "chat_id": "…", "guest": false, "suggest_mods": [] }
```

**`POST /api/v1/chat/import`** — salva na conta a conversa feita como visitante.
O front guarda a conversa do visitante no navegador e chama isto logo depois do
login/cadastro; vira um chat novo no histórico (título gerado pelo LLM a partir
da 1ª troca). `messages`: 2 a 40 itens `{role: "user"|"assistant", content}`
(pergunta até 2000 caracteres, resposta do bot até 6000), com ao menos uma pergunta e uma resposta (senão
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
| GET | `/metrics/gaps` | `days`, `limit`, `kind` (`gap` padrão, `conversa`, `fora`, `all`) | `KnowledgeGap[]`: perguntas do jogo em que a busca não achou trecho relevante (ou, pelo filtro, as sobre o bot / fora do tema), com `search_query` (como foi buscada) |

As métricas vêm da tabela `usage_events` (migration 0006), gravada em segundo
plano a cada pergunta do chat e a cada bloqueio de rate limit. Não guarda IP; o
texto da pergunta só é guardado quando é lacuna (pergunta do jogo com score
abaixo de `RAG_GAP_SCORE`, padrão 0.35) ou quando foi classificada como
`conversa`/`fora` (migration 0011: `question_kind`, `search_query`).

**Como o chat busca na base:** antes da busca, uma chamada curta ao LLM
principal (sem fallback, teto `UNDERSTAND_TIMEOUT_SECONDS`, padrão 8s) reescreve
continuações com o contexto da conversa ("qual é a rotina dele?" → "rotina de
Vincent") e classifica a mensagem em `jogo`/`conversa`/`fora`; só `jogo`
consulta a base. Se essa chamada falhar, segue com a mensagem original.
Pergunta ampla (estratégia, comparação, planejamento) ganha até 3 buscas extras
("vinho ou geleia?" → vinho · geleia · barril · jarra de conserva), feitas em
paralelo; o material junta os melhores trechos de cada uma (`search_query` grava
todas, separadas por ` | `). As respostas do jogo terminam com *Fonte:* e links
pras páginas da wiki com score ≥ `RAG_GAP_SCORE`; sem página relevante, o bot
avisa que não achou na base e não cita nomes nem números (resposta curta, sugere
refazer a pergunta). Resposta do jogo com material usa raciocínio "medium" no
Groq (`LLM_REASONING_TIMEOUT_SECONDS`, padrão 50s); se estourar o limite de
tokens por minuto, tenta de novo com "low" antes do fallback.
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
