/**
 * O back acrescenta no fim das respostas do jogo uma linha
 * "*Fonte:* [Página](url) · [Outra](url)" (backend/chat/pipeline.py,
 * format_sources). Aqui ela é separada do texto pra virar um rodapé discreto
 * na bolha, em vez de mais uma linha da resposta.
 */
export interface AnswerSource {
  label: string;
  url?: string;
}

const SOURCE_LINE = /\n+\*Fontes?:\* ([^\n]+)\s*$/;
const LINK = /^\[([^\]]+)\]\((https:\/\/[^)\s]+)\)$/;

export function splitSources(text: string): { body: string; sources: AnswerSource[] } {
  const m = SOURCE_LINE.exec(text);
  if (!m) return { body: text, sources: [] };
  const sources = m[1]
    .split(' · ')
    .map((part) => part.trim())
    .filter(Boolean)
    .map((part) => {
      const link = LINK.exec(part);
      return link ? { label: link[1], url: link[2] } : { label: part };
    });
  return { body: text.slice(0, m.index).trimEnd(), sources };
}
