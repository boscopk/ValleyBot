-- ValleyBot — doações via Pix do Mercado Pago (API de Orders).
-- Rodar no SQL Editor do Supabase.
--
-- A tabela public.donations já existe (user_id nullable, payment_data jsonb).
-- Aqui só entram as colunas que ligam a linha à order no Mercado Pago:
--   mp_order_id  id da order no MP ("ORD...")
--   expires_at   validade do QR code Pix
--   updated_at   última mudança de status
--
-- Visitante também doa: user_id continua opcional. O e-mail do pagador é
-- exigido pelo MP na criação do Pix, mas NÃO é guardado aqui.

alter table public.donations
    add column if not exists mp_order_id text,
    add column if not exists expires_at timestamptz,
    add column if not exists updated_at timestamptz not null default now();

create unique index if not exists donations_mp_order_id_key
    on public.donations (mp_order_id)
    where mp_order_id is not null;

-- O backend acessa com a service_role (ignora RLS). Ligar RLS sem nenhuma
-- policy garante que a anon key do front não lê nem escreve doações direto.
alter table public.donations enable row level security;
