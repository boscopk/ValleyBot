import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { toast } from 'sonner';
import { Loader2 } from 'lucide-react';

import { supabase } from '@/integrations/supabase/client';
import { useAuth } from '@/contexts/AuthContext';
import { traduzErroAuth } from '@/lib/authErrors';
import { confirmPathFor } from '@/lib/emailLink';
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

const schema = z
  .object({
    password: z.string().min(8, 'Mínimo de 8 caracteres'),
    confirmPassword: z.string().min(1, 'Confirme a senha'),
  })
  .refine((d) => d.password === d.confirmPassword, {
    path: ['confirmPassword'],
    message: 'As senhas não coincidem',
  });

type Values = z.infer<typeof schema>;
type Status = 'checking' | 'ready' | 'invalid';

const ResetPassword = () => {
  const navigate = useNavigate();
  const { updatePassword } = useAuth();
  const [status, setStatus] = useState<Status>('checking');
  const { register, handleSubmit, formState } = useForm<Values>({
    resolver: zodResolver(schema),
  });

  useEffect(() => {
    // Link novo de e-mail (`token_hash`): o código é usado em /auth/confirm,
    // que volta pra cá já com a sessão.
    const confirmPath = confirmPathFor(window.location.search);
    if (confirmPath) {
      navigate(confirmPath, { replace: true });
      return;
    }

    let settled = false;
    const markReady = () => {
      if (settled) return;
      settled = true;
      setStatus('ready');
    };

    // O link de recuperação traz um `?code=` que o cliente troca por uma
    // sessão temporária (detectSessionInUrl). Esperamos ela aparecer.
    supabase.auth.getSession().then(({ data }) => {
      if (data.session) markReady();
    });

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, session) => {
      if (session) markReady();
    });

    const timeout = setTimeout(() => {
      if (!settled) setStatus('invalid');
    }, 8000);

    return () => {
      subscription.unsubscribe();
      clearTimeout(timeout);
    };
  }, [navigate]);

  const onSubmit = handleSubmit(async ({ password }) => {
    try {
      await updatePassword(password);
      toast.success('Senha atualizada! Você já está conectado.');
      navigate('/', { replace: true });
    } catch (e) {
      toast.error(traduzErroAuth(e));
    }
  });

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-sky p-4">
      <Card className="w-full max-w-md">
        <CardHeader className="text-center">
          <CardTitle>Nova senha</CardTitle>
          <CardDescription>
            {status === 'invalid'
              ? 'Link inválido ou expirado. Solicite a redefinição novamente.'
              : 'Escolha uma nova senha para sua conta.'}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {status === 'checking' && (
            <div className="flex justify-center py-6">
              <Loader2 className="h-6 w-6 animate-spin text-primary" />
            </div>
          )}

          {status === 'invalid' && (
            <Button
              className="w-full"
              onClick={() => navigate('/auth', { replace: true })}
            >
              Voltar ao login
            </Button>
          )}

          {status === 'ready' && (
            <form onSubmit={onSubmit} className="space-y-4" noValidate>
              <div className="space-y-2">
                <Label htmlFor="new-password">Nova senha</Label>
                <Input
                  id="new-password"
                  type="password"
                  autoComplete="new-password"
                  {...register('password')}
                />
                {formState.errors.password && (
                  <p className="text-sm text-destructive">
                    {formState.errors.password.message}
                  </p>
                )}
              </div>
              <div className="space-y-2">
                <Label htmlFor="new-confirm">Confirmar senha</Label>
                <Input
                  id="new-confirm"
                  type="password"
                  autoComplete="new-password"
                  {...register('confirmPassword')}
                />
                {formState.errors.confirmPassword && (
                  <p className="text-sm text-destructive">
                    {formState.errors.confirmPassword.message}
                  </p>
                )}
              </div>
              <Button
                type="submit"
                className="w-full bg-gradient-farm"
                disabled={formState.isSubmitting}
              >
                {formState.isSubmitting ? 'Salvando...' : 'Salvar nova senha'}
              </Button>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
};

export default ResetPassword;
