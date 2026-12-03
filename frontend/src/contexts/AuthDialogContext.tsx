import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import type { ReactNode } from 'react';

import { useAuth } from '@/contexts/AuthContext';
import { AuthPanel } from '@/components/auth/AuthPanel';
import type { AuthTab } from '@/components/auth/AuthPanel';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from '@/components/ui/dialog';

/**
 * `nudge`: convite que aparece sozinho depois de algumas respostas pro
 * visitante — fechar sem entrar adia o convite por uns dias.
 */
export type AuthDialogReason = 'manual' | 'nudge';

interface OpenOptions {
  tab?: AuthTab;
  reason?: AuthDialogReason;
  /** Chamado quando o popup fecha sem login (X, Esc, clique fora). */
  onDismiss?: () => void;
}

interface AuthDialogContextValue {
  openAuth: (opts?: OpenOptions) => void;
  isAuthDialogOpen: boolean;
}

const AuthDialogContext = createContext<AuthDialogContextValue | undefined>(undefined);

const COPY: Record<AuthDialogReason, { title: string; description: string }> = {
  manual: {
    title: 'Entre no ValleyBot',
    description: 'Salve suas conversas e continue de onde parou, em qualquer aparelho.',
  },
  nudge: {
    title: 'Não perca essa conversa',
    description:
      'Crie uma conta grátis e ela fica salva no seu histórico — leva menos de um minuto com o Google.',
  },
};

/**
 * Login em popup por cima do chat (estilo ChatGPT/Claude), em vez de navegar
 * pra `/auth`. A conversa do visitante continua na tela e, depois do login,
 * o ChatContext importa ela pra conta (inclusive voltando do Google, porque
 * ela também fica salva em `lib/guestChat`).
 */
export function AuthDialogProvider({ children }: { children: ReactNode }) {
  const { isAuthenticated } = useAuth();
  const [state, setState] = useState<{
    open: boolean;
    tab: AuthTab;
    reason: AuthDialogReason;
    // muda a cada abertura pra remontar o formulário limpo
    key: number;
  }>({ open: false, tab: 'login', reason: 'manual', key: 0 });
  const onDismissRef = useRef<(() => void) | undefined>();

  const openAuth = useCallback((opts?: OpenOptions) => {
    onDismissRef.current = opts?.onDismiss;
    setState((s) => ({
      open: true,
      tab: opts?.tab ?? (opts?.reason === 'nudge' ? 'register' : 'login'),
      reason: opts?.reason ?? 'manual',
      key: s.key + 1,
    }));
  }, []);

  const close = useCallback((dismissed: boolean) => {
    const onDismiss = onDismissRef.current;
    onDismissRef.current = undefined;
    if (dismissed) onDismiss?.();
    setState((s) => ({ ...s, open: false }));
  }, []);

  // Entrou por outro caminho (ex.: confirmou o e-mail em outra aba): fecha.
  useEffect(() => {
    if (isAuthenticated && state.open) close(false);
  }, [isAuthenticated, state.open, close]);

  const value = useMemo(
    () => ({ openAuth, isAuthDialogOpen: state.open }),
    [openAuth, state.open],
  );
  const copy = COPY[state.reason];

  return (
    <AuthDialogContext.Provider value={value}>
      {children}
      <Dialog open={state.open} onOpenChange={(o) => !o && close(true)}>
        <DialogContent className="max-h-[90vh] max-w-md overflow-y-auto border-wood-bevel bg-card texture-paper">
          <AuthPanel
            key={state.key}
            defaultTab={state.tab}
            title={copy.title}
            description={copy.description}
            titleAs={DialogTitle}
            descriptionAs={DialogDescription}
            onSuccess={() => close(false)}
          />
        </DialogContent>
      </Dialog>
    </AuthDialogContext.Provider>
  );
}

export function useAuthDialog() {
  const ctx = useContext(AuthDialogContext);
  if (!ctx) throw new Error('useAuthDialog deve ser usado dentro de AuthDialogProvider');
  return ctx;
}
