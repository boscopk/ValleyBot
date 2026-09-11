import { useState } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { toast } from 'sonner';
import { Loader2, Mail } from 'lucide-react';

import { useAuth } from '@/contexts/AuthContext';
import { traduzErroAuth } from '@/lib/authErrors';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';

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
  children: React.ReactNode;
}) => (
  <div className="space-y-2">
    <Label htmlFor={htmlFor}>{label}</Label>
    {children}
    {error && <p className="text-sm text-destructive">{error}</p>}
  </div>
);

const Shell = ({ children }: { children: React.ReactNode }) => (
  <div className="min-h-screen flex items-center justify-center bg-gradient-sky p-4">
    <Card className="w-full max-w-md">{children}</Card>
  </div>
);

const Auth = () => {
  const {
    isAuthenticated,
    isLoading,
    signInWithPassword,
    signUpWithPassword,
    signInWithGoogle,
    requestPasswordReset,
    resendConfirmationEmail,
  } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const from =
    (location.state as { from?: { pathname?: string } } | null)?.from?.pathname ?? '/';

  const [tab, setTab] = useState<'login' | 'register'>('login');
  const [mode, setMode] = useState<'forms' | 'forgot' | 'check-email'>('forms');
  const [pendingEmail, setPendingEmail] = useState('');
  const [googleLoading, setGoogleLoading] = useState(false);

  const loginForm = useForm<LoginValues>({ resolver: zodResolver(loginSchema) });
  const registerForm = useForm<RegisterValues>({ resolver: zodResolver(registerSchema) });
  const forgotForm = useForm<ForgotValues>({ resolver: zodResolver(forgotSchema) });

  if (!isLoading && isAuthenticated) {
    return <Navigate to={from} replace />;
  }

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

  const onLogin = loginForm.handleSubmit(async ({ email, password }) => {
    try {
      await signInWithPassword(email, password);
      toast.success('Bem-vindo de volta!');
      navigate(from, { replace: true });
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
        navigate(from, { replace: true });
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
      <Shell>
        <CardHeader className="text-center">
          <div className="mx-auto mb-2 flex h-12 w-12 items-center justify-center rounded-full bg-primary/10">
            <Mail className="h-6 w-6 text-primary" />
          </div>
          <CardTitle>Confirme seu e-mail</CardTitle>
          <CardDescription>
            Enviamos um link para <strong>{pendingEmail}</strong>. Clique nele para ativar
            sua conta e entrar.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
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
        </CardContent>
      </Shell>
    );
  }

  if (mode === 'forgot') {
    return (
      <Shell>
        <CardHeader className="text-center">
          <CardTitle>Redefinir senha</CardTitle>
          <CardDescription>
            Informe seu e-mail e enviaremos um link para criar uma nova senha.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={onForgot} className="space-y-4" noValidate>
            <Field
              label="E-mail"
              htmlFor="forgot-email"
              error={forgotForm.formState.errors.email?.message}
            >
              <Input
                id="forgot-email"
                type="email"
                autoComplete="email"
                {...forgotForm.register('email')}
              />
            </Field>
            <Button
              type="submit"
              className="w-full bg-gradient-farm"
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
        </CardContent>
      </Shell>
    );
  }

  return (
    <Shell>
      <CardHeader className="text-center">
        <CardTitle className="text-2xl font-bold text-primary">ValleyBot</CardTitle>
        <CardDescription>Seu assistente especializado em Stardew Valley</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <Button
          type="button"
          variant="outline"
          className="w-full gap-2"
          onClick={handleGoogle}
          disabled={googleLoading}
        >
          {googleLoading ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <GoogleIcon />
          )}
          Continuar com Google
        </Button>

        <div className="relative">
          <div className="absolute inset-0 flex items-center">
            <span className="w-full border-t" />
          </div>
          <div className="relative flex justify-center text-xs uppercase">
            <span className="bg-card px-2 text-muted-foreground">ou</span>
          </div>
        </div>

        <Tabs value={tab} onValueChange={(v) => setTab(v as 'login' | 'register')}>
          <TabsList className="grid w-full grid-cols-2">
            <TabsTrigger value="login">Entrar</TabsTrigger>
            <TabsTrigger value="register">Criar conta</TabsTrigger>
          </TabsList>

          <TabsContent value="login">
            <form onSubmit={onLogin} className="space-y-4" noValidate>
              <Field
                label="E-mail"
                htmlFor="login-email"
                error={loginForm.formState.errors.email?.message}
              >
                <Input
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
                className="w-full bg-gradient-farm"
                disabled={loginForm.formState.isSubmitting}
              >
                {loginForm.formState.isSubmitting ? 'Entrando...' : 'Entrar'}
              </Button>
            </form>
          </TabsContent>

          <TabsContent value="register">
            <form onSubmit={onRegister} className="space-y-4" noValidate>
              <Field
                label="E-mail"
                htmlFor="reg-email"
                error={registerForm.formState.errors.email?.message}
              >
                <Input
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
                  id="reg-confirm"
                  type="password"
                  autoComplete="new-password"
                  {...registerForm.register('confirmPassword')}
                />
              </Field>
              <Button
                type="submit"
                className="w-full bg-gradient-farm"
                disabled={registerForm.formState.isSubmitting}
              >
                {registerForm.formState.isSubmitting ? 'Criando conta...' : 'Criar conta'}
              </Button>
            </form>
          </TabsContent>
        </Tabs>
      </CardContent>
    </Shell>
  );
};

export default Auth;
