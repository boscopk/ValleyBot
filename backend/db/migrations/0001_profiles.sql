-- ValleyBot — perfil de aplicação 1:1 com auth.users (Supabase Auth)
-- Rodar no SQL Editor do projeto Supabase.

create table if not exists public.profiles (
    id          uuid primary key references auth.users (id) on delete cascade,
    email       text,
    username    text unique,
    avatar_url  text,
    bio         text,
    is_admin    boolean not null default false,
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now()
);

alter table public.profiles enable row level security;

-- Qualquer um lê perfis (username/avatar são públicos no chat).
drop policy if exists "profiles: leitura pública" on public.profiles;
create policy "profiles: leitura pública"
    on public.profiles for select
    using (true);

-- Cada usuário edita só o próprio perfil; is_admin não é editável pelo dono
-- (mude na mão pelo dashboard ou com a service_role key).
drop policy if exists "profiles: dono atualiza" on public.profiles;
create policy "profiles: dono atualiza"
    on public.profiles for update
    using (auth.uid() = id)
    with check (auth.uid() = id and is_admin = (select is_admin from public.profiles where id = auth.uid()));

-- Cria o perfil automaticamente quando um usuário se registra no Supabase Auth.
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer set search_path = public
as $$
begin
    insert into public.profiles (id, email, username)
    values (
        new.id,
        new.email,
        coalesce(new.raw_user_meta_data ->> 'username', split_part(new.email, '@', 1))
    )
    on conflict (id) do nothing;
    return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
    after insert on auth.users
    for each row execute function public.handle_new_user();

-- Backfill: cria perfil para usuários que já existiam antes do trigger.
insert into public.profiles (id, email, username)
select u.id, u.email, split_part(u.email, '@', 1)
from auth.users u
left join public.profiles p on p.id = u.id
where p.id is null;
