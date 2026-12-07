-- ValleyBot — mods "Meu jogo" (Stardew Valley Expanded e Ridgeside Village).
-- Rodar no SQL Editor do Supabase ANTES do deploy do backend que grava as
-- colunas novas. (O backend só manda a coluna quando há mod marcado, então
-- conversas de jogo base continuam funcionando mesmo sem a migration — mas
-- quem marcar um mod ficaria sem conseguir criar a conversa.)
--
-- chat_history.mods : mods marcados na conversa ('sve', 'rsv'). Vazio/null =
--                     jogo base. O front restaura a seleção ao reabrir a conversa.
-- usage_events.mods : mods ligados na pergunta (painel admin: quanto se usa
--                     cada mod). Null = jogo base.

alter table public.chat_history
    add column if not exists mods text[] not null default '{}';

alter table public.usage_events
    add column if not exists mods text[];
