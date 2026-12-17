import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { KeyRound, ShieldCheck, Sparkles, UserPlus } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../api';
import { Card } from '../components/ui/Primitives';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import type { AuthUser } from '../types';

export const LoginPage: React.FC = () => {
  const { login, register, demoLogin, demoMode } = useAuth();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [loading, setLoading] = useState(false);
  const [demoAccounts, setDemoAccounts] = useState<AuthUser[]>([]);
  const navigate = useNavigate();

  useEffect(() => {
    if (demoMode) {
      api.getDemoAccounts().then(setDemoAccounts).catch(() => {});
    }
  }, [demoMode]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const user =
        mode === 'login' ? await login(email, password) : await register(email, fullName, password);
      toast.success(`Signed in as ${user.full_name}`);
      navigate(user.role === 'citizen' ? '/' : '/staff/dashboard');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Authentication failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto px-4 py-10 grid grid-cols-1 md:grid-cols-12 gap-6 items-start">
      <Card className="md:col-span-6 p-6 space-y-5">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-bold">{mode === 'login' ? 'Sign in to CivicFlow' : 'Create Citizen Account'}</h1>
          <button
            type="button"
            onClick={() => setMode((m) => (m === 'login' ? 'register' : 'login'))}
            className="text-xs text-[var(--cf-blue)] font-medium hover:underline cursor-pointer"
          >
            {mode === 'login' ? 'Register as citizen' : 'Back to sign in'}
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === 'register' && (
            <div>
              <label className="block text-xs font-medium mb-1">Full Name</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Aarav Mehta"
                className="w-full rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] px-3 py-2 text-sm"
              />
            </div>
          )}
          <div>
            <label className="block text-xs font-medium mb-1">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@example.com"
              className="w-full rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Password</label>
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Minimum 8 characters"
              className="w-full rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] px-3 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full inline-flex items-center justify-center gap-2 py-2.5 rounded-lg bg-[var(--cf-blue)] text-white text-sm font-semibold cursor-pointer"
          >
            {mode === 'login' ? <KeyRound className="w-4 h-4" /> : <UserPlus className="w-4 h-4" />}
            {loading ? 'Authenticating...' : mode === 'login' ? 'Sign In' : 'Create Citizen Account'}
          </button>
        </form>
        <p className="text-[11px] text-[var(--cf-text-muted)]">
          Passwords are hashed with Argon2id and sessions use HttpOnly cookies with CSRF protection. Public registration creates Citizen accounts only.
        </p>
      </Card>

      {demoMode && (
        <Card className="md:col-span-6 p-6 space-y-4 border-amber-200 dark:border-amber-900">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-amber-600" />
            <h2 className="text-base font-semibold">University Evaluation Demo Accounts</h2>
          </div>
          <p className="text-xs text-[var(--cf-text-muted)]">
            Active only in <code className="px-1 py-0.5 rounded bg-slate-100 dark:bg-slate-800">DEMO_MODE</code>. Selecting an account issues a real server-side HttpOnly session cookie.
          </p>
          <div className="space-y-2">
            {demoAccounts.map((acc) => (
              <button
                key={acc.email}
                type="button"
                onClick={async () => {
                  const u = await demoLogin(acc.email);
                  toast.success(`Signed in as ${u.full_name}`);
                  navigate(u.role === 'citizen' ? '/' : '/staff/dashboard');
                }}
                className="w-full text-left rounded-lg border border-[var(--cf-border)] p-3 hover:border-[var(--cf-blue)] transition flex items-center justify-between gap-2 cursor-pointer"
              >
                <div>
                  <div className="text-xs font-semibold">{acc.full_name}</div>
                  <div className="text-[11px] text-[var(--cf-text-muted)] mono-num">{acc.email}</div>
                </div>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase bg-slate-100 dark:bg-slate-800">
                  {acc.role.replace('_', ' ')}
                </span>
              </button>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
};

export const ProfilePage: React.FC = () => {
  const { user } = useAuth();
  const { theme, toggleTheme, reducedMotion, toggleReducedMotion, fontScale, toggleFontScale } = useTheme();

  return (
    <div className="max-w-3xl mx-auto px-4 py-8 space-y-6">
      <h1 className="text-2xl font-bold tracking-tight">Profile & Accessibility</h1>
      {user && (
        <Card className="p-6 space-y-2 text-sm">
          <div className="flex items-center gap-2 font-semibold">
            <ShieldCheck className="w-4 h-4 text-[var(--cf-teal)]" />
            {user.full_name}
          </div>
          <div className="text-xs text-[var(--cf-text-muted)]">Email: {user.email}</div>
          <div className="text-xs text-[var(--cf-text-muted)] capitalize">Role: {user.role.replace('_', ' ')}</div>
        </Card>
      )}

      <Card className="p-6 space-y-4">
        <h2 className="text-base font-semibold">Accessibility & Display Preferences</h2>
        <div className="flex items-center justify-between text-sm">
          <span>Color Theme ({theme})</span>
          <button type="button" onClick={toggleTheme} className="px-3 py-1.5 rounded-lg border border-[var(--cf-border)] text-xs font-medium cursor-pointer">
            Switch Theme
          </button>
        </div>
        <div className="flex items-center justify-between text-sm">
          <span>Text Scaling ({fontScale})</span>
          <button type="button" onClick={toggleFontScale} className="px-3 py-1.5 rounded-lg border border-[var(--cf-border)] text-xs font-medium cursor-pointer">
            Toggle Large Text
          </button>
        </div>
        <div className="flex items-center justify-between text-sm">
          <span>Reduced Motion ({reducedMotion ? 'On' : 'Off'})</span>
          <button type="button" onClick={toggleReducedMotion} className="px-3 py-1.5 rounded-lg border border-[var(--cf-border)] text-xs font-medium cursor-pointer">
            Toggle Reduced Motion
          </button>
        </div>
      </Card>
    </div>
  );
};
