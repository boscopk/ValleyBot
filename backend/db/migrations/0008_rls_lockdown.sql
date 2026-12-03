-- ValleyBot — fecha o acesso direto às tabelas pela chave pública.
-- JÁ APLICADA em produção em 2026-12-03 (registrada aqui pra recriar o banco).
--
-- Problema encontrado na auditoria: a chave publicável do Supabase vai no JS
-- do front (é pública por natureza), e as tabelas legadas abaixo estavam sem
-- RLS — qualquer pessoa, sem login, lia (e provavelmente escrevia/apagava)
-- todos os chats, mensagens, feedbacks, logs e perfis com e-mail, chamando a
-- API REST do Supabase direto.
--
-- Modelo de confiança: o front NUNCA acessa tabela direto (só usa o Supabase
-- pra auth); tudo passa pelo backend, que usa a service_role key (ignora RLS)
-- e faz a autorização em código. Então: RLS ligada e NENHUMA policy = a chave
-- pública não lê nem escreve nada.

alter table public.chat_history   enable row level security;
alter table public.messages       enable row level security;
alter table public.feedback       enable row level security;
alter table public.user_logs      enable row level security;
alter table public.user_stats     enable row level security;
alter table public.users          enable row level security;  -- legada (backend antigo)
alter table public.donation_types enable row level security;  -- legada

-- profiles: a policy de leitura pública (0001) expunha o e-mail de todo mundo,
-- e a de update deixava o dono editar o próprio perfil sem as validações do
-- backend. O backend (service_role) é o único que lê/escreve.
drop policy if exists "profiles: leitura pública" on public.profiles;
drop policy if exists "profiles: dono atualiza"   on public.profiles;

-- Conferência: deve voltar vazio. Toda tabela nova em `public` precisa de
-- `enable row level security` na própria migration que a cria.
select tablename from pg_tables where schemaname = 'public' and not rowsecurity;
