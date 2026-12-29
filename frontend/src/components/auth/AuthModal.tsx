import React, { useEffect, useRef, useState } from 'react';
import { Lock, X } from 'lucide-react';
import { api } from '../../services/api';
import { Button, Input, Select } from '../common/UI';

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
  const [demoLoginEnabled, setDemoLoginEnabled] = useState(false);
  const [demoSubmitting, setDemoSubmitting] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const dlgRef = useRef<HTMLDialogElement | null>(null);

  useEffect(() => {
    const dlg = dlgRef.current;
    if (!dlg) return;
    if (open) {
      if (!dlg.open) {
        if (typeof dlg.showModal === 'function') dlg.showModal();
        else dlg.setAttribute('open', '');
      }
    } else if (dlg.open || dlg.hasAttribute('open')) {
      if (typeof dlg.close === 'function') dlg.close();
      else dlg.removeAttribute('open');
    }
  }, [open]);

  useEffect(() => {
    if (!open || typeof api.fetchBootstrapStatus !== 'function') return;
    api
      .fetchBootstrapStatus()
      .then((res) => {
        setNeedsBootstrap(Boolean(res?.needs_bootstrap));
        setDemoLoginEnabled(Boolean(res?.demo_login_enabled));
        if (res?.needs_bootstrap) {
          setMode('register');
          setRole('ADMIN');
        }
      })
      .catch(() => {
        setNeedsBootstrap(false);
        setDemoLoginEnabled(false);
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

  const handleDemoLogin = async () => {
    if (typeof api.demoLogin !== 'function') return;
    setDemoSubmitting(true);
    setError(null);
    try {
      const res = await api.demoLogin();
      onAuthenticated(res.user as unknown as AuthUser);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Demo sign-in unavailable.');
    } finally {
      setDemoSubmitting(false);
    }
  };

  return (
    <dialog
      ref={dlgRef}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      style={{ boxShadow: 'var(--shadow-popover)' }}
      aria-labelledby="auth-dialog-title"
      className="w-full max-w-md rounded-lg bg-nexus-surface border border-nexus-border text-nexus-text p-5"
    >
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h1 id="auth-dialog-title" className="flex items-center gap-2 text-nexus-text font-semibold text-[13px]">
            <Lock className="h-4 w-4 text-nexus-muted" strokeWidth={1.75} />
            {mode === 'login' ? 'Sign In to NexusAI' : 'Register Workspace Account'}
          </h1>
          <button
            type="button"
            onClick={onClose}
            className="p-1 rounded-md text-nexus-muted hover:text-nexus-text hover:bg-nexus-elevated transition-colors duration-150"
            aria-label="Close"
          >
            <X className="h-4 w-4" strokeWidth={1.75} />
          </button>
        </div>

        {needsBootstrap && mode === 'register' && (
          <div className="p-3 rounded-md bg-nexus-elevated border border-nexus-border text-xs text-nexus-text leading-relaxed">
            First-time setup detected: your initial registered account will bootstrap workspace{' '}
            <strong>ADMIN</strong> privileges.
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="p-3 rounded-md bg-[var(--status-critical-bg)] border border-[var(--status-critical-border)] text-xs text-nexus-text"
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3 text-xs">
          {mode === 'register' && (
            <div>
              <label htmlFor="auth-name" className="block text-nexus-muted font-medium mb-1">
                Full Name
              </label>
              <Input
                id="auth-name"
                type="text"
                required
                autoFocus={mode === 'register'}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Jane Doe"
              />
            </div>
          )}

          <div>
            <label htmlFor="auth-email" className="block text-nexus-muted font-medium mb-1">
              Work Email
            </label>
            <Input
              id="auth-email"
              type="email"
              required
              autoFocus={mode === 'login'}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="analyst@nexusai.local"
            />
          </div>

          <div>
            <label htmlFor="auth-pass" className="block text-nexus-muted font-medium mb-1">
              Password (min 8 characters)
            </label>
            <Input
              id="auth-pass"
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
            />
          </div>

          {mode === 'register' && (
            <div>
              <label htmlFor="auth-role" className="block text-nexus-muted font-medium mb-1">
                Requested Role
              </label>
              <Select
                id="auth-role"
                value={role}
                onChange={(e) => setRole(e.target.value as 'ADMIN' | 'ANALYST' | 'VIEWER')}
              >
                {needsBootstrap && (
                  <option value="ADMIN">ADMIN (Initial Workspace Administrator)</option>
                )}
                <option value="ANALYST">ANALYST (Investigations, Scenarios, Evaluations)</option>
                <option value="VIEWER">VIEWER (Read-Only Dashboards)</option>
              </Select>
            </div>
          )}

          <Button type="submit" loading={submitting} disabled={demoSubmitting} className="w-full py-2.5">
            {submitting ? 'Authenticating...' : mode === 'login' ? 'Sign In' : 'Create Account'}
          </Button>
        </form>

        {demoLoginEnabled && (
          <div className="pt-3 border-t border-nexus-border space-y-2">
            <Button
              type="button"
              variant="secondary"
              loading={demoSubmitting}
              disabled={submitting}
              onClick={handleDemoLogin}
              className="w-full py-2"
            >
              {demoSubmitting ? 'Starting demo session...' : 'Use Demo Account (Analyst)'}
            </Button>
            <p className="text-[11px] text-nexus-muted text-center leading-relaxed">
              Instant non-admin demo access (no password required). Admin settings remain protected.
            </p>
          </div>
        )}

        <div className="pt-3 border-t border-nexus-border text-center text-xs text-nexus-muted">
          {mode === 'login' ? (
            <button type="button" onClick={() => setMode('register')} className="text-nexus-text hover:underline font-medium">
              Need an account? Register here
            </button>
          ) : (
            <button type="button" onClick={() => setMode('login')} className="text-nexus-text hover:underline font-medium">
              Already registered? Sign In
            </button>
          )}
        </div>
      </div>
    </dialog>
  );
};
