import { useState } from 'react';
import type { ElementType, ReactNode } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { toast } from 'sonner';
import { Loader2, Mail } from 'lucide-react';

import { useAuth } from '@/contexts/AuthContext';
import { traduzErroAuth } from '@/lib/authErrors';
import { GOOGLE_CLIENT_ID } from '@/lib/googleIdentity';
import { GoogleSignInButton } from '@/components/auth/GoogleSignInButton';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import junimo from '@/assets/junimo.png';

// Linha "cottage" do app: título em faixa de madeira (scroll-title), Fraunces
// (font-display), molduras de madeira (border-wood-bevel / panel-wood).
const TITLE_CLASS =
  'scroll-title mx-3 px-6 py-2 font-display text-xl font-semibold leading-tight tracking-normal sm:text-2xl';
const SUBTITLE_CLASS = 'font-display text-xl font-semibold leading-tight text-foreground';
const FIELD_CLASS = 'rounded-xl bg-background/70';
const SUBMIT_CLASS = 'w-full rounded-xl bg-gradient-farm font-semibold shadow-soft hover:brightness-110';

const emailField = z.string().min(1, 'Informe o e-mail').email('E-mail inválido');

const loginSchema = z.object({
  email: emailField,
  password: z.string().min(1, 'Informe a senha'),
});

const registerSchema = z
  .object({
    email: emailField,
    username: z
      .string()
      .min(3, 'Mínimo de 3 caracteres')
      .max(20, 'Máximo de 20 caracteres'),
    password: z.string().min(8, 'Mínimo de 8 caracteres'),
    confirmPassword: z.string().min(1, 'Confirme a senha'),
  })
  .refine((d) => d.password === d.confirmPassword, {
    path: ['confirmPassword'],
    message: 'As senhas não coincidem',
  });

const forgotSchema = z.object({ email: emailField });

type LoginValues = z.infer<typeof loginSchema>;
type RegisterValues = z.infer<typeof registerSchema>;
type ForgotValues = z.infer<typeof forgotSchema>;

export type AuthTab = 'login' | 'register';

const GoogleIcon = () => (
  <svg viewBox="0 0 24 24" className="h-4 w-4" aria-hidden="true">
    <path
      fill="#4285F4"
      d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 0 1-2.2 3.32v2.76h3.57c2.08-1.92 3.28-4.74 3.28-8.09Z"
    />
    <path
      fill="#34A853"
      d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.76c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84A11 11 0 0 0 12 23Z"
    />
    <path
      fill="#FBBC05"
      d="M5.84 14.09a6.6 6.6 0 0 1 0-4.18V7.07H2.18a11 11 0 0 0 0 9.86l3.66-2.84Z"
    />
    <path
      fill="#EA4335"
      d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84C6.71 7.31 9.14 5.38 12 5.38Z"
    />
  </svg>
);

const Field = ({
  label,
  htmlFor,
  error,
  children,
}: {
  label: string;
  htmlFor: string;
  error?: string;
  children: ReactNode;
}) => (
  <div className="space-y-2">
    <Label htmlFor={htmlFor}>{label}</Label>
    {children}
    {error && <p className="text-sm text-destructive">{error}</p>}
  </div>
);

interface AuthPanelProps {
  /** Chamado depois de entrar/criar conta sem sair da página (e-mail e senha). */
  onSuccess?: () => void;
  /** Título/descrição da tela principal (o popup troca pelo convite). */
  title?: ReactNode;
  description?: ReactNode;
  defaultTab?: AuthTab;
  /** Componentes de título/descrição: CardTitle na página, DialogTitle no popup. */
  titleAs: ElementType;
  descriptionAs: ElementType;
}

/**
 * Formulário de login/cadastro/esqueci a senha. Usado na página `/auth` e no
 * popup (`AuthDialog`) que abre por cima do chat — o visitante não perde a
 * conversa que está na tela.
 */
export function AuthPanel({
  onSuccess,
  title = 'ValleyBot',
  description = 'Seu assistente especializado em Stardew Valley',
  defaultTab = 'login',
  titleAs: Title,
  descriptionAs: Description,
}: AuthPanelProps) {
  const {
    signInWithPassword,
    signUpWithPassword,
    signInWithGoogle,
    requestPasswordReset,
    resendConfirmationEmail,
  } = useAuth();

  const [tab, setTab] = useState<AuthTab>(defaultTab);
  const [mode, setMode] = useState<'forms' | 'forgot' | 'check-email'>('forms');
  const [pendingEmail, setPendingEmail] = useState('');
  const [googleLoading, setGoogleLoading] = useState(false);

  const loginForm = useForm<LoginValues>({ resolver: zodResolver(loginSchema) });
  const registerForm = useForm<RegisterValues>({ resolver: zodResolver(registerSchema) });
  const forgotForm = useForm<ForgotValues>({ resolver: zodResolver(forgotSchema) });

  const handleGoogle = async () => {
    setGoogleLoading(true);
    try {
      await signInWithGoogle();
      // O browser é redirecionado para o Google; nada a fazer aqui.
    } catch (e) {
      toast.error(traduzErroAuth(e));
      setGoogleLoading(false);
    }
  };

  // Fluxo antigo (redireciona pelo Supabase): reserva se o script do Google
  // não carregar ou se VITE_GOOGLE_CLIENT_ID não estiver configurado.
  const legacyGoogleButton = (
    <Button
      type="button"
      variant="outline"
      className="w-full gap-2 rounded-xl border-wood-bevel bg-card py-5 font-semibold hover:bg-wood-light/40"
      onClick={handleGoogle}
      disabled={googleLoading}
    >
      {googleLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <GoogleIcon />}
      Continuar com Google
    </Button>
  );

  const onLogin = loginForm.handleSubmit(async ({ email, password }) => {
    try {
      await signInWithPassword(email, password);
      toast.success('Bem-vindo de volta!');
      onSuccess?.();
    } catch (e) {
      toast.error(traduzErroAuth(e));
    }
  });

  const onRegister = registerForm.handleSubmit(async ({ email, username, password }) => {
    try {
      const { needsEmailConfirmation } = await signUpWithPassword({
        email,
        username,
        password,
      });
      if (needsEmailConfirmation) {
        setPendingEmail(email);
        setMode('check-email');
      } else {
        toast.success('Conta criada!');
        onSuccess?.();
      }
    } catch (e) {
      toast.error(traduzErroAuth(e));
    }
  });

  const onForgot = forgotForm.handleSubmit(async ({ email }) => {
    try {
      await requestPasswordReset(email);
      toast.success(
        'Se existir uma conta com esse e-mail, enviamos um link de redefinição.',
      );
      setMode('forms');
    } catch (e) {
      toast.error(traduzErroAuth(e));
    }
  });

  const handleResend = async () => {
    try {
      await resendConfirmationEmail(pendingEmail);
      toast.success('E-mail de confirmação reenviado.');
    } catch (e) {
      toast.error(traduzErroAuth(e));
    }
  };

  if (mode === 'check-email') {
    return (
      <div className="space-y-4">
        <div className="space-y-1.5 text-center">
          <div className="mx-auto mb-2 flex h-12 w-12 items-center justify-center rounded-full bg-primary/10">
            <Mail className="h-6 w-6 text-primary" />
          </div>
          <Title className={SUBTITLE_CLASS}>
            Confirme seu e-mail
          </Title>
          <Description className="text-sm text-muted-foreground">
            Enviamos um link para <strong>{pendingEmail}</strong>. Clique nele para ativar
            sua conta e entrar — sua conversa vai junto.
          </Description>
        </div>
        <div className="space-y-3">
          <Button variant="outline" className="w-full" onClick={handleResend}>
            Reenviar e-mail
          </Button>
          <Button
            variant="ghost"
            className="w-full"
            onClick={() => {
              setMode('forms');
              setTab('login');
            }}
          >
            Voltar ao login
          </Button>
        </div>
      </div>
    );
  }

  if (mode === 'forgot') {
    return (
      <div className="space-y-4">
        <div className="space-y-1.5 text-center">
          <Title className={SUBTITLE_CLASS}>
            Redefinir senha
          </Title>
          <Description className="text-sm text-muted-foreground">
            Informe seu e-mail e enviaremos um link para criar uma nova senha.
          </Description>
        </div>
        <form onSubmit={onForgot} className="space-y-4" noValidate>
          <Field
            label="E-mail"
            htmlFor="forgot-email"
            error={forgotForm.formState.errors.email?.message}
          >
            <Input
              className={FIELD_CLASS}
              id="forgot-email"
              type="email"
              autoComplete="email"
              {...forgotForm.register('email')}
            />
          </Field>
          <Button
            type="submit"
            className={SUBMIT_CLASS}
            disabled={forgotForm.formState.isSubmitting}
          >
            {forgotForm.formState.isSubmitting ? 'Enviando...' : 'Enviar link'}
          </Button>
          <Button
            type="button"
            variant="ghost"
            className="w-full"
            onClick={() => setMode('forms')}
          >
            Voltar
          </Button>
        </form>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="space-y-3 text-center">
        <div className="mx-auto mb-3 flex h-16 w-16 items-center justify-center rounded-full bg-card shadow-glow">
          <img src={junimo} alt="" className="h-11 w-11 object-contain animate-bounce-soft" />
        </div>
        <Title className={TITLE_CLASS}>{title}</Title>
        <Description className="text-sm text-muted-foreground">{description}</Description>
      </div>

      {GOOGLE_CLIENT_ID ? (
        <GoogleSignInButton onSuccess={onSuccess} fallback={legacyGoogleButton} />
      ) : (
        legacyGoogleButton
      )}

      <div className="relative">
        <div className="absolute inset-0 flex items-center">
          <span className="w-full border-t" />
        </div>
        <div className="relative flex justify-center text-xs uppercase">
          <span className="bg-card px-2 text-muted-foreground">ou</span>
        </div>
      </div>

      <Tabs value={tab} onValueChange={(v) => setTab(v as AuthTab)}>
        <TabsList className="panel-wood grid h-auto w-full grid-cols-2 rounded-xl p-1.5">
          {(
            [
              ['login', 'Entrar'],
              ['register', 'Criar conta'],
            ] as const
          ).map(([value, label]) => (
            <TabsTrigger
              key={value}
              value={value}
              className="rounded-lg font-display font-semibold text-wood-ink/80 data-[state=active]:bg-card data-[state=active]:text-foreground data-[state=active]:shadow-soft"
            >
              {label}
            </TabsTrigger>
          ))}
        </TabsList>

        <TabsContent value="login" className="mt-4">
          <form onSubmit={onLogin} className="space-y-4" noValidate>
            <Field
              label="E-mail"
              htmlFor="login-email"
              error={loginForm.formState.errors.email?.message}
            >
              <Input
                className={FIELD_CLASS}
                id="login-email"
                type="email"
                autoComplete="email"
                {...loginForm.register('email')}
              />
            </Field>
            <Field
              label="Senha"
              htmlFor="login-password"
              error={loginForm.formState.errors.password?.message}
            >
              <Input
                className={FIELD_CLASS}
                id="login-password"
                type="password"
                autoComplete="current-password"
                {...loginForm.register('password')}
              />
            </Field>
            <button
              type="button"
              className="text-sm text-primary hover:underline"
              onClick={() => setMode('forgot')}
            >
              Esqueci minha senha
            </button>
            <Button
              type="submit"
              className={SUBMIT_CLASS}
              disabled={loginForm.formState.isSubmitting}
            >
              {loginForm.formState.isSubmitting ? 'Entrando...' : 'Entrar'}
            </Button>
          </form>
        </TabsContent>

        <TabsContent value="register" className="mt-4">
          <form onSubmit={onRegister} className="space-y-4" noValidate>
            <Field
              label="E-mail"
              htmlFor="reg-email"
              error={registerForm.formState.errors.email?.message}
            >
              <Input
                className={FIELD_CLASS}
                id="reg-email"
                type="email"
                autoComplete="email"
                {...registerForm.register('email')}
              />
            </Field>
            <Field
              label="Nome de usuário"
              htmlFor="reg-username"
              error={registerForm.formState.errors.username?.message}
            >
              <Input
                className={FIELD_CLASS}
                id="reg-username"
                type="text"
                autoComplete="username"
                {...registerForm.register('username')}
              />
            </Field>
            <Field
              label="Senha"
              htmlFor="reg-password"
              error={registerForm.formState.errors.password?.message}
            >
              <Input
                className={FIELD_CLASS}
                id="reg-password"
                type="password"
                autoComplete="new-password"
                {...registerForm.register('password')}
              />
            </Field>
            <Field
              label="Confirmar senha"
              htmlFor="reg-confirm"
              error={registerForm.formState.errors.confirmPassword?.message}
            >
              <Input
                className={FIELD_CLASS}
                id="reg-confirm"
                type="password"
                autoComplete="new-password"
                {...registerForm.register('confirmPassword')}
              />
            </Field>
            <Button
              type="submit"
              className={SUBMIT_CLASS}
              disabled={registerForm.formState.isSubmitting}
            >
              {registerForm.formState.isSubmitting ? 'Criando conta...' : 'Criar conta'}
            </Button>
          </form>
        </TabsContent>
      </Tabs>
    </div>
  );
}
