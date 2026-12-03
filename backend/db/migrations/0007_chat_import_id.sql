-- ValleyBot — importação idempotente da conversa de visitante.
-- Rodar no SQL Editor do Supabase ANTES do deploy do backend que usa a coluna.
--
-- O front gera um id (uuid) pra cada conversa de visitante e manda junto no
-- POST /chat/import. O índice único (user_id, import_id) garante no banco que
-- a mesma conversa nunca vira dois chats — mesmo com recarregar a página no
-- meio da importação, duas abas abertas ou duas requisições simultâneas.
-- Chats normais (criados pelo /chat/send) ficam com import_id null e não
-- entram no índice.

alter table public.chat_history
    add column if not exists import_id uuid;

create unique index if not exists chat_history_user_import_id_key
    on public.chat_history (user_id, import_id)
    where import_id is not null;
