import React, { useEffect, useState } from 'react';
import { Lock, X } from 'lucide-react';
import { api } from '../../services/api';

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: 'ADMIN' | 'ANALYST' | 'VIEWER';
  permissions: string[];
}

interface AuthModalProps {
  open: boolean;
  onClose: () => void;
  onAuthenticated: (user: AuthUser) => void;
}

export const AuthModal: React.FC<AuthModalProps> = ({ open, onClose, onAuthenticated }) => {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<'ADMIN' | 'ANALYST' | 'VIEWER'>('ANALYST');
  const [needsBootstrap, setNeedsBootstrap] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open || typeof api.fetchBootstrapStatus !== 'function') return;
    api
      .fetchBootstrapStatus()
      .then((res) => {
        setNeedsBootstrap(Boolean(res?.needs_bootstrap));
        if (res?.needs_bootstrap) {
          setMode('register');
          setRole('ADMIN');
        }
      })
      .catch(() => {
        setNeedsBootstrap(false);
      });
  }, [open]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      if (mode === 'register') {
        await api.register({ email, full_name: fullName, password, requested_role: role });
      }
      const loginRes = await api.login(email, password);
      onAuthenticated(loginRes.user as unknown as AuthUser);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4" role="dialog" aria-modal="true">
      <div className="w-full max-w-md rounded-xl bg-[#111827] border border-[#1F2937] p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-white font-semibold text-sm">
            <Lock className="h-4 w-4 text-sky-400" />
            {mode === 'login' ? 'Sign In to NexusAI' : 'Register Workspace Account'}
          </div>
          <button type="button" onClick={onClose} className="text-slate-400 hover:text-white" aria-label="Close">
            <X className="h-4 w-4" />
          </button>
        </div>

        {needsBootstrap && mode === 'register' && (
          <div className="p-2.5 rounded-lg bg-sky-950/40 border border-sky-500/40 text-xs text-sky-200">
            First-time setup detected: your initial registered account will bootstrap workspace <strong>ADMIN</strong> privileges.
          </div>
        )}

        {error && (
          <div className="p-2.5 rounded-lg bg-rose-950/40 border border-rose-500/40 text-xs text-rose-200">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3 text-xs">
          {mode === 'register' && (
            <div>
              <label htmlFor="auth-name" className="block text-slate-300 mb-1">Full Name</label>
              <input
                id="auth-name"
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded-lg bg-[#0B0F17] border border-[#1F2937] px-3 py-2 text-white"
              />
            </div>
          )}

          <div>
            <label htmlFor="auth-email" className="block text-slate-300 mb-1">Work Email</label>
            <input
              id="auth-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-lg bg-[#0B0F17] border border-[#1F2937] px-3 py-2 text-white"
            />
          </div>

          <div>
            <label htmlFor="auth-pass" className="block text-slate-300 mb-1">Password (min 8 chars)</label>
            <input
              id="auth-pass"
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-lg bg-[#0B0F17] border border-[#1F2937] px-3 py-2 text-white"
            />
          </div>

          {mode === 'register' && (
            <div>
              <label htmlFor="auth-role" className="block text-slate-300 mb-1">Requested Role</label>
              <select
                id="auth-role"
                value={role}
                onChange={(e) => setRole(e.target.value as 'ADMIN' | 'ANALYST' | 'VIEWER')}
                className="w-full rounded-lg bg-[#0B0F17] border border-[#1F2937] px-3 py-2 text-white"
              >
                {needsBootstrap && (
                  <option value="ADMIN">ADMIN (Initial Workspace Administrator)</option>
                )}
                <option value="ANALYST">ANALYST (Investigations, Scenarios, Evaluations)</option>
                <option value="VIEWER">VIEWER (Read-Only Dashboards)</option>
              </select>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold"
          >
            {submitting ? 'Authenticating...' : mode === 'login' ? 'Sign In' : 'Create Account'}
          </button>
        </form>

        <div className="pt-2 border-t border-[#1F2937] text-center text-xs text-slate-400">
          {mode === 'login' ? (
            <button type="button" onClick={() => setMode('register')} className="text-sky-400 hover:underline">
              Need an account? Register here
            </button>
          ) : (
            <button type="button" onClick={() => setMode('login')} className="text-sky-400 hover:underline">
              Already registered? Sign In
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
