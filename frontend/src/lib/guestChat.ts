import type { ChatHistoryTurn } from '@/services/api';

/**
 * Conversa de visitante guardada no navegador, pra:
 * - sobreviver ao redirect do login com Google (sai do site e volta) e ao
 *   link de confirmação de e-mail (abre em OUTRA aba — por isso localStorage
 *   e não sessionStorage);
 * - ser importada pra conta logo depois do login (`POST /chat/import`).
 *
 * Expira em 24h: num computador compartilhado, a conversa de um visitante não
 * fica aparecendo pra sempre pro próximo.
 */
const KEY = 'valleybot:guest-chat';
const TTL_MS = 24 * 60 * 60 * 1000;
// Mesmo limite do back (ChatImportRequest.messages).
export const GUEST_IMPORT_MAX = 40;

// Mesmos limites do back por mensagem (ChatTurn): pergunta 2000, resposta do
// bot 6000. O bot hoje não passa de ~3500, mas se um dia passar a conversa
// não pode travar ("Não enviada" em toda pergunta seguinte) — corta o
// excesso só no contexto mandado/importado; na tela a resposta fica inteira.
const TURN_MAX_CHARS = { user: 2000, assistant: 6000 } as const;

export function clampTurn(turn: ChatHistoryTurn): ChatHistoryTurn {
  const max = TURN_MAX_CHARS[turn.role];
  return turn.content.length <= max
    ? turn
    : { ...turn, content: `${turn.content.slice(0, max - 1)}…` };
}

interface Stored {
  savedAt: number;
  /**
   * Id da conversa, criado na 1ª mensagem e mantido até "Nova conversa" ou a
   * importação dar certo. O back usa como chave de idempotência: importar de
   * novo com o mesmo id (recarregou no meio, duas abas, retry) nunca duplica.
   */
  importId: string;
  turns: ChatHistoryTurn[];
}

export interface GuestChat {
  importId: string;
  turns: ChatHistoryTurn[];
}

const newId = (): string =>
  typeof crypto !== 'undefined' && 'randomUUID' in crypto
    ? crypto.randomUUID()
    : // navegadores antigos: uuid v4 com Math.random (só precisa ser único)
      'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
        const r = (Math.random() * 16) | 0;
        return (c === 'x' ? r : (r & 0x3) | 0x8).toString(16);
      });

function readStored(): Stored | null {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return null;
    const data = JSON.parse(raw) as Stored;
    if (
      !data?.savedAt ||
      Date.now() - data.savedAt > TTL_MS ||
      !Array.isArray(data.turns)
    ) {
      localStorage.removeItem(KEY);
      return null;
    }
    // Guardada pela versão anterior (sem id): ganha um agora e fica fixo.
    if (typeof data.importId !== 'string' || !data.importId) {
      data.importId = newId();
      localStorage.setItem(KEY, JSON.stringify(data));
    }
    return data;
  } catch {
    return null;
  }
}

export function saveGuestChat(turns: ChatHistoryTurn[]): void {
  try {
    if (turns.length === 0) {
      localStorage.removeItem(KEY);
      return;
    }
    const data: Stored = {
      savedAt: Date.now(),
      importId: readStored()?.importId ?? newId(),
      turns: turns.slice(-GUEST_IMPORT_MAX),
    };
    localStorage.setItem(KEY, JSON.stringify(data));
  } catch {
    // modo privado / storage cheio: só não persiste
  }
}

export function loadGuestChat(): GuestChat | null {
  const data = readStored();
  if (!data) return null;
  const turns = data.turns.filter(
    (t) =>
      (t?.role === 'user' || t?.role === 'assistant') &&
      typeof t.content === 'string' &&
      t.content.trim().length > 0,
  );
  return turns.length ? { importId: data.importId, turns: turns.map(clampTurn) } : null;
}

export function clearGuestChat(): void {
  try {
    localStorage.removeItem(KEY);
  } catch {
    /* ignore */
  }
}

/** Vale importar: tem ao menos uma pergunta e uma resposta. */
export function isImportable(turns: ChatHistoryTurn[]): boolean {
  return turns.some((t) => t.role === 'user') && turns.some((t) => t.role === 'assistant');
}

// ---- Convite pra criar conta (popup depois da 3ª resposta) -----------------

const NUDGE_KEY = 'valleybot:signup-nudge-dismissed-at';
const NUDGE_SNOOZE_MS = 7 * 24 * 60 * 60 * 1000;
export const NUDGE_AFTER_ANSWERS = 3;

export function isNudgeSnoozed(): boolean {
  try {
    const at = Number(localStorage.getItem(NUDGE_KEY));
    return !!at && Date.now() - at < NUDGE_SNOOZE_MS;
  } catch {
    return false;
  }
}

export function snoozeNudge(): void {
  try {
    localStorage.setItem(NUDGE_KEY, String(Date.now()));
  } catch {
    /* ignore */
  }
}
