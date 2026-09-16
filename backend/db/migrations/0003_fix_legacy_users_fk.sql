-- ValleyBot — corrige FKs de user_id que ainda apontam pra uma tabela "users"
-- antiga (pré-Supabase Auth), em vez de auth.users. Rodar no SQL Editor do Supabase.
--
-- Sintoma: insert em chat_history (ou messages/user_stats/feedback/donations/
-- user_logs) falha com "violates foreign key constraint ..._user_id_fkey" /
-- "Key (user_id)=(...) is not present in table users", mesmo com o usuário
-- existindo em auth.users (login funcionando normalmente).
--
-- PASSO 1 (leitura, sem risco) — rode isso primeiro e confira o resultado antes
-- de seguir pro passo 2. Lista, pra cada tabela com FK quebrada apontando pra
-- uma "users" fora do schema auth, quantas linhas são órfãs (user_id que não
-- existe em auth.users) — são essas que bloqueiam a troca da constraint.
-- O resultado aparece na aba "Messages"/output do SQL Editor (são NOTICEs).
do $$
declare
    r record;
    n int;
begin
    for r in
        select
            con.conrelid::regclass as child_table,
            att.attname as child_column
        from pg_constraint con
        join pg_class relc on relc.oid = con.confrelid
        join pg_namespace nsc on nsc.oid = relc.relnamespace
        join unnest(con.conkey) as ck(attnum) on true
        join pg_attribute att on att.attrelid = con.conrelid and att.attnum = ck.attnum
        where con.contype = 'f'
          and relc.relname = 'users'
          and nsc.nspname <> 'auth'
    loop
        execute format(
            'select count(*) from %s where %I is not null and %I not in (select id from auth.users)',
            r.child_table, r.child_column, r.child_column
        ) into n;
        raise notice '% linha(s) orfã(s) em % (coluna %)', n, r.child_table, r.child_column;
    end loop;
end $$;

-- PASSO 2 (DESTRUTIVO) — só rode depois de olhar as contagens do passo 1.
-- Apaga as linhas órfãs (dono não existe mais em auth.users — são dados de
-- teste/lixo, ninguém consegue acessá-los mesmo, já que toda leitura é
-- escopada pelo usuário logado) e só então reaponta a FK pra auth.users(id).
--
do $$
declare
    r record;
begin
    for r in
        select
            con.conname,
            con.conrelid::regclass as child_table,
            att.attname as child_column
        from pg_constraint con
        join pg_class relc on relc.oid = con.confrelid
        join pg_namespace nsc on nsc.oid = relc.relnamespace
        join unnest(con.conkey) as ck(attnum) on true
        join pg_attribute att on att.attrelid = con.conrelid and att.attnum = ck.attnum
        where con.contype = 'f'
          and relc.relname = 'users'
          and nsc.nspname <> 'auth'
    loop
        raise notice 'Limpando órfãos e corrigindo %: % (coluna %) -> auth.users(id)',
            r.conname, r.child_table, r.child_column;
        execute format(
            'delete from %s where %I is not null and %I not in (select id from auth.users)',
            r.child_table, r.child_column, r.child_column
        );
        execute format('alter table %s drop constraint %I', r.child_table, r.conname);
        execute format(
            'alter table %s add constraint %I foreign key (%I) references auth.users(id) on delete cascade',
            r.child_table, r.conname, r.child_column
        );
    end loop;
end $$;

-- Depois de rodar o passo 2, dá pra conferir o que mudou com:
-- select conname, conrelid::regclass, confrelid::regclass
-- from pg_constraint where contype = 'f' and conrelid::regclass::text like 'public.%';
