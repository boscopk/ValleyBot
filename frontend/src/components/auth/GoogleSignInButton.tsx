import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { toast } from 'sonner';
import { Loader2 } from 'lucide-react';

import { useAuth } from '@/contexts/AuthContext';
import { traduzErroAuth } from '@/lib/authErrors';
import { createNonce, loadGoogleIdentity } from '@/lib/googleIdentity';

// O Google só aceita largura entre 200 e 400px no botão oficial.
const MIN_WIDTH = 200;
const MAX_WIDTH = 400;
const BUTTON_HEIGHT = 'h-11';

interface Props {
  /** Login concluído (fecha o popup / navega). */
  onSuccess?: () => void;
  /** Botão do fluxo antigo, mostrado se o script do Google não carregar. */
  fallback: ReactNode;
}

/**
 * Botão oficial do Google. Abre uma janelinha do Google ("Prosseguir para
 * valleybot.com.br"), recebe o ID token e entra no Supabase sem sair da página.
 */
export function GoogleSignInButton({ onSuccess, fallback }: Props) {
  const { signInWithGoogleIdToken } = useAuth();
  const container = useRef<HTMLDivElement>(null);
  const [state, setState] = useState<'loading' | 'ready' | 'failed'>('loading');
  const [signingIn, setSigningIn] = useState(false);

  // Mantém o callback mais recente sem re-renderizar o botão do Google.
  const onSuccessRef = useRef(onSuccess);
  onSuccessRef.current = onSuccess;

  useEffect(() => {
    let cancelled = false;

    (async () => {
      try {
        const [gis, nonce] = await Promise.all([loadGoogleIdentity(), createNonce()]);
        const el = container.current;
        if (cancelled || !el) return;

        gis.initialize({
          client_id: import.meta.env.VITE_GOOGLE_CLIENT_ID!.trim(),
          nonce: nonce.hashed,
          ux_mode: 'popup',
          context: 'signin',
          itp_support: true,
          callback: async ({ credential }) => {
            setSigningIn(true);
            try {
              await signInWithGoogleIdToken(credential, nonce.raw);
              toast.success('Bem-vindo!');
              onSuccessRef.current?.();
            } catch (e) {
              toast.error(traduzErroAuth(e));
            } finally {
              setSigningIn(false);
            }
          },
        });

        const width = Math.round(
          Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, el.getBoundingClientRect().width)),
        );
        el.replaceChildren();
        gis.renderButton(el, {
          type: 'standard',
          theme: 'outline',
          size: 'large',
          text: 'continue_with',
          shape: 'pill',
          logo_alignment: 'center',
          width,
          locale: 'pt-BR',
        });
        setState('ready');
      } catch {
        if (!cancelled) setState('failed');
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [signInWithGoogleIdToken]);

  if (state === 'failed') return <>{fallback}</>;

  return (
    <div className="relative">
      {state === 'loading' && (
        <div
          className={`absolute inset-0 ${BUTTON_HEIGHT} animate-pulse rounded-full border border-wood-bevel bg-card`}
          aria-hidden="true"
        />
      )}
      <div
        ref={container}
        className={`flex ${BUTTON_HEIGHT} w-full justify-center [color-scheme:light] ${
          signingIn ? 'pointer-events-none opacity-50' : ''
        }`}
      />
      {signingIn && (
        <div className="absolute inset-0 flex items-center justify-center" role="status">
          <Loader2 className="h-5 w-5 animate-spin text-primary" />
          <span className="sr-only">Entrando com Google…</span>
        </div>
      )}
    </div>
  );
}
