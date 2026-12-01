-- ValleyBot — cria o bucket de Storage usado pro avatar de perfil.
-- Rodar no SQL Editor do Supabase.
--
-- Sintoma: POST /api/v1/auth/avatar devolve 500 com
-- "[supabase] upload_user_avatar: {'statusCode': 404, 'error': Bucket not
-- found}" — o bucket "avatars" (backend/db/supabase.py:82) nunca foi criado.
--
-- Público porque avatar é exibido pra qualquer um no chat (mesma lógica da
-- policy de leitura pública em public.profiles, 0001_profiles.sql). O upload
-- em si é feito pelo backend com a service_role key (ignora RLS) e escopado
-- pelo id do usuário já autenticado — não precisa de policy de insert/update
-- no storage.objects pra esse fluxo.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
    'avatars',
    'avatars',
    true,
    5242880, -- 5 MB
    array['image/png', 'image/jpeg', 'image/webp', 'image/gif']
)
on conflict (id) do update set
    public = true,
    file_size_limit = 5242880,
    allowed_mime_types = array['image/png', 'image/jpeg', 'image/webp', 'image/gif'];
