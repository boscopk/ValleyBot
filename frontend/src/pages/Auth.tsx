import { Navigate, useLocation, useNavigate } from 'react-router-dom';

import { useAuth } from '@/contexts/AuthContext';
import { AuthPanel } from '@/components/auth/AuthPanel';
import { Card, CardContent, CardDescription, CardTitle } from '@/components/ui/card';
import farmBackground from '@/assets/farm-background.jpg';

/**
 * Página cheia de login — continua existindo pra links diretos e pro
 * ProtectedRoute. Dentro do app, "Entrar" abre o popup (`AuthDialog`).
 */
const Auth = () => {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const from =
    (location.state as { from?: { pathname?: string } } | null)?.from?.pathname ?? '/';

  if (!isLoading && isAuthenticated) {
    return <Navigate to={from} replace />;
  }

  return (
    <div className="relative min-h-screen flex items-center justify-center overflow-hidden bg-gradient-sky p-4">
      {/* Mesmo fundo do chat: fazenda bem apagada + textura de papel. */}
      <div
        className="absolute inset-0 opacity-10 bg-cover bg-center bg-no-repeat"
        style={{ backgroundImage: `url(${farmBackground})` }}
      />
      <div className="absolute inset-0 bg-paper-grain" />
      <Card className="relative w-full max-w-md border-wood-bevel bg-card texture-paper shadow-soft">
        <CardContent className="pt-6">
          <AuthPanel
            titleAs={CardTitle}
            descriptionAs={CardDescription}
            onSuccess={() => navigate(from, { replace: true })}
          />
        </CardContent>
      </Card>
    </div>
  );
};

export default Auth;
