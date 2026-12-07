# ValleyBot — front-end (contexto para o Claude Code)

Front-end web do **ValleyBot**, um assistente de Stardew Valley em PT-BR (chat estilo
ChatGPT, com login e histórico). Parte do monorepo (ver `../README.md`); o back-end
(FastAPI) vive em `../backend` e está pronto/estável.

## Stack

- **Vite 5** + **React 18** + **TypeScript** (SWC via `@vitejs/plugin-react-swc`)
- **shadcn/ui** (Radix) + **Tailwind CSS 3** — componentes em `src/components/ui/`
- **React Router v6** (`src/App.tsx` define as rotas)
- **TanStack Query v5** (`QueryClientProvider` já montado em `App.tsx`, mas quase não é usado ainda)
- **@supabase/supabase-js** — client já configurado em `src/integrations/supabase/client.ts`
- **react-hook-form + zod**, **sonner** (toasts), **next-themes** (dark mode)
- Projeto foi gerado no **Lovable**, mas está sendo **desacoplado** dele (removidos
  `lovable-tagger`, metadados e o README do Lovable). Desconectar também o GitHub App
  do Lovable no site deles para parar o sync automático.
- Dev server: `npm run dev` (porta **5173** — era 8080, mudado por colidir com a
  porta de debug remoto do CEF da Steam em muitas instalações).
- `.env` não é mais versionado (`.gitignore`); use `.env.example` como referência.

## O back-end (contrato que o front tem que seguir)

Base URL dev: `http://localhost:5000` · **todos os endpoints de negócio sob `/api/v1`**.
Referência completa: `../docs/API.md` e `../docs/openapi.json`.

### Autenticação — mudou completamente

O back-end **não faz mais** signup/login. Isso agora é **100% Supabase Auth no client**:

- Login/cadastro/OAuth → `supabase.auth.signInWithPassword` / `signUp` / `signInWithOAuth` / `signOut`.
- O `supabase-js` guarda e renova a sessão sozinho (`persistSession`, `autoRefreshToken` já ligados no client).
- Para chamar o back-end, pegue o token da sessão:
  `const { data } = await supabase.auth.getSession(); const token = data.session?.access_token;`
  e mande em `Authorization: Bearer <token>`.
- O back-end só **verifica** esse JWT e devolve o perfil (`public.profiles`).
- **Não existem mais** `POST /auth/register` nem `POST /auth/login`. Não use mais `localStorage['access_token']`.

### Endpoints

| Método | Caminho | Auth | Notas |
|---|---|---|---|
| POST | `/api/v1/chat/send` | opcional | `{ message, chat_id?, history?, client_id?, mods? }` (idempotente por `client_id`) → `{ response, chat_id, guest, suggest_mods }`. Sem token = visitante (não salva, rate-limit por IP, `429` + `Retry-After`). |
| POST | `/api/v1/chat/cancel` | opcional | `{ client_id }` → 204. Botão Parar: back interrompe a IA e não deixa a resposta no histórico; o `/send` dele volta `409 cancelled`. |
| POST | `/api/v1/chat/edit` | sim | `{ chat_id, message, client_id, message_id? \| target_client_id? }` → igual ao `/send`. Troca a pergunta e apaga tudo depois dela; banco só muda se a resposta vier (migration 0010). |
| POST | `/api/v1/chat/import` | sim | `{ import_id (uuid), messages: [{role, content}] }` (2–40), idempotente por `import_id` → 201 `{ chat_id, title }`. Chamado pelo `ChatContext` logo depois do login pra salvar a conversa de visitante (`lib/guestChat`). |
| GET | `/api/v1/chat/history` | sim | `ChatHistory[]` (tem `season`, `day`, `last_message`, `updated_at`) |
| GET | `/api/v1/chat/messages/{chat_id}` | sim | `Message[]` — campo de data é **`timestamp`** (não `created_at`) |
| DELETE | `/api/v1/chat/history/{chat_id}` | sim | |
| GET | `/api/v1/auth/me` | sim | perfil: `{ id, email, username, avatar_url, bio, is_admin, is_active, created_at }` |
| PUT | `/api/v1/auth/profile` | sim | `{ username?, avatar_url?, bio? }` |
| POST | `/api/v1/auth/avatar` | sim | multipart `file` (imagem) → `{ avatar_url }` |
| POST | `/api/v1/feedback` | opcional | `{ type, content (10–1000), title? (≤80) }` → 201. Visitante envia sem autor; rate limit por IP (logado: por conta). |
| POST | `/api/v1/donations/pix` | opcional | `{ amount, email? }` → 201 `{ donation_id, qr_code, qr_code_base64, expires_at, ... }`. Visitante precisa de `email`. |
| GET | `/api/v1/donations/{id}` | não | `{ donation_id, status, amount }` — front consulta a cada 4s até sair de `pending` (`useDonationStatus`) |
| GET | `/api/v1/admin/*` | sim + `is_admin` | users / stats / donations / feedback |
| GET | `/` , `/health` | não | fora do `/api/v1` |

Erros: `{ detail (PT-BR, pronto pra mostrar), code, retryable, error_id? }` — ver `../docs/API.md#erros`. No front, `ApiError`/`NetworkError` (`services/api.ts`) e `describeError` (`lib/errors.ts`).

## Histórico da refatoração

Tudo abaixo já foi feito (em sessões anteriores): `services/api.ts` no contrato
novo; `AuthContext.tsx` sobre `supabase.auth`; `Auth.tsx`/`AuthCallback.tsx`/
`ResetPassword.tsx`; `useChat.ts` com `history`/`429` de visitante; `.env` fora
do versionamento; `*Old.tsx` deletados; chat migrado pra TanStack Query; polish
visual (tema, empty state com sugestões, `ThinkingIndicator`); Markdown nas
respostas do bot; sidebar com histórico em linha única.

**Bug corrigido (2026-11-30):** depois do polish visual, mandar a primeira
mensagem logado fazia a conversa "sumir" da tela e só sobrar no sidebar. Causa:
`/` e `/chat/:chatId` são `<Route>`s diferentes — navegar de uma pra outra
remonta o componente de página, e o estado da conversa vivia em `useState`
dentro dele. Fix: estado da conversa saiu de `src/hooks/useChat.ts` pra
`src/contexts/ChatContext.tsx` (`ChatProvider` + `useChat`), montado em
`AppLayout` (`App.tsx`) **acima** do `<Outlet>` — como rota de layout, não
remonta ao trocar de página filha. `useChat.ts` ficou só com
`useChatHistory`/`useDeleteChat` (histórico do sidebar, sempre esteve em
`useQuery`/`useMutation`, nunca teve esse problema).

### Coordenação com o back-end (auth)
`public.profiles` precisa ganhar uma linha a cada novo usuário do Supabase, copiando
`raw_user_meta_data->>'username'` e `->>'avatar_url'` (Google). Trigger `on auth.users`
ou criação lazy no primeiro `/auth/me`. Username **não** é único (decisão do usuário).

### Histórico de chat — resolvido (2026-12-01)
As duas pendências abaixo já estão implementadas no back, nada pendente daqui:

1. **Renomear conversa.** `PATCH /api/v1/chat/history/{chat_id}` existe, body
   `{ "title": string }`, devolve o `ChatHistory` atualizado. `apiService.renameChat`/
   `useRenameChat` já funcionam contra esse endpoint.
2. **Título por resumo.** Ao criar um chat, o back agora gera o título com uma
   chamada curta de LLM resumindo a 1ª troca (4–8 palavras), em vez de copiar a
   mensagem crua. Front não precisa mudar nada, só exibe `chat.title`.

### Sugestões da tela inicial
`GET /api/v1/chat/suggestions` (público) devolve `{ suggestions: string[] }` — 4
perguntas sorteadas de um pool gerado por LLM e cacheado no back por até 24h. Já
consumido pelo front (commit "Sugestões vindas do back").

### Coordenação com o back-end (dashboard admin — 2026-12-01)
`/admin` (visão geral) hoje só agrega o que já existe: `GET /admin/stats`
(totais momentâneos), `GET /admin/donations`, `GET /admin/users` (já traz
`total_messages`/`total_sessions` por usuário) e `GET /admin/feedback` — tudo
somado/agrupado no front, sem nada novo no back.

**Série temporal — resolvido (2026-12-02).** `/admin/metricas`
(`pages/AdminMetrics.tsx`) consome `GET /admin/metrics/{usage,ai,donations,gaps}`:
perguntas por dia (visitante x logado), novos usuários, saúde da IA (provedor,
fallback, erros, latência, rate limit), doações (conversão, ticket, por mês) e
lacunas da base. `StatTile`/`BarList` ficam em `components/admin/AdminWidgets.tsx`.
Lacunas (dez/2026): filtro Lacunas / Sobre o bot / Fora do tema (`kind` no
`/admin/metrics/gaps`), "buscado como" (pergunta reescrita pelo back) e marca
"antiga, sem classificação" nos eventos de antes da migration 0011. Links no
Markdown do chat abrem em outra aba. A linha *Fonte:* que o back acrescenta vira um rodapé discreto na bolha (`lib/answerSources.ts` + `SourcesFooter` no `ChatMessage`).
Cores do gráfico de perguntas (verde/azul) foram validadas pra daltonismo.

### Conversão de visitante (2026-12-03)
- Login abre em **popup** por cima do chat (`contexts/AuthDialogContext.tsx` +
  `components/auth/AuthPanel.tsx`, o mesmo formulário da página `/auth`, que
  continua existindo pra links diretos e `ProtectedRoute`).
- A conversa do visitante fica no `localStorage` (`lib/guestChat.ts`, expira
  em 24h) — sobrevive ao redirect do Google e ao link de confirmação de e-mail
  (que abre outra aba). Depois do login o `ChatContext` importa ela
  (`POST /chat/import`) e navega pro chat novo.
- `SignupNudge` abre o popup ("Não perca essa conversa") depois da 3ª resposta;
  fechar adia por 7 dias. Sidebar do visitante mostra um placeholder do
  histórico com "Criar conta grátis".
- `ChatProvider` agora envolve também o sidebar ("Nova Conversa" usa
  `startNewChat`, que limpa a conversa de visitante).

### Robustez do envio e erros (2026-12-03)
- Toda chamada tem timeout (`fetchWithTimeout`: 30s padrão, 90s no envio, 60s
  avatar). Falha sem resposta vira `NetworkError` (`offline`/`timeout`/
  `unreachable`); resposta de erro vira `ApiError` (`status`, `code`,
  `retryable`, `errorId`, `retryAfter`). Mensagem pro usuário: sempre
  `describeError(err, fallback)`, nunca texto genérico.
- Envio (`ChatContext.deliver`): cada mensagem ganha um `client_id`; retry
  automático com o mesmo `client_id` — sem conexão (`NetworkError`): até ~2 min
  com espera crescente (offline espera o evento `online`); erro temporário do
  servidor (`retryable`, ex. 503 da IA): 3x em 3/8/15s; 429 nunca. Se ainda
  falhar e for `retryable`, entra numa **fila**: tenta sozinho em 20s/40s/60s/2min...
  por até 15 min (contagem na bolha, `Message.nextRetryAt`; volta da internet
  dispara na hora; mandar outra pergunta tira a antiga da fila). Fora disso a mensagem fica
  na tela como "Não enviada. <motivo>" com "Tentar de novo"/"Descartar"
  (`ChatMessage`). `ThinkingIndicator` mostra "servidor acordando" após 8s de
  uma tentativa, "sem conexão, tentando de novo" ou "problema temporário do
  nosso lado, tentando de novo" na espera entre tentativas.
- Pendente em `localStorage` (`lib/pendingMessage.ts`, 15 min): se a página
  recarregar no meio, o `ChatContext` reenvia com o mesmo `client_id` — o back
  devolve a resposta salva se já tinha respondido, sem duplicar.
- `ping()` no `/health` ao abrir o app pra acordar o Render (plano free).

### Parar / escrever enquanto espera / celular (2026-12-03)
- `ChatInput` nunca fica desabilitado: dá pra escrever a próxima enquanto a IA
  responde (Enter só envia depois). Durante a resposta o botão vira **Parar**
  → `ChatContext.cancelSending` (aborta o fetch via `AbortController` →
  `CancelledError`, e chama `POST /chat/cancel`).
- Pergunta parada fica na tela com status `cancelled`: **Reenviar**, **Editar**
  (edição inline na própria bolha) e **Descartar** (`resendCancelled` usa
  `client_id` novo — o antigo ficou marcado como cancelado no back).
- Celular: inputs com 16px (`text-base`, senão o iPhone dá zoom), botões com
  área de toque maior, tabela do Markdown rola de lado dentro da bolha,
  diálogos com margem e rolagem própria, aviso de status sem o brilho
  (`bg-clip-text` some quando quebra linha). Conferido em 390×844.

### Editar pergunta enviada (2026-12-03)
- Lápis em toda pergunta já respondida (`canEditMessage` em `lib/canEditMessage.ts`):
  com mouse só aparece no hover (`[@media(hover:hover)]`), no celular fica sempre
  visível ao lado do horário; desligado enquanto uma resposta é gerada.
- Edição inline na bolha (a mesma da pergunta parada). Ao clicar em Enviar, se
  houver mensagens depois, abre o aviso "As N mensagens que vêm depois dela vão
  ser apagadas" com **Não mostrar de novo** (`lib/editWarning.ts`, localStorage).
- `ChatContext.editMessage`: corta a conversa na tela e chama `deliver` com um
  `EditJob` (snapshot + alvo). Logado → `POST /chat/edit`; visitante → `/chat/send`
  com o histórico de antes. Mesmos retries automáticos e botão Parar, mas **sem
  fila nem "Não enviada"**: se falhar ou parar, a conversa volta ao snapshot e a
  pergunta mostra "Edição não aplicada — <motivo>" (`editNotice`). Logado, confere
  com o banco em seguida (`getChatMessages`) pra cobrir o caso raro de a edição
  ter sido gravada mesmo assim.
- Versão simples, decidida: sem versões anteriores (1/2); título da conversa não muda.

### Login do Google pelo próprio site (2026-12-04)
- O botão do Google no `AuthPanel` agora é o **botão oficial do Google**
  (`components/auth/GoogleSignInButton.tsx` + `lib/googleIdentity.ts`): abre a
  janelinha do Google ("Prosseguir para valleybot.com.br" em vez do
  `...supabase.co`), recebe o ID token e entra com
  `supabase.auth.signInWithIdToken` (com nonce) sem sair da página.
- Precisa de `VITE_GOOGLE_CLIENT_ID` (o mesmo Client ID do provider Google no
  Supabase) e da origem em "Origens JavaScript autorizadas" do cliente OAuth
  (produção, vercel.app antigo, `http://localhost:5173` e `http://localhost`).
  CSP libera `https://accounts.google.com/gsi/`.
- Reserva: sem a variável, ou se o script do Google não carregar em 8s
  (bloqueador), aparece o botão antigo (`signInWithOAuth`, redireciona pelo
  Supabase) — por isso o redirect URI do Supabase continua no Google Cloud.

### Mods "Meu jogo" (2026-12-07)
- Chips **Meu jogo: Jogo base / + SVE / + Ridgeside** logo acima da caixa de
  mensagem (`components/ModSelector.tsx`); clicar no rótulo "Meu jogo" abre a
  explicação. No celular o chip do jogo base diz só "Base" (senão a fileira quebra).
- Estado no `ChatContext` (`mods`, `setMods`). Todo envio/edição manda `mods`
  (`sve`, `rsv`); o back busca também na wiki de cada mod e, logado, salva na
  conversa (`ChatHistory.mods`, migration 0012). Ao abrir uma conversa, os mods
  dela vêm da lista do histórico; enquanto não chegam, o envio vai **sem** o
  campo e o back usa os salvos (nunca manda `[]` por engano).
- Logado, clicar num chip já grava na conversa (`PATCH /chat/history/{id}`
  com `{ mods }`, sem subir a conversa no histórico) e atualiza o cache do
  histórico — sair e voltar mantém a escolha mesmo sem mandar pergunta.
- A última escolha fica no `localStorage` (`lib/mods.ts`) e vale pra conversa
  nova e pro visitante.
- Pergunta claramente de um mod desligado → o back devolve `suggest_mods` e
  aparece "Essa pergunta parece ser do mod X — Ligar o X nesta conversa / Agora
  não" (`ModSuggestionBanner`). **Nunca liga sozinho**; "Agora não" vale pra conversa.
- Tela inicial com mod ligado mostra sugestões do mod (`MOD_SUGGESTIONS`).

### Calculadora de lucro (2026-12-08)
- Toda no back (`backend/calc/`, porte do Stardew Profits): pergunta de lucro com
  plantações volta com um bloco Markdown pronto no começo da resposta
  ("### 🧮 Calculadora de lucro", premissas, tabela, o que informar e crédito).
  O front não tem nada específico — só renderiza o Markdown.
- Tela inicial (jogo base): o 1º card é sempre o da calculadora (etiqueta
  "Calculadora", estação sorteada); os outros 3 vêm do `/chat/suggestions`.
- Anúncio `2026-12-calculadora` no topo de `lib/releaseNotes.ts`.

## Rodando o back-end localmente (para testar o front)

```
cd ..
uvicorn backend.main:app --reload --port 5000
```
Docs: http://localhost:5000/docs
