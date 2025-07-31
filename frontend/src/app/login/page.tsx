'use client';

import { useState } from 'react';
import Image from 'next/image';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import styles from './login.module.css';

export default function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');
  const router = useRouter();

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setError('');

    try {
      const response = await fetch('http://localhost:5000/auth/login', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
        },
        body: new URLSearchParams({
          'username': email, // OAuth2 usa username para o email
          'password': password,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || 'Erro ao fazer login');
      }

      // Salvar token no localStorage
      localStorage.setItem('token', data.access_token);
      localStorage.setItem('token_type', data.token_type);

      // Redirecionar para a página principal
      router.push('/');
    } catch (error: any) {
      setError(error.message || 'Erro ao fazer login');
    } finally {
      setIsLoading(false);
    }
  };

  const handleGoogleLogin = () => {
    // Implementar autenticação com Google
    // Esta é uma implementação simulada
    setError('Autenticação com Google será implementada em breve');
  };

  return (
    <div className={styles.container}>
      <div className={styles.loginCard}>
        <div className={styles.logoContainer}>
          <Image
            src="/images/junimo.png"
            alt="Valley Bot Logo"
            width={80}
            height={80}
            className={styles.logo}
          />
          <h1 className={styles.title}>Valley Bot</h1>
        </div>

        <h2 className={styles.subtitle}>Faça login para continuar</h2>

        {error && <div className={styles.errorMessage}>{error}</div>}

        <form onSubmit={handleLogin} className={styles.form}>
          <div className={styles.inputGroup}>
            <label htmlFor="email">Email</label>
            <input
              type="email"
              id="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              placeholder="seu@email.com"
              className={styles.input}
            />
          </div>

          <div className={styles.inputGroup}>
            <label htmlFor="password">Senha</label>
            <input
              type="password"
              id="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              placeholder="Sua senha"
              className={styles.input}
            />
          </div>

          <button 
            type="submit" 
            className={styles.loginButton}
            disabled={isLoading}
          >
            {isLoading ? 'Entrando...' : 'Entrar'}
          </button>
        </form>

        <div className={styles.divider}>
          <span>ou</span>
        </div>

        <button 
          onClick={handleGoogleLogin} 
          className={styles.googleButton}
          disabled={isLoading}
        >
          <Image
            src="/images/google-logo.png"
            alt="Google"
            width={20}
            height={20}
          />
          <span>Continuar com Google</span>
        </button>

        <p className={styles.registerText}>
          Não tem uma conta? <Link href="/register" className={styles.registerLink}>Registre-se</Link>
        </p>
      </div>

      <div className={styles.farmBackground}>
        <div className={styles.farmOverlay}></div>
      </div>
    </div>
  );
}
