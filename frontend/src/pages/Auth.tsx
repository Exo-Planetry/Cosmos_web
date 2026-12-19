import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Eye, EyeOff, Loader2 } from 'lucide-react';
import { ApiError, apiFetch } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import type { AuthResponse } from '../types/api';

const Auth = () => {
  const [isLogin, setIsLogin] = useState(true);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [displayName, setDisplayName] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');
  const [successMessage, setSuccessMessage] = useState('');
  const redirectTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const navigate = useNavigate();
  const { setSession } = useAuth();

  useEffect(() => {
    return () => {
      if (redirectTimer.current) clearTimeout(redirectTimer.current);
    };
  }, []);

  const toggleMode = () => {
    setIsLogin((prev) => !prev);
    setError('');
    setSuccessMessage('');
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setError('');
    setSuccessMessage('');

    const endpoint = isLogin ? '/api/auth/login' : '/api/auth/register';
    const payload = isLogin
      ? { email: email.trim(), password }
      : { email: email.trim(), password, display_name: displayName.trim() };

    try {
      const data = await apiFetch<AuthResponse>(endpoint, {
        method: 'POST',
        body: JSON.stringify(payload),
      });

      if (!data.token) {
        setError('Authentication succeeded without returning a session token.');
        return;
      }

      setSession(data.token, data.user ?? null);
      setSuccessMessage(isLogin ? 'Signed in! Redirecting…' : 'Account created! Redirecting…');
      redirectTimer.current = setTimeout(() => {
        navigate('/');
      }, 600);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError('Network error. Please check your connection and try again.');
      }
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex-1 flex flex-col items-center justify-center p-4 py-12">
      <div className="w-full max-w-md space-y-8 animate-in fade-in slide-in-from-bottom-4">
        <div className="flex flex-col items-center justify-center text-center">
          <img src="/cosmos-icon.svg" alt="COSMOS" className="h-14 w-14 rounded-2xl shadow-lg mb-4" />
          <h1 className="text-3xl font-bold tracking-tight text-foreground">
            {isLogin ? 'Welcome back' : 'Create an account'}
          </h1>
          <p className="text-muted-foreground mt-2 text-sm">
            {isLogin
              ? 'Sign in to sync your saved targets and analyses.'
              : 'Join the COSMOS exoplanet research network.'}
          </p>
        </div>

        <form
          onSubmit={handleSubmit}
          className="space-y-6 bg-card border border-border p-6 sm:p-8 rounded-2xl shadow-xl"
        >
          {error && (
            <div
              role="alert"
              className="p-3 bg-red-500/10 border border-red-500/25 text-red-600 dark:text-red-400 text-sm rounded-lg"
            >
              {error}
            </div>
          )}
          {successMessage && (
            <div
              role="status"
              className="p-3 bg-emerald-500/10 border border-emerald-500/25 text-emerald-600 dark:text-emerald-400 text-sm rounded-lg"
            >
              {successMessage}
            </div>
          )}

          <div className="space-y-4">
            {!isLogin && (
              <div>
                <label
                  htmlFor="auth-display-name"
                  className="text-sm font-medium text-muted-foreground block mb-1.5"
                >
                  Display Name
                </label>
                <input
                  id="auth-display-name"
                  type="text"
                  required
                  autoComplete="name"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  className="w-full h-10 rounded-lg border border-border bg-muted/40 px-3 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring transition-all"
                  placeholder="Carl Sagan"
                />
              </div>
            )}

            <div>
              <label
                htmlFor="auth-email"
                className="text-sm font-medium text-muted-foreground block mb-1.5"
              >
                Email address
              </label>
              <input
                id="auth-email"
                type="email"
                required
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full h-10 rounded-lg border border-border bg-muted/40 px-3 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring transition-all"
                placeholder="astronomer@example.com"
              />
            </div>

            <div>
              <label
                htmlFor="auth-password"
                className="text-sm font-medium text-muted-foreground block mb-1.5"
              >
                Password
              </label>
              <div className="relative">
                <input
                  id="auth-password"
                  type={showPassword ? 'text' : 'password'}
                  required
                  minLength={isLogin ? 1 : 8}
                  autoComplete={isLogin ? 'current-password' : 'new-password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full h-10 rounded-lg border border-border bg-muted/40 pl-3 pr-10 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring transition-all"
                  placeholder={isLogin ? '••••••••' : 'At least 8 characters'}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute right-2 top-2 p-1 text-muted-foreground hover:text-foreground transition-colors"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>
          </div>

          <button
            type="submit"
            disabled={isLoading}
            className="w-full h-10 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-medium flex items-center justify-center gap-2 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {isLoading && <Loader2 className="h-4 w-4 animate-spin" />}
            {isLogin ? 'Sign In' : 'Create Account'}
            {!isLoading && <ArrowRight className="h-4 w-4" />}
          </button>

          <div className="text-center text-sm text-muted-foreground">
            {isLogin ? "Don't have an account? " : 'Already have an account? '}
            <button
              type="button"
              onClick={toggleMode}
              className="text-blue-600 dark:text-blue-400 hover:underline font-medium transition-colors"
            >
              {isLogin ? 'Sign up' : 'Sign in'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default Auth;
