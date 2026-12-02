-- ValleyBot — eventos de uso pro painel admin.
-- Rodar no SQL Editor do Supabase.
--
-- Um evento por pergunta no chat (visitante ou logado) e um por bloqueio de
-- rate limit. Escrito pelo backend (backend/telemetry.py) em segundo plano.
--
-- Privacidade: nunca guarda IP. `question` só é preenchida quando a busca na
-- base não achou nada relevante (low_context = true), cortada em 500
-- caracteres — é o que alimenta "Lacunas da base" no admin.

create table if not exists public.usage_events (
    id            bigint generated always as identity primary key,
    created_at    timestamptz not null default now(),
    event         text not null,              -- 'chat' | 'rate_limited'
    is_guest      boolean not null default true,
    user_id       uuid,                       -- só de usuário logado
    scope         text,                       -- rate_limited: guest_chat | auth_chat | donation
    llm_provider  text,                       -- quem respondeu de fato (groq, gemini, ...)
    used_fallback boolean,
    error         boolean not null default false,
    latency_ms    integer,
    rag_top_score real,
    rag_top_title text,
    low_context   boolean not null default false,
    question      text
);

create index if not exists usage_events_created_at_idx
    on public.usage_events (created_at desc);
create index if not exists usage_events_event_created_at_idx
    on public.usage_events (event, created_at desc);

-- Só o backend (service_role) lê e escreve. RLS sem policy bloqueia a anon key.
alter table public.usage_events enable row level security;
