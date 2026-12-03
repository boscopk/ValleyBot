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

interface Stored {
  savedAt: number;
  turns: ChatHistoryTurn[];
}

export function saveGuestChat(turns: ChatHistoryTurn[]): void {
  try {
    if (turns.length === 0) {
      localStorage.removeItem(KEY);
      return;
    }
    const data: Stored = { savedAt: Date.now(), turns: turns.slice(-GUEST_IMPORT_MAX) };
    localStorage.setItem(KEY, JSON.stringify(data));
  } catch {
    // modo privado / storage cheio: só não persiste
  }
}

export function loadGuestChat(): ChatHistoryTurn[] {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return [];
    const data = JSON.parse(raw) as Stored;
    if (!data?.savedAt || Date.now() - data.savedAt > TTL_MS || !Array.isArray(data.turns)) {
      localStorage.removeItem(KEY);
      return [];
    }
    return data.turns.filter(
      (t) =>
        (t?.role === 'user' || t?.role === 'assistant') &&
        typeof t.content === 'string' &&
        t.content.trim().length > 0,
    );
  } catch {
    return [];
  }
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
