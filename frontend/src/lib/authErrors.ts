/**
 * Traduz mensagens de erro do Supabase Auth para PT-BR. Recebe qualquer coisa
 * (Error, AuthError, string) e devolve um texto pronto pra mostrar ao usuário.
 */
export function traduzErroAuth(error: unknown): string {
  const raw =
    error instanceof Error
      ? error.message
      : typeof error === 'string'
        ? error
        : '';
  const m = raw.toLowerCase();

  if (m.includes('invalid login credentials')) return 'E-mail ou senha incorretos.';
  if (m.includes('email not confirmed')) return 'Confirme seu e-mail antes de entrar.';
  if (m.includes('user already registered') || m.includes('already been registered'))
    return 'Já existe uma conta com esse e-mail.';
  if (m.includes('password should be at least'))
    return 'Senha muito curta. Use pelo menos 8 caracteres.';
  if (m.includes('new password should be different'))
    return 'A nova senha precisa ser diferente da atual.';
  if (
    m.includes('for security purposes') ||
    m.includes('rate limit') ||
    m.includes('too many requests') ||
    m.includes('email rate limit exceeded')
  )
    return 'Muitas tentativas. Aguarde alguns segundos e tente de novo.';
  if (m.includes('unable to validate email address') || m.includes('invalid email'))
    return 'E-mail inválido.';
  if (
    m.includes('email link is invalid or has expired') ||
    m.includes('otp_expired') ||
    m.includes('token has expired or is invalid')
  )
    return 'O link expirou ou já foi usado. Solicite um novo.';
  if (m.includes('failed to fetch') || m.includes('network'))
    return 'Falha de conexão. Verifique sua internet e tente de novo.';

  return raw || 'Algo deu errado. Tente novamente.';
}
