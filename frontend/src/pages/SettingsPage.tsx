import React, { useEffect, useState } from 'react';
import { RefreshCw, Shield, Sun, Moon, UserCheck, UserPlus, Download, Database, KeyRound, X } from 'lucide-react';
import { api } from '../services/api';
import {
  AdminUserRecord,
  AuditLogEntry,
  BackupStatus,
  HealthStatus,
  LLMConfigSnapshot,
  LLMConfigUpdatePayload,
} from '../types';
import { AuthUser } from '../components/auth/AuthModal';
import {
  AlertBanner,
  Button,
  Card,
  ErrorBanner,
  Input,
  LoadingState,
  ResponsiveTable,
  Select,
  StatusBadge,
  Tabs,
  useToast,
} from '../components/common/UI';
import { FullLLMConfigPanel } from '../components/llm/LLMModeSwitcher';
import { useTheme } from '../context/ThemeContext';

const AUDIT_ACTIONS = [
  'user.created',
  'user.updated',
  'user.password_reset',
  'llm.config_updated',
  'data_source.ingested',
  'data_source.deleted',
  'report.exported',
  'backup.downloaded',
];

interface SettingsPageProps {
  user?: AuthUser | null;
  llmConfig?: LLMConfigSnapshot | null;
  llmSaving?: boolean;
  onRefreshLLMConfig?: () => Promise<void>;
  onUpdateLLMConfig?: (payload: LLMConfigUpdatePayload) => Promise<void>;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({
  user = null,
  llmConfig = null,
  llmSaving = false,
  onRefreshLLMConfig,
  onUpdateLLMConfig,
}) => {
  const { theme, setTheme } = useTheme();
  const { pushToast } = useToast();
  const isAdmin = user?.role === 'ADMIN';

  const [activeTab, setActiveTab] = useState<'runtime' | 'users' | 'audit' | 'backup'>('runtime');
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [localLlmConfig, setLocalLlmConfig] = useState<LLMConfigSnapshot | null>(llmConfig);
  const [localSaving, setLocalSaving] = useState(false);
  const [llmError, setLlmError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Admin: Users & Roles
  const [adminUsers, setAdminUsers] = useState<AdminUserRecord[]>([]);
  const [usersError, setUsersError] = useState<string | null>(null);
  const [newEmail, setNewEmail] = useState('');
  const [newName, setNewName] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [newRole, setNewRole] = useState<'ADMIN' | 'ANALYST' | 'VIEWER'>('ANALYST');
  const [creatingUser, setCreatingUser] = useState(false);
  const [resetTarget, setResetTarget] = useState<AdminUserRecord | null>(null);
  const [resetPassword, setResetPassword] = useState('');

  // Admin: Audit Logs
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [auditQuery, setAuditQuery] = useState('');
  const [auditAction, setAuditAction] = useState('');
  const [auditError, setAuditError] = useState<string | null>(null);

  // Admin: Backup
  const [backupStatus, setBackupStatus] = useState<BackupStatus | null>(null);
  const [downloadingBackup, setDownloadingBackup] = useState(false);
  const [backupError, setBackupError] = useState<string | null>(null);

  useEffect(() => {
    setLocalLlmConfig(llmConfig);
  }, [llmConfig]);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const h = await api.fetchHealth();
      setHealth(h);
      if (typeof api.fetchLLMConfig === 'function') {
        const cfg = await api.fetchLLMConfig(true).catch(() => null);
        if (cfg) setLocalLlmConfig(cfg);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reach backend health endpoint.');
    } finally {
      setLoading(false);
    }
  };

  const loadAdminUsers = async () => {
    if (!isAdmin || typeof api.fetchAdminUsers !== 'function') return;
    setUsersError(null);
    try {
      setAdminUsers(await api.fetchAdminUsers());
    } catch (err) {
      setUsersError(err instanceof Error ? err.message : 'Failed to load workspace users.');
    }
  };

  const loadAuditLogs = async (q = auditQuery, action = auditAction) => {
    if (!isAdmin || typeof api.fetchAuditLogs !== 'function') return;
    setAuditError(null);
    try {
      setAuditLogs(await api.fetchAuditLogs({ q, action, limit: 100 }));
    } catch (err) {
      setAuditError(err instanceof Error ? err.message : 'Failed to load audit logs.');
    }
  };

  const loadBackupStatus = async () => {
    if (!isAdmin || typeof api.fetchBackupStatus !== 'function') return;
    setBackupError(null);
    try {
      setBackupStatus(await api.fetchBackupStatus());
    } catch (err) {
      setBackupError(err instanceof Error ? err.message : 'Failed to check database backup status.');
    }
  };

  useEffect(() => {
    load();
  }, []);

  useEffect(() => {
    if (!isAdmin) return;
    if (activeTab === 'users') loadAdminUsers();
    else if (activeTab === 'audit') loadAuditLogs();
    else if (activeTab === 'backup') loadBackupStatus();
  }, [activeTab, isAdmin]);

  const handleLlmRefresh = async () => {
    setLlmError(null);
    try {
      if (onRefreshLLMConfig) {
        await onRefreshLLMConfig();
      } else if (typeof api.fetchLLMConfig === 'function') {
        const cfg = await api.fetchLLMConfig(true);
        setLocalLlmConfig(cfg);
      }
      pushToast('Refreshed LLM provider probe status.', 'info');
    } catch (err) {
      setLlmError(err instanceof Error ? err.message : 'Failed to probe LLM providers.');
    }
  };

  const handleLlmUpdate = async (payload: LLMConfigUpdatePayload) => {
    setLlmError(null);
    setLocalSaving(true);
    try {
      if (onUpdateLLMConfig) {
        await onUpdateLLMConfig(payload);
      } else if (typeof api.updateLLMConfig === 'function') {
        const next = await api.updateLLMConfig(payload);
        setLocalLlmConfig(next);
        const h = await api.fetchHealth().catch(() => null);
        if (h) setHealth(h);
      }
      pushToast('Updated runtime LLM configuration.', 'success');
    } catch (err) {
      setLlmError(err instanceof Error ? err.message : 'Failed to update LLM runtime mode.');
    } finally {
      setLocalSaving(false);
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreatingUser(true);
    setUsersError(null);
    try {
      await api.createAdminUser({
        email: newEmail,
        full_name: newName,
        password: newPassword,
        role: newRole,
      });
      setNewEmail('');
      setNewName('');
      setNewPassword('');
      setNewRole('ANALYST');
      pushToast('User account created.', 'success');
      await loadAdminUsers();
    } catch (err) {
      setUsersError(err instanceof Error ? err.message : 'Failed to create user.');
    } finally {
      setCreatingUser(false);
    }
  };

  const handleUpdateUser = async (target: AdminUserRecord, patch: { role?: 'ADMIN' | 'ANALYST' | 'VIEWER'; is_active?: boolean }) => {
    setUsersError(null);
    try {
      await api.updateAdminUser(target.id, patch);
      pushToast(`Updated ${target.email}.`, 'success');
      await loadAdminUsers();
    } catch (err) {
      setUsersError(err instanceof Error ? err.message : 'Failed to update user.');
    }
  };

  const handleResetPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resetTarget) return;
    setUsersError(null);
    try {
      await api.resetAdminUserPassword(resetTarget.id, resetPassword);
      pushToast(`Password reset for ${resetTarget.email}.`, 'success');
      setResetTarget(null);
      setResetPassword('');
    } catch (err) {
      setUsersError(err instanceof Error ? err.message : 'Failed to reset password.');
    }
  };

  const handleExportAuditCsv = async () => {
    setAuditError(null);
    try {
      const { blob, filename } = await api.exportAuditLogsCsv({ q: auditQuery, action: auditAction });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
      pushToast(`Exported ${filename}`, 'success');
    } catch (err) {
      setAuditError(err instanceof Error ? err.message : 'Failed to export audit logs.');
    }
  };

  const handleDownloadBackup = async () => {
    setDownloadingBackup(true);
    setBackupError(null);
    try {
      const { blob, filename } = await api.downloadSqliteBackup();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
      pushToast(`Downloaded ${filename}`, 'success');
    } catch (err) {
      setBackupError(err instanceof Error ? err.message : 'Failed to download backup.');
    } finally {
      setDownloadingBackup(false);
    }
  };

  const canEditLlm = Boolean(user && (user.role === 'ADMIN' || user.role === 'ANALYST'));
  const activeAdminCount = adminUsers.filter((u) => u.role === 'ADMIN' && u.is_active).length;

  if (loading) return <LoadingState message="Checking system health & runtime diagnostics..." />;
  if (error || !health) return <ErrorBanner message={error || 'Backend unavailable.'} onRetry={load} />;

  return (
    <div className="space-y-5 max-w-5xl mx-auto">
      {isAdmin && (
        <Tabs
          activeId={activeTab}
          onChange={(id) => setActiveTab(id as typeof activeTab)}
          items={[
            { id: 'runtime', label: 'Runtime & LLM' },
            { id: 'users', label: 'Users & Roles' },
            { id: 'audit', label: 'Audit Log' },
            { id: 'backup', label: 'Backup & Data' },
          ]}
        />
      )}

      {activeTab === 'runtime' && (
        <div className="space-y-5">
          {/* Appearance */}
          <Card
            title="Interface Theme & Accessibility"
            subtitle="Theme preference persists automatically via localStorage and respects OS reduced-motion preferences."
          >
            <div className="flex flex-wrap items-center justify-between gap-4 text-xs">
              <div>
                <div className="font-semibold text-nexus-text">Color Scheme</div>
                <div className="text-nexus-muted mt-0.5">
                  Active theme: <strong className="uppercase">{theme}</strong>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Button variant={theme === 'light' ? 'primary' : 'secondary'} size="sm" onClick={() => setTheme('light')}>
                  <Sun className="h-3.5 w-3.5" strokeWidth={1.75} /> Light Theme
                </Button>
                <Button variant={theme === 'dark' ? 'primary' : 'secondary'} size="sm" onClick={() => setTheme('dark')}>
                  <Moon className="h-3.5 w-3.5" strokeWidth={1.75} /> Dark Theme
                </Button>
              </div>
            </div>
          </Card>

          {/* Active Session & RBAC */}
          <Card
            title="Authenticated Identity & Role-Based Permissions"
            subtitle="Access rights are enforced server-side across all API routers."
          >
            {user ? (
              <div className="space-y-4 text-xs">
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div>
                    <div className="text-[11px] text-nexus-muted">User</div>
                    <div className="font-medium text-nexus-text mt-1 flex items-center gap-1.5">
                      <UserCheck className="h-3.5 w-3.5 text-nexus-muted" strokeWidth={1.75} />
                      {user.full_name}
                    </div>
                  </div>
                  <div>
                    <div className="text-[11px] text-nexus-muted">Email</div>
                    <div className="font-mono text-nexus-text mt-1 truncate">{user.email}</div>
                  </div>
                  <div>
                    <div className="text-[11px] text-nexus-muted">Assigned RBAC Role</div>
                    <div className="mt-1">
                      <StatusBadge status={user.role} hideIcon />
                    </div>
                  </div>
                </div>
                {user.permissions?.length > 0 && (
                  <div className="pt-4 border-t border-nexus-border">
                    <div className="text-nexus-muted font-medium mb-2 flex items-center gap-1.5">
                      <Shield className="h-3.5 w-3.5 text-nexus-muted" strokeWidth={1.75} /> Granted Permissions
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {user.permissions.map((perm) => (
                        <span key={perm} className="px-2 py-0.5 rounded bg-nexus-elevated border border-nexus-border font-mono text-[10px] text-nexus-text">
                          {perm}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="text-xs text-nexus-muted">
                Not currently authenticated. Use the <strong>Sign In</strong> button in the header or sidebar to authenticate.
              </div>
            )}
          </Card>

          {/* Live LLM Runtime Switcher */}
          {localLlmConfig && (
            <Card
              title="LLM Runtime Mode & Provider Switching"
              subtitle="Switch cleanly between Demo Mode, local Ollama, and Cloud APIs (Gemini, OpenAI, Groq, Anthropic) without restarting."
            >
              {llmError && (
                <div className="mb-3">
                  <ErrorBanner message={llmError} />
                </div>
              )}
              <FullLLMConfigPanel
                config={localLlmConfig}
                saving={llmSaving || localSaving}
                canEdit={canEditLlm}
                onRefresh={handleLlmRefresh}
                onUpdate={handleLlmUpdate}
              />
            </Card>
          )}

          {/* Runtime Telemetry */}
          <Card
            title="Platform Runtime Configuration"
            subtitle="Live diagnostic telemetry from /api/v1/health"
            action={
              <Button variant="secondary" size="sm" onClick={load}>
                <RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} /> Refresh
              </Button>
            }
          >
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
              <div>
                <div className="text-[11px] text-nexus-muted">Project &amp; Version</div>
                <div className="text-sm font-semibold text-nexus-text mt-1 tabular-nums">
                  {health.project} v{health.version}
                </div>
              </div>
              <div>
                <div className="text-[11px] text-nexus-muted">Environment</div>
                <div className="text-sm font-semibold text-nexus-text mt-1 capitalize">{health.environment}</div>
              </div>
              <div>
                <div className="text-[11px] text-nexus-muted">Execution Mode</div>
                <div className="mt-1">
                  <StatusBadge status={health.demo_mode ? 'DEMO MODE ACTIVE' : 'LIVE PROVIDER'} hideIcon />
                </div>
              </div>
            </div>
          </Card>

          {/* Subsystem Health */}
          <Card title="Subsystem & Provider Health Diagnostics">
            <div className="divide-y divide-nexus-border -my-2 text-xs">
              {Object.entries(health.services).map(([name, svc]) => (
                <div key={name} className="py-3 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="font-medium text-nexus-text capitalize">{name.replace('_', ' ')}</div>
                    <div className="text-nexus-muted mt-0.5 text-[11px]">{svc?.details || 'Operational'}</div>
                  </div>
                  <StatusBadge status={svc?.status === 'healthy' ? 'HEALTHY' : svc?.status || 'UNKNOWN'} hideIcon />
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {isAdmin && activeTab === 'users' && (
        <div className="space-y-5">
          {usersError && <ErrorBanner message={usersError} />}

          <Card title="Create Workspace User" subtitle="Provision ADMIN, ANALYST, or VIEWER accounts (minimum 8-character password)">
            <form onSubmit={handleCreateUser} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5 items-end text-xs">
              <div>
                <label htmlFor="adm-name" className="block text-[11px] text-nexus-muted mb-1">Full Name</label>
                <Input id="adm-name" required value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="Alex Morgan" />
              </div>
              <div>
                <label htmlFor="adm-email" className="block text-[11px] text-nexus-muted mb-1">Email</label>
                <Input id="adm-email" type="email" required value={newEmail} onChange={(e) => setNewEmail(e.target.value)} placeholder="alex@nexusai.local" />
              </div>
              <div>
                <label htmlFor="adm-pass" className="block text-[11px] text-nexus-muted mb-1">Password</label>
                <Input id="adm-pass" type="password" minLength={8} required value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="Min 8 chars" />
              </div>
              <div>
                <label htmlFor="adm-role" className="block text-[11px] text-nexus-muted mb-1">Role</label>
                <Select id="adm-role" value={newRole} onChange={(e) => setNewRole(e.target.value as 'ADMIN' | 'ANALYST' | 'VIEWER')}>
                  <option value="ADMIN">ADMIN</option>
                  <option value="ANALYST">ANALYST</option>
                  <option value="VIEWER">VIEWER</option>
                </Select>
              </div>
              <Button type="submit" size="sm" loading={creatingUser}>
                <UserPlus className="h-3.5 w-3.5" strokeWidth={1.75} /> Create User
              </Button>
            </form>
          </Card>

          <Card
            title="Workspace Users & Roles"
            subtitle="Self-deactivation, self-demotion, and disabling the last remaining active ADMIN are blocked server-side."
            action={
              <Button variant="secondary" size="sm" onClick={loadAdminUsers}>
                <RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} /> Refresh
              </Button>
            }
          >
            <ResponsiveTable caption="Workspace users and roles">
              <thead className="bg-nexus-elevated text-nexus-muted border-b border-nexus-border">
                <tr>
                  <th className="py-2 px-3 font-medium">User</th>
                  <th className="py-2 px-3 font-medium">Email</th>
                  <th className="py-2 px-3 font-medium">Role</th>
                  <th className="py-2 px-3 font-medium">Status</th>
                  <th className="py-2 px-3 font-medium">Created</th>
                  <th className="py-2 px-3 font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-nexus-border">
                {adminUsers.map((u) => {
                  const isSelf = u.id === user?.id;
                  const isLastAdmin = u.role === 'ADMIN' && u.is_active && activeAdminCount <= 1;
                  const disableGuard = isSelf || isLastAdmin;
                  const guardTip = isSelf
                    ? 'Cannot modify your own active ADMIN role or status'
                    : isLastAdmin
                    ? 'Cannot modify the last remaining active ADMIN'
                    : undefined;
                  return (
                    <tr key={u.id} className="hover:bg-nexus-elevated/50">
                      <td className="py-2.5 px-3 font-medium text-nexus-text">{u.name}</td>
                      <td className="py-2.5 px-3 font-mono text-nexus-muted">{u.email}</td>
                      <td className="py-2.5 px-3">
                        <Select
                          value={u.role}
                          disabled={disableGuard}
                          title={guardTip}
                          aria-label={`Role for ${u.email}`}
                          className="w-28 py-1 text-xs"
                          onChange={(e) =>
                            handleUpdateUser(u, { role: e.target.value as 'ADMIN' | 'ANALYST' | 'VIEWER' })
                          }
                        >
                          <option value="ADMIN">ADMIN</option>
                          <option value="ANALYST">ANALYST</option>
                          <option value="VIEWER">VIEWER</option>
                        </Select>
                      </td>
                      <td className="py-2.5 px-3">
                        <span className="inline-flex items-center gap-1.5 text-[11px] text-nexus-text">
                          <span
                            className={`h-1.5 w-1.5 rounded-full ${
                              u.is_active ? 'bg-[var(--status-positive)]' : 'bg-[var(--status-critical)]'
                            }`}
                          />
                          {u.is_active ? 'Active' : 'Inactive'}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 font-mono tabular-nums text-nexus-muted">
                        {u.created_at ? new Date(u.created_at).toLocaleDateString() : '—'}
                      </td>
                      <td className="py-2.5 px-3">
                        <div className="flex items-center gap-2">
                          <Button
                            variant="secondary"
                            size="sm"
                            disabled={disableGuard}
                            title={guardTip}
                            onClick={() => handleUpdateUser(u, { is_active: !u.is_active })}
                          >
                            {u.is_active ? 'Deactivate' : 'Activate'}
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => {
                              setResetTarget(u);
                              setResetPassword('');
                            }}
                          >
                            <KeyRound className="h-3.5 w-3.5" strokeWidth={1.75} /> Reset PW
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </ResponsiveTable>
          </Card>

          {resetTarget && (
            <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onClick={() => setResetTarget(null)}>
              <div
                role="dialog"
                aria-label={`Reset password for ${resetTarget.email}`}
                className="w-full max-w-sm rounded-lg bg-nexus-surface border border-nexus-border p-5 space-y-3"
                onClick={(e) => e.stopPropagation()}
              >
                <div className="flex items-center justify-between">
                  <h3 className="text-[13px] font-semibold text-nexus-text">Reset Password</h3>
                  <button type="button" onClick={() => setResetTarget(null)} aria-label="Close modal" className="p-1 text-nexus-muted hover:text-nexus-text">
                    <X className="h-4 w-4" strokeWidth={1.75} />
                  </button>
                </div>
                <p className="text-xs text-nexus-muted font-mono truncate">{resetTarget.email}</p>
                <form onSubmit={handleResetPassword} className="space-y-3">
                  <Input
                    type="password"
                    minLength={8}
                    required
                    value={resetPassword}
                    onChange={(e) => setResetPassword(e.target.value)}
                    placeholder="New password (min 8 chars)"
                    aria-label="New password"
                  />
                  <div className="flex justify-end gap-2">
                    <Button variant="secondary" size="sm" onClick={() => setResetTarget(null)}>Cancel</Button>
                    <Button type="submit" size="sm">Update Password</Button>
                  </div>
                </form>
              </div>
            </div>
          )}
        </div>
      )}

      {isAdmin && activeTab === 'audit' && (
        <Card
          title="Governance Audit Log"
          subtitle="Immutable trail of user changes, LLM config switches, ingestions, exports, and backups"
          action={
            <div className="flex flex-wrap items-center gap-2">
              <Button variant="secondary" size="sm" onClick={handleExportAuditCsv}>
                <Download className="h-3.5 w-3.5" strokeWidth={1.75} /> Export CSV
              </Button>
              <Button variant="ghost" size="sm" onClick={() => loadAuditLogs()}>
                <RefreshCw className="h-3.5 w-3.5" strokeWidth={1.75} /> Refresh
              </Button>
            </div>
          }
        >
          <div className="space-y-4 text-xs">
            {auditError && <ErrorBanner message={auditError} />}
            <div className="flex flex-wrap gap-2">
              <Input
                type="search"
                value={auditQuery}
                onChange={(e) => setAuditQuery(e.target.value)}
                placeholder="Search actor, action, or target..."
                aria-label="Search audit logs"
                className="flex-1 min-w-[200px]"
              />
              <Select
                value={auditAction}
                onChange={(e) => {
                  const val = e.target.value;
                  setAuditAction(val);
                  loadAuditLogs(auditQuery, val);
                }}
                aria-label="Filter audit action"
                className="w-52"
              >
                <option value="">All Actions</option>
                {AUDIT_ACTIONS.map((a) => (
                  <option key={a} value={a}>{a}</option>
                ))}
              </Select>
              <Button variant="secondary" size="sm" onClick={() => loadAuditLogs()}>
                Filter
              </Button>
            </div>

            {auditLogs.length === 0 ? (
              <div className="py-8 text-center text-nexus-muted">No audit events match the current filter.</div>
            ) : (
              <div className="divide-y divide-nexus-border border-t border-nexus-border">
                {auditLogs.map((ev) => (
                  <div key={ev.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2">
                    <div className="min-w-0 space-y-0.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span
                          className={`h-1.5 w-1.5 rounded-full shrink-0 ${
                            ev.status === 'success' ? 'bg-[var(--status-positive)]' : 'bg-[var(--status-critical)]'
                          }`}
                        />
                        <span className="px-1.5 py-0.5 rounded bg-nexus-elevated border border-nexus-border font-mono text-[10px] text-nexus-text">
                          {ev.action}
                        </span>
                        <span className="text-nexus-text font-medium">{ev.actor_email || 'system'}</span>
                        {ev.target_id && (
                          <span className="font-mono text-[11px] text-nexus-muted truncate">
                            {ev.target_type}: {ev.target_id}
                          </span>
                        )}
                      </div>
                    </div>
                    <span className="font-mono text-[11px] tabular-nums text-nexus-muted shrink-0">
                      {ev.timestamp ? new Date(ev.timestamp).toLocaleString() : '—'}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </Card>
      )}

      {isAdmin && activeTab === 'backup' && (
        <Card
          title="Database Backup & Recovery"
          subtitle="Generate consistent hot SQLite snapshots using stdlib sqlite3.Connection.backup()"
        >
          <div className="space-y-4 text-xs">
            {backupError && <ErrorBanner message={backupError} />}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pb-4 border-b border-nexus-border">
              <div>
                <div className="text-[11px] text-nexus-muted">Active Database Engine</div>
                <div className="text-sm font-semibold text-nexus-text mt-1 uppercase flex items-center gap-1.5">
                  <Database className="h-4 w-4 text-nexus-muted" strokeWidth={1.75} />
                  {backupStatus?.dialect || 'unknown'}
                </div>
              </div>
              <div>
                <div className="text-[11px] text-nexus-muted">Snapshot Size (Current DB)</div>
                <div className="text-sm font-semibold font-mono tabular-nums text-nexus-text mt-1">
                  {backupStatus?.size_bytes
                    ? `${(backupStatus.size_bytes / 1024).toFixed(1)} KB`
                    : '—'}
                </div>
              </div>
            </div>

            {backupStatus && !backupStatus.sqlite_backup_supported ? (
              <AlertBanner tone="warning" title="PostgreSQL Mode:">
                Hot <code>.db</code> downloads apply only to SQLite deployments. For PostgreSQL, run{' '}
                <code>pg_dump</code> against your configured <code>DATABASE_URL</code>.
              </AlertBanner>
            ) : (
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-nexus-muted max-w-xl leading-relaxed">
                  Downloads a point-in-time consistent copy of the live SQLite database without interrupting running requests. Every download is logged in the Audit Log.
                </p>
                <Button size="sm" loading={downloadingBackup} onClick={handleDownloadBackup}>
                  <Download className="h-3.5 w-3.5" strokeWidth={1.75} /> Download SQLite Backup (.db)
                </Button>
              </div>
            )}
          </div>
        </Card>
      )}
    </div>
  );
};
