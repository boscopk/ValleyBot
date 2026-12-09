import type { EmailOtpType } from '@supabase/supabase-js';

/**
 * Links dos e-mails do Supabase (confirmação de cadastro, redefinição de senha).
 *
 * Os templates apontam pra `{{ .RedirectTo }}?token_hash=...&type=...`, ou seja,
 * pra própria página de destino (`/auth/callback` ou `/auth/reset-password`).
 * Essas páginas desviam pra `/auth/confirm`, que só gasta o código quando a
 * pessoa aperta o botão (`verifyOtp`). Assim:
 * - funciona em qualquer aparelho (o fluxo antigo, PKCE, só entrava no
 *   navegador onde a pessoa se cadastrou);
 * - robô de antivírus/e-mail que "visita" o link não gasta o código.
 */

const TYPES: EmailOtpType[] = [
  'signup',
  'email',
  'recovery',
  'invite',
  'magiclink',
  'email_change',
];

export interface EmailLink {
  tokenHash: string;
  type: EmailOtpType;
}

export function readEmailLink(search: string): EmailLink | null {
  const params = new URLSearchParams(search);
  const tokenHash = params.get('token_hash');
  if (!tokenHash) return null;
  const raw = params.get('type') as EmailOtpType | null;
  const type = raw && TYPES.includes(raw) ? raw : 'email';
  return { tokenHash, type };
}

/** Caminho de `/auth/confirm` se a URL atual for de um link novo de e-mail. */
export function confirmPathFor(search: string): string | null {
  return readEmailLink(search) ? `/auth/confirm${search}` : null;
}
