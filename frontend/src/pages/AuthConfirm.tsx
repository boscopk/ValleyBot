import { useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { Loader2, MailCheck } from 'lucide-react';

import { supabase } from '@/integrations/supabase/client';
import { readEmailLink } from '@/lib/emailLink';
import { Button } from '@/components/ui/button';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';

type Status = 'idle' | 'working' | 'failed';

/**
 * Destino dos links de e-mail (ver `lib/emailLink.ts`). O código só é usado
 * quando a pessoa aperta o botão — abrir a página não gasta nada.
 */
const AuthConfirm = () => {
  const navigate = useNavigate();
  const { search } = useLocation();
  const link = readEmailLink(search);
  const isRecovery = link?.type === 'recovery';
  const [status, setStatus] = useState<Status>(link ? 'idle' : 'failed');

  const confirm = async () => {
    if (!link) return;
    setStatus('working');
    const { error } = await supabase.auth.verifyOtp({
      token_hash: link.tokenHash,
      type: link.type,
    });
    if (error) {
      setStatus('failed');
      return;
    }
    if (isRecovery) {
      navigate('/auth/reset-password', { replace: true });
    } else {
      toast.success('E-mail confirmado! Você já está conectado.');
      navigate('/', { replace: true });
    }
  };

  const title = isRecovery ? 'Redefinir senha' : 'Confirmar e-mail';

  if (status === 'failed') {
    return (
      <Shell
        title={isRecovery ? 'Link de redefinição inválido' : 'Link já usado ou expirado'}
        description={
          isRecovery
            ? 'Esse link já foi usado ou expirou. Peça a redefinição de senha de novo na tela de login.'
            : 'Esse link já foi usado ou expirou. Se você já clicou nele antes (mesmo em outro aparelho), sua conta já está confirmada: é só entrar com seu e-mail e senha.'
        }
      >
        <Button className="w-full" onClick={() => navigate('/auth', { replace: true })}>
          {isRecovery ? 'Voltar ao login' : 'Entrar'}
        </Button>
      </Shell>
    );
  }

  return (
    <Shell
      title={title}
      description={
        isRecovery
          ? 'Toque no botão para escolher uma nova senha.'
          : 'Falta só um passo: toque no botão para ativar sua conta e entrar.'
      }
    >
      <Button className="w-full" onClick={confirm} disabled={status === 'working'}>
        {status === 'working' ? (
          <Loader2 className="h-4 w-4 animate-spin" />
        ) : isRecovery ? (
          'Continuar'
        ) : (
          'Confirmar meu e-mail'
        )}
      </Button>
    </Shell>
  );
};

const Shell = ({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children: React.ReactNode;
}) => (
  <div className="min-h-screen flex items-center justify-center bg-gradient-sky p-4">
    <Card className="w-full max-w-md">
      <CardHeader className="text-center">
        <div className="mx-auto mb-2 flex h-12 w-12 items-center justify-center rounded-full bg-primary/10">
          <MailCheck className="h-6 w-6 text-primary" />
        </div>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  </div>
);

export default AuthConfirm;
