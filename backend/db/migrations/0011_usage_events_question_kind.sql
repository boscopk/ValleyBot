-- ValleyBot — classificação das perguntas (painel "Lacunas da base").
-- Rodar no SQL Editor do Supabase ANTES do deploy do backend que grava as
-- colunas novas (sem elas o INSERT do evento falha e a métrica se perde).
--
-- Antes de buscar na base, o backend agora entende a mensagem com a conversa:
-- reescreve continuações ("qual é a rotina dele?" → "rotina do Vincent") e
-- classifica em:
--   'jogo'     — pergunta sobre Stardew Valley (busca na base; vira lacuna se
--                não achar nada relevante)
--   'conversa' — sobre o próprio bot ou a conversa ("de onde vêm as
--                informações?", "repete, cortou")
--   'fora'     — assunto que não é Stardew
-- Eventos antigos ficam com null (sem classificação).
--
-- Privacidade: continua sem IP. `question` (até 500 caracteres) agora é
-- guardada nas lacunas e também em 'conversa'/'fora' (pro filtro do painel);
-- `search_query` só quando a pergunta é guardada.

alter table public.usage_events
    add column if not exists question_kind text,
    add column if not exists search_query  text;
