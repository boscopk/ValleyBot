import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Loader2 } from 'lucide-react';

import { supabase } from '@/integrations/supabase/client';
import { Button } from '@/components/ui/button';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';

/** Lê um eventual erro vindo do provedor, seja na query (`?`) ou no hash (`#`). */
const readAuthError = (): string | null => {
  const query = new URLSearchParams(window.location.search);
  const hash = new URLSearchParams(window.location.hash.replace(/^#/, ''));
  return (
    query.get('error_description') ||
    query.get('error') ||
    hash.get('error_description') ||
    hash.get('error') ||
    null
  );
};

const AuthCallback = () => {
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (readAuthError()) {
      setError('O link expirou ou é inválido. Tente entrar novamente.');
      return;
    }

    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      navigate('/', { replace: true });
    };

    // `detectSessionInUrl` (client.ts) processa o `?code=` automaticamente.
    // Aqui só esperamos a sessão aparecer.
    supabase.auth.getSession().then(({ data }) => {
      if (data.session) finish();
    });

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, session) => {
      if (session) finish();
    });

    const timeout = setTimeout(() => {
      if (!done) setError('Não foi possível concluir o login. Tente novamente.');
    }, 10000);

    return () => {
      subscription.unsubscribe();
      clearTimeout(timeout);
    };
  }, [navigate]);

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-sky p-4">
        <Card className="w-full max-w-md">
          <CardHeader className="text-center">
            <CardTitle>Falha na autenticação</CardTitle>
            <CardDescription>{error}</CardDescription>
          </CardHeader>
          <CardContent>
            <Button
              className="w-full"
              onClick={() => navigate('/auth', { replace: true })}
            >
              Voltar ao login
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col items-center justify-center gap-3 bg-gradient-sky">
      <Loader2 className="h-8 w-8 animate-spin text-primary" />
      <p className="text-muted-foreground">Concluindo login...</p>
    </div>
  );
};

export default AuthCallback;
