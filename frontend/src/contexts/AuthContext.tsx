import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import type { Session } from '@supabase/supabase-js';
import { supabase } from '@/integrations/supabase/client';
import { apiService, User } from '@/services/api';

const redirectTo = (path: string) => `${window.location.origin}${path}`;

interface SignUpParams {
  email: string;
  username: string;
  password: string;
}

interface AuthContextValue {
  /** Sessão do Supabase (ou null). Fonte da verdade do "está logado?". */
  session: Session | null;
  /** Perfil da aplicação (GET /api/v1/auth/me). Pode estar null enquanto carrega. */
  user: User | null;
  /** true só durante a resolução inicial da sessão. */
  isLoading: boolean;
  isAuthenticated: boolean;

  signInWithPassword: (email: string, password: string) => Promise<void>;
  signUpWithPassword: (
    params: SignUpParams,
  ) => Promise<{ needsEmailConfirmation: boolean }>;
  signInWithGoogle: () => Promise<void>;
  /** Login com o ID token do botão oficial do Google (sem sair do site). */
  signInWithGoogleIdToken: (token: string, nonce: string) => Promise<void>;
  signOut: () => Promise<void>;
  resendConfirmationEmail: (email: string) => Promise<void>;
  requestPasswordReset: (email: string) => Promise<void>;
  updatePassword: (newPassword: string) => Promise<void>;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const useAuth = () => {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth deve ser usado dentro de AuthProvider');
  }
  return ctx;
};

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [session, setSession] = useState<Session | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const loadProfile = useCallback(async (activeSession: Session | null) => {
    if (!activeSession) {
      setUser(null);
      return;
    }

    try {
      const profile = await apiService.getCurrentUser();

      // Primeiro login com Google: adota a foto da conta Google se o perfil
      // ainda não tiver avatar próprio.
      const meta = activeSession.user.user_metadata ?? {};
      const googleAvatar =
        (meta.avatar_url as string | undefined) ?? (meta.picture as string | undefined);

      if (!profile.avatar_url && googleAvatar) {
        try {
          setUser(await apiService.updateProfile({ avatar_url: googleAvatar }));
          return;
        } catch {
          // se o PUT falhar, segue com o perfil como veio
        }
      }

      setUser(profile);
    } catch {
      setUser(null);
    }
  }, []);

  useEffect(() => {
    let mounted = true;

    supabase.auth.getSession().then(async ({ data }) => {
      if (!mounted) return;
      setSession(data.session);
      await loadProfile(data.session);
      if (mounted) setIsLoading(false);
    });

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event, nextSession) => {
      if (!mounted) return;
      setSession(nextSession);

      if (event === 'SIGNED_OUT') {
        setUser(null);
        return;
      }

      if (
        event === 'SIGNED_IN' ||
        event === 'TOKEN_REFRESHED' ||
        event === 'USER_UPDATED'
      ) {
        // Adiado pra fora do callback: chamar o cliente do Supabase de dentro
        // do listener pode travar (ele segura um lock durante a notificação).
        setTimeout(() => {
          if (mounted) void loadProfile(nextSession);
        }, 0);
      }
    });

    return () => {
      mounted = false;
      subscription.unsubscribe();
    };
  }, [loadProfile]);

  const signInWithPassword = useCallback(async (email: string, password: string) => {
    const { error } = await supabase.auth.signInWithPassword({ email, password });
    if (error) throw error;
  }, []);

  const signUpWithPassword = useCallback(
    async ({ email, username, password }: SignUpParams) => {
      const { data, error } = await supabase.auth.signUp({
        email,
        password,
        options: {
          data: { username },
          emailRedirectTo: redirectTo('/auth/callback'),
        },
      });
      if (error) throw error;
      // Com "Confirm email" ligado no Supabase, não vem sessão: o usuário
      // precisa clicar no link enviado por e-mail.
      return { needsEmailConfirmation: !data.session };
    },
    [],
  );

  const signInWithGoogle = useCallback(async () => {
    const { error } = await supabase.auth.signInWithOAuth({
      provider: 'google',
      options: {
        redirectTo: redirectTo('/auth/callback'),
        queryParams: { access_type: 'offline', prompt: 'consent' },
      },
    });
    if (error) throw error;
  }, []);

  const signInWithGoogleIdToken = useCallback(async (token: string, nonce: string) => {
    const { error } = await supabase.auth.signInWithIdToken({ provider: 'google', token, nonce });
    if (error) throw error;
  }, []);

  const signOut = useCallback(async () => {
    await supabase.auth.signOut();
    setSession(null);
    setUser(null);
  }, []);

  const resendConfirmationEmail = useCallback(async (email: string) => {
    const { error } = await supabase.auth.resend({
      type: 'signup',
      email,
      options: { emailRedirectTo: redirectTo('/auth/callback') },
    });
    if (error) throw error;
  }, []);

  const requestPasswordReset = useCallback(async (email: string) => {
    const { error } = await supabase.auth.resetPasswordForEmail(email, {
      redirectTo: redirectTo('/auth/reset-password'),
    });
    if (error) throw error;
  }, []);

  const updatePassword = useCallback(async (newPassword: string) => {
    const { error } = await supabase.auth.updateUser({ password: newPassword });
    if (error) throw error;
  }, []);

  const refreshProfile = useCallback(async () => {
    const { data } = await supabase.auth.getSession();
    await loadProfile(data.session);
  }, [loadProfile]);

  const value = useMemo<AuthContextValue>(
    () => ({
      session,
      user,
      isLoading,
      isAuthenticated: !!session,
      signInWithPassword,
      signUpWithPassword,
      signInWithGoogle,
      signInWithGoogleIdToken,
      signOut,
      resendConfirmationEmail,
      requestPasswordReset,
      updatePassword,
      refreshProfile,
    }),
    [
      session,
      user,
      isLoading,
      signInWithPassword,
      signUpWithPassword,
      signInWithGoogle,
      signInWithGoogleIdToken,
      signOut,
      resendConfirmationEmail,
      requestPasswordReset,
      updatePassword,
      refreshProfile,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};
