-- ValleyBot — envio de mensagem idempotente (chat robusto a queda/retry).
-- Rodar no SQL Editor do Supabase ANTES do deploy do backend que usa a coluna.
--
-- O front gera um id (uuid) por mensagem e manda junto no POST /chat/send.
-- Se a conexão cair, a página recarregar ou o servidor reiniciar no meio, o
-- front reenvia com o MESMO id: se a troca já tinha sido salva, o back devolve
-- a resposta salva em vez de gerar e gravar de novo. O índice único garante
-- isso no banco mesmo com duas requisições simultâneas.
-- Só a mensagem do usuário recebe o id; a resposta do bot fica com null.

alter table public.messages
    add column if not exists client_id uuid;

create unique index if not exists messages_user_client_id_key
    on public.messages (user_id, client_id)
    where client_id is not null;
