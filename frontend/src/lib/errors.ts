import { ApiError, NetworkError } from '@/services/api';

/**
 * Frase em PT-BR explicando o que deu errado, pra mostrar ao usuário.
 * O back já manda `detail` pronto (backend/errors.py); aqui só completamos os
 * casos em que o servidor nem respondeu.
 */
export function describeError(err: unknown, fallback = 'Algo deu errado. Tente de novo.'): string {
  if (err instanceof NetworkError) {
    switch (err.kind) {
      case 'offline':
        return 'Sem conexão com a internet. Verifique sua rede e tente de novo.';
      case 'timeout':
        return 'O servidor demorou demais pra responder — ele pode estar acordando. Tente de novo em instantes.';
      default:
        return 'Não conseguimos falar com o servidor. Ele pode estar reiniciando — tente de novo em alguns segundos.';
    }
  }
  if (err instanceof ApiError) {
    let msg = err.message;
    if (err.status === 429 && err.retryAfter) {
      const min = Math.ceil(err.retryAfter / 60);
      msg += min > 1 ? ` (libera em ~${min} min)` : ` (libera em ~${err.retryAfter}s)`;
    }
    return msg;
  }
  return fallback;
}

/** Tentar de novo pode dar certo? (rede, servidor fora, IA sobrecarregada...) */
export function isRetryable(err: unknown): boolean {
  if (err instanceof NetworkError) return true;
  if (err instanceof ApiError) return err.retryable;
  return false;
}

/** Vale tentar de novo AUTOMATICAMENTE, sem a pessoa clicar? Rate limit não:
 * insistir só gasta o limite e a espera é longa. */
export function isAutoRetryable(err: unknown): boolean {
  if (err instanceof ApiError && err.status === 429) return false;
  return isRetryable(err);
}
