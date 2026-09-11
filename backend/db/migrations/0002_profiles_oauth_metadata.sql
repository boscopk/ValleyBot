-- ValleyBot — perfil: popular username/avatar a partir do metadata do OAuth (Google)
-- e backfill de quem já existe. Rodar no SQL Editor do Supabase.
-- Substitui a função public.handle_new_user() da migração 0001.

create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    insert into public.profiles (id, email, username, avatar_url)
    values (
        new.id,
        new.email,
        coalesce(
            new.raw_user_meta_data ->> 'username',
            split_part(new.email, '@', 1)
        ),
        coalesce(
            new.raw_user_meta_data ->> 'avatar_url',
            new.raw_user_meta_data ->> 'picture'
        )
    )
    on conflict (id) do nothing;
    return new;
end;
$$;

-- Trigger é o mesmo da 0001; recriado só por segurança.
drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
    after insert on auth.users
    for each row execute function public.handle_new_user();

-- Backfill: preenche o avatar de quem já tinha perfil sem foto.
update public.profiles p
set avatar_url = coalesce(
        u.raw_user_meta_data ->> 'avatar_url',
        u.raw_user_meta_data ->> 'picture'
    ),
    updated_at = now()
from auth.users u
where u.id = p.id
  and p.avatar_url is null
  and coalesce(u.raw_user_meta_data ->> 'avatar_url', u.raw_user_meta_data ->> 'picture') is not null;

-- --------------------------------------------------------------------------- --
-- OPCIONAL — só se a decisão for "username sem unique" (o front assume isso).
-- O schema da 0001 tem `username text unique`; se dois usuários tiverem o mesmo
-- prefixo de email, o trigger acima falha (viola o unique) e o signup quebra.
-- Descomente para remover a restrição:
--
-- alter table public.profiles drop constraint if exists profiles_username_key;
