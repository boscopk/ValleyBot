# ValleyBot — front-end (contexto para o Claude Code)

Front-end web do **ValleyBot**, um assistente de Stardew Valley em PT-BR (chat estilo
ChatGPT, com login e histórico). O back-end é um projeto separado
(`../ValleyBot`, FastAPI) e **já está pronto** — esta pasta precisa ser refatorada
para consumir o contrato novo dele.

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
- Dev server: `npm run dev` (porta **8080**).
- `.env` não é mais versionado (`.gitignore`); use `.env.example` como referência.

## O back-end (contrato que o front tem que seguir)

Base URL dev: `http://localhost:5000` · **todos os endpoints de negócio sob `/api/v1`**.
Referência completa: `../ValleyBot/docs/API.md` e `../ValleyBot/docs/openapi.json`.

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
| POST | `/api/v1/chat/send` | opcional | `{ message, chat_id?, history? }` → `{ response, chat_id, guest }`. Sem token = visitante (não salva, rate-limit por IP, `429` + `Retry-After`). |
| GET | `/api/v1/chat/history` | sim | `ChatHistory[]` (tem `season`, `day`, `last_message`, `updated_at`) |
| GET | `/api/v1/chat/messages/{chat_id}` | sim | `Message[]` — campo de data é **`timestamp`** (não `created_at`) |
| DELETE | `/api/v1/chat/history/{chat_id}` | sim | |
| GET | `/api/v1/auth/me` | sim | perfil: `{ id, email, username, avatar_url, bio, is_admin, is_active, created_at }` |
| PUT | `/api/v1/auth/profile` | sim | `{ username?, avatar_url?, bio? }` |
| POST | `/api/v1/auth/avatar` | sim | multipart `file` (imagem) → `{ avatar_url }` |
| POST | `/api/v1/auth/feedback` | sim | `{ type, content, title? }` → 201 |
| POST | `/api/v1/auth/donation` | sim | `{ amount, payment_method }` → 201 |
| GET | `/api/v1/admin/*` | sim + `is_admin` | users / stats / donations / feedback |
| GET | `/` , `/health` | não | fora do `/api/v1` |

Erros: `{ "detail": "..." }` (ou lista, em `422`).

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

### Coordenação com o back-end (histórico de chat — 2026-12-01)
Duas pendências em `/api/v1/chat/history`, front já pronto pros dois:

1. **Renomear conversa.** Falta `PATCH /api/v1/chat/history/{chat_id}`, body
   `{ "title": string }`, devolve o `ChatHistory` atualizado (ou `{ id, title }`),
   mesma auth dos outros endpoints de chat. `apiService.renameChat` e
   `useRenameChat` (`src/hooks/useChat.ts`) já chamam isso — hoje dá 404.
2. **Título é a mensagem crua, não um resumo.** `ChatHistory.title` hoje parece
   ser só a primeira mensagem do usuário (fica enorme e sem corte, tipo "Quais
   os melhores cultivos para o verão?"). O usuário quer um resumo curto (4–8
   palavras) estilo ChatGPT. Isso só dá pra fazer no back: ao criar o chat,
   gerar o título com uma chamada curta de LLM resumindo a 1ª troca, em vez de
   copiar a mensagem. Front só exibe `chat.title` e já trunca/tooltip
   corretamente — nada a fazer daqui.

### Coordenação com o back-end (dashboard admin — 2026-12-01)
`/admin` (visão geral) hoje só agrega o que já existe: `GET /admin/stats`
(totais momentâneos), `GET /admin/donations`, `GET /admin/users` (já traz
`total_messages`/`total_sessions` por usuário) e `GET /admin/feedback` — tudo
somado/agrupado no front, sem nada novo no back.

**Falta série temporal.** Não dá pra mostrar "novos usuários por dia",
"mensagens por dia" ou "receita por dia" porque o back só expõe contadores
atuais, não histórico por data. Se quiser esse tipo de gráfico de
crescimento depois, precisa de um endpoint novo de agregação por período
(ex: `GET /admin/stats/daily?from=&to=` devolvendo uma série de pontos por
dia) — até lá, o dashboard fica só com os totais de agora.

## Rodando o back-end localmente (para testar o front)

```
cd ../ValleyBot
uvicorn backend.main:app --reload --port 5000
```
Docs: http://localhost:5000/docs
