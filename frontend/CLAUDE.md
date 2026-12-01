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

## O que está desalinhado hoje (a refatoração)

`src/services/api.ts` e `src/contexts/AuthContext.tsx` ainda usam a **auth antiga**
(custom `/auth/register` + `/auth/login`, token manual) e chamam as rotas **sem o
prefixo `/api/v1`**. Tarefas:

1. ✅ **`src/services/api.ts`** — base URL de env + prefixo `/api/v1`, headers async via
   `supabase.auth.getSession()`, `register`/`login` removidos, tipos alinhados ao
   `openapi.json` (`Message.timestamp`, `User` = `/auth/me`), `ApiError` com `retryAfter`.
2. ✅ **`src/contexts/AuthContext.tsx`** — reescrito sobre `supabase.auth` (`getSession` +
   `onAuthStateChange`, PKCE). Métodos: `signInWithPassword`, `signUpWithPassword`,
   `signInWithGoogle`, `signOut`, `resendConfirmationEmail`, `requestPasswordReset`,
   `updatePassword`, `refreshProfile`. `user` vem do `/auth/me`; sincroniza avatar do Google.
3. ✅ **`src/pages/Auth.tsx`** — refeito (rhf+zod): Google + abas Entrar/Criar conta,
   tela "confirme o e-mail" com reenvio, fluxo "esqueci a senha". Novas telas:
   `AuthCallback.tsx` (`/auth/callback`) e `ResetPassword.tsx` (`/auth/reset-password`).
   ⚠️ Depende de config no painel do Supabase — ver `memory/supabase-auth-setup`.
4. ⏳ **`src/hooks/useChat.ts`** — campo `timestamp` já ajustado; falta o fluxo de
   visitante mandar `history` e tratar `429`/`Retry-After` (vem junto da migração p/ Query).
5. ✅ **`.env`** — `VITE_API_BASE_URL` adicionada; `.env` saiu do versionamento (`.env.example`).
6. ⏳ **Limpar** os arquivos `*Old.tsx` (`StardewChatOld`, `AppSidebarOld`, `ProfileOld`).
7. ⏳ Migrar as chamadas de dados para **TanStack Query** (resolve o bug das instâncias
   separadas de `useChat` em `AppSidebar` × `StardewChat`).

### Coordenação com o back-end (auth)
`public.profiles` precisa ganhar uma linha a cada novo usuário do Supabase, copiando
`raw_user_meta_data->>'username'` e `->>'avatar_url'` (Google). Trigger `on auth.users`
ou criação lazy no primeiro `/auth/me`. Username **não** é único (decisão do usuário).

## Rodando o back-end localmente (para testar o front)

```
cd ../ValleyBot
uvicorn backend.main:app --reload --port 5000
```
Docs: http://localhost:5000/docs
