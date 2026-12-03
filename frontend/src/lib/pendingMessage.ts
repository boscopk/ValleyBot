/**
 * Mensagem que foi enviada e ainda não teve resposta confirmada.
 *
 * Fica no navegador enquanto a resposta não chega. Se a página recarregar, a
 * aba fechar, a conexão cair ou o servidor reiniciar no meio, ao voltar o
 * ChatContext reenvia com o MESMO `clientId`: se o back já tinha respondido e
 * salvo, devolve a resposta salva (sem duplicar — migration 0009); se não,
 * responde agora. É o "volta de onde parou".
 *
 * Expira em 15 min: depois disso a pessoa provavelmente já seguiu em frente, e
 * reenviar uma pergunta antiga do nada seria estranho.
 */
const KEY = 'valleybot:pending-message';
const TTL_MS = 15 * 60 * 1000;

export interface PendingMessage {
  clientId: string;
  text: string;
  /** Chat em que foi enviada (null = conversa nova ou visitante). */
  chatId: string | null;
  guest: boolean;
  at: number;
}

export function savePending(p: Omit<PendingMessage, 'at'>): void {
  try {
    localStorage.setItem(KEY, JSON.stringify({ ...p, at: Date.now() }));
  } catch {
    /* modo privado / storage cheio */
  }
}

export function loadPending(): PendingMessage | null {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return null;
    const p = JSON.parse(raw) as PendingMessage;
    if (!p?.clientId || !p.text || Date.now() - p.at > TTL_MS) {
      localStorage.removeItem(KEY);
      return null;
    }
    return p;
  } catch {
    return null;
  }
}

export function clearPending(clientId?: string): void {
  try {
    if (clientId) {
      const p = loadPending();
      if (p && p.clientId !== clientId) return;
    }
    localStorage.removeItem(KEY);
  } catch {
    /* ignore */
  }
}

export const newClientId = (): string =>
  typeof crypto !== 'undefined' && 'randomUUID' in crypto
    ? crypto.randomUUID()
    : 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
        const r = (Math.random() * 16) | 0;
        return (c === 'x' ? r : (r & 0x3) | 0x8).toString(16);
      });
