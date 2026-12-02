# ValleyBot — front-end

Front-end web do **ValleyBot**, um assistente de Stardew Valley em PT-BR (chat estilo
ChatGPT, com login e histórico). Parte do [monorepo](../README.md); o back-end
(FastAPI) vive em [`../backend`](../backend).

## Stack

- Vite 5 + React 18 + TypeScript (SWC)
- shadcn/ui (Radix) + Tailwind CSS 3
- React Router v6 · TanStack Query v5
- `@supabase/supabase-js` (autenticação e sessão)
- react-hook-form + zod · sonner · next-themes

## Desenvolvimento

```sh
npm install
npm run dev      # http://localhost:5173
```

Outros scripts: `npm run build`, `npm run preview`, `npm run lint`, `npm run typecheck`.

## Variáveis de ambiente

Copie `.env.example` para `.env` e preencha:

| Variável | Descrição |
|---|---|
| `VITE_API_BASE_URL` | Base URL do back-end (dev: `http://localhost:5000`) |
| `VITE_SUPABASE_URL` | URL do projeto Supabase |
| `VITE_SUPABASE_PUBLISHABLE_KEY` | Chave `anon` do Supabase |
| `VITE_SUPABASE_PROJECT_ID` | ID do projeto Supabase |

## Back-end

Contrato consumido por este front: [`../docs/API.md`](../docs/API.md) e
[`../docs/openapi.json`](../docs/openapi.json). Todos os endpoints de negócio ficam
sob `/api/v1`. Rodando local (a partir da raiz do repositório):

```sh
cd ..
uvicorn backend.main:app --reload --port 5000
```

## Deploy

Build estático (`dist/`). Em hosts de SPA (Vercel, Cloudflare Pages, Netlify) configure
um fallback de rotas para `index.html` e as variáveis `VITE_*` no painel do provedor.
