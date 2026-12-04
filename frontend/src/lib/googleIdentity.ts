/**
 * Login do Google pelo próprio site (Google Identity Services).
 *
 * Por quê: no fluxo antigo (`supabase.auth.signInWithOAuth`) quem pede o login
 * pro Google é o Supabase, então a tela do Google mostra "Prosseguir para
 * <projeto>.supabase.co". Aqui o botão oficial do Google roda na nossa página,
 * devolve um ID token e o front entrega pro Supabase com `signInWithIdToken` —
 * o Google mostra "Prosseguir para valleybot.com.br" e a pessoa nem sai do site.
 *
 * Exige o domínio em "Origens JavaScript autorizadas" do cliente OAuth no
 * Google Cloud. O fluxo antigo continua como reserva (script bloqueado etc).
 */

const SCRIPT_SRC = 'https://accounts.google.com/gsi/client';
const LOAD_TIMEOUT_MS = 8000;

export const GOOGLE_CLIENT_ID = (import.meta.env.VITE_GOOGLE_CLIENT_ID ?? '').trim();

export interface GoogleCredentialResponse {
  credential: string;
}

interface GoogleButtonOptions {
  type?: 'standard' | 'icon';
  theme?: 'outline' | 'filled_blue' | 'filled_black';
  size?: 'large' | 'medium' | 'small';
  text?: 'signin_with' | 'signup_with' | 'continue_with' | 'signin';
  shape?: 'rectangular' | 'pill' | 'circle' | 'square';
  logo_alignment?: 'left' | 'center';
  width?: number;
  locale?: string;
}

interface GoogleAccountsId {
  initialize: (config: {
    client_id: string;
    callback: (response: GoogleCredentialResponse) => void;
    nonce?: string;
    ux_mode?: 'popup' | 'redirect';
    context?: 'signin' | 'signup' | 'use';
    auto_select?: boolean;
    cancel_on_tap_outside?: boolean;
    itp_support?: boolean;
  }) => void;
  renderButton: (parent: HTMLElement, options: GoogleButtonOptions) => void;
  cancel: () => void;
}

declare global {
  interface Window {
    google?: { accounts?: { id?: GoogleAccountsId } };
  }
}

let loading: Promise<GoogleAccountsId> | null = null;

/** Carrega o script do Google uma vez (sob demanda). Rejeita se não vier em 8s. */
export function loadGoogleIdentity(): Promise<GoogleAccountsId> {
  if (!GOOGLE_CLIENT_ID) return Promise.reject(new Error('VITE_GOOGLE_CLIENT_ID não definido'));
  const ready = window.google?.accounts?.id;
  if (ready) return Promise.resolve(ready);
  if (loading) return loading;

  loading = new Promise<GoogleAccountsId>((resolve, reject) => {
    const fail = (why: string) => {
      loading = null; // deixa tentar de novo na próxima abertura do popup
      reject(new Error(why));
    };
    const timer = window.setTimeout(() => fail('timeout'), LOAD_TIMEOUT_MS);

    const script = document.createElement('script');
    script.src = SCRIPT_SRC;
    script.async = true;
    script.defer = true;
    script.onload = () => {
      window.clearTimeout(timer);
      const id = window.google?.accounts?.id;
      if (id) resolve(id);
      else fail('script sem google.accounts.id');
    };
    script.onerror = () => {
      window.clearTimeout(timer);
      script.remove();
      fail('script bloqueado');
    };
    document.head.appendChild(script);
  });
  return loading;
}

/**
 * Nonce contra reaproveitamento do token: o Google recebe o hash (vai dentro
 * do ID token), o Supabase recebe o valor cru e confere se bate.
 */
export async function createNonce(): Promise<{ raw: string; hashed: string }> {
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  const raw = btoa(String.fromCharCode(...bytes)).replace(/[+/=]/g, '');
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(raw));
  const hashed = Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('');
  return { raw, hashed };
}
