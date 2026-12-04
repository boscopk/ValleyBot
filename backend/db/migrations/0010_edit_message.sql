-- ValleyBot — editar uma pergunta já enviada (POST /chat/edit).
-- Rodar no SQL Editor do Supabase ANTES do deploy do backend que usa a função.
--
-- Editar a pergunta N apaga ela e tudo que vem depois na conversa, e grava a
-- pergunta nova com a resposta nova. Isso precisa ser tudo ou nada: se fossem
-- chamadas separadas pela API, uma falha no meio deixaria a conversa sem o
-- final antigo E sem o novo (ou com os dois). Numa função, o Postgres roda
-- tudo numa transação só.
--
-- O backend só chama a função DEPOIS de ter a resposta da IA — se a IA falhar
-- ou a pessoa clicar em Parar, o banco não é tocado.
--
-- Segurança: só o backend (service_role) pode executar. A chave pública
-- (anon/authenticated) vai no JS do front; sem o revoke, qualquer um poderia
-- chamar a função pela API REST e apagar mensagens de outras pessoas.

create or replace function public.replace_chat_tail(
    p_user_id       uuid,
    p_chat_id       uuid,
    p_from_id       uuid,   -- a pergunta que foi editada (id no banco)
    p_client_id     uuid,   -- client_id da pergunta nova (idempotência, 0009)
    p_question      text,
    p_answer        text
) returns text
language plpgsql
security invoker
set search_path = public
as $$
declare
    v_ts timestamptz;
    v_now timestamptz := clock_timestamp();
begin
    -- a conversa e a pergunta têm que ser da pessoa
    perform 1 from chat_history where id = p_chat_id and user_id = p_user_id for update;
    if not found then
        return 'not_found';
    end if;

    select "timestamp" into v_ts
      from messages
     where id = p_from_id and chat_id = p_chat_id and user_id = p_user_id and role = 'user';
    if not found then
        return 'not_found';
    end if;

    delete from messages where chat_id = p_chat_id and "timestamp" >= v_ts;

    -- client_id repetido (retry simultâneo) estoura o índice único da 0009 e
    -- desfaz a transação inteira, inclusive o delete acima.
    insert into messages (chat_id, user_id, role, content, client_id, "timestamp") values
        (p_chat_id, p_user_id, 'user',      p_question, p_client_id, v_now),
        (p_chat_id, p_user_id, 'assistant', p_answer,   null,        v_now + interval '1 millisecond');

    update chat_history
       set last_message = p_question, updated_at = v_now
     where id = p_chat_id and user_id = p_user_id;

    return 'ok';
end;
$$;

revoke all on function public.replace_chat_tail(uuid, uuid, uuid, uuid, text, text) from public, anon, authenticated;
grant execute on function public.replace_chat_tail(uuid, uuid, uuid, uuid, text, text) to service_role;
