import { useEffect, useRef } from 'react';

import { useChat } from '@/contexts/ChatContext';
import { useAuthDialog } from '@/contexts/AuthDialogContext';
import { NUDGE_AFTER_ANSWERS, isNudgeSnoozed, snoozeNudge } from '@/lib/guestChat';

/**
 * Convite pra criar conta: depois da 3ª resposta pro visitante, abre o popup
 * de login com o texto "Não perca essa conversa". Fechar sem entrar adia o
 * convite por 7 dias (localStorage). No máximo uma vez por carregamento.
 * Não renderiza nada — só decide quando abrir o `AuthDialog`.
 */
export function SignupNudge() {
  const { messages, isGuest, isSending } = useChat();
  const { openAuth, isAuthDialogOpen } = useAuthDialog();
  const shown = useRef(false);

  const answers = messages.filter((m) => m.role === 'assistant').length;
  const due =
    isGuest && !isSending && !isAuthDialogOpen && !shown.current && answers >= NUDGE_AFTER_ANSWERS;

  useEffect(() => {
    if (!due || isNudgeSnoozed()) return;
    // Um respiro depois da resposta aparecer, pra não pular na cara na hora.
    const t = setTimeout(() => {
      shown.current = true;
      openAuth({ reason: 'nudge', onDismiss: snoozeNudge });
    }, 1500);
    return () => clearTimeout(t);
  }, [due, openAuth]);

  return null;
}
