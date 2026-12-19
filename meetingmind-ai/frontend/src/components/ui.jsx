import React from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  CloudOff,
  Loader2,
  Sparkles,
  X,
} from 'lucide-react';

export function StatusBadge({ status, label }) {
  const map = {
    connected: { cls: 'bg-emerald-50 text-emerald-700 border-emerald-200', dot: 'bg-emerald-500', text: label || 'Connected' },
    synced: { cls: 'bg-emerald-50 text-emerald-700 border-emerald-200', dot: 'bg-emerald-500', text: label || 'Synced to Hindsight' },
    completed: { cls: 'bg-emerald-50 text-emerald-700 border-emerald-200', dot: 'bg-emerald-500', text: label || 'Completed' },
    generated: { cls: 'bg-emerald-50 text-emerald-700 border-emerald-200', dot: 'bg-emerald-500', text: label || 'AI Generated' },
    pending: { cls: 'bg-amber-50 text-amber-700 border-amber-200', dot: 'bg-amber-500', text: label || 'Pending' },
    pending_sync: { cls: 'bg-amber-50 text-amber-700 border-amber-200', dot: 'bg-amber-500', text: label || 'Pending Hindsight Sync' },
    not_configured: { cls: 'bg-slate-100 text-slate-600 border-slate-200', dot: 'bg-slate-400', text: label || 'Not Configured' },
    unavailable: { cls: 'bg-slate-100 text-slate-600 border-slate-200', dot: 'bg-slate-400', text: label || 'Unavailable' },
    overdue: { cls: 'bg-rose-50 text-rose-700 border-rose-200', dot: 'bg-rose-500', text: label || 'Overdue' },
    failed: { cls: 'bg-rose-50 text-rose-700 border-rose-200', dot: 'bg-rose-500', text: label || 'Sync Failed' },
    unreachable: { cls: 'bg-rose-50 text-rose-700 border-rose-200', dot: 'bg-rose-500', text: label || 'Unreachable' },
    auth_error: { cls: 'bg-rose-50 text-rose-700 border-rose-200', dot: 'bg-rose-500', text: label || 'Auth Error' },
    ai_unavailable: { cls: 'bg-amber-50 text-amber-700 border-amber-200', dot: 'bg-amber-500', text: label || 'Groq Not Configured' },
    hindsight: { cls: 'bg-violet-50 text-violet-700 border-violet-200', dot: 'bg-violet-500', text: label || 'Hindsight Memory' },
    fact: { cls: 'bg-blue-50 text-blue-700 border-blue-200', dot: 'bg-blue-500', text: label || 'Confirmed Fact' },
    suggestion: { cls: 'bg-violet-50 text-violet-700 border-violet-200', dot: 'bg-violet-500', text: label || 'AI Suggestion' },
  };
  const cfg = map[status] || map.not_configured;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${cfg.cls}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${cfg.dot}`} />
      {cfg.text}
    </span>
  );
}

export function PageHeader({ title, subtitle, actions, badge }) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">{title}</h1>
          {badge}
        </div>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  );
}

export function EmptyState({ icon: Icon = Sparkles, title, description, action }) {
  return (
    <div className="mm-card flex flex-col items-center justify-center px-6 py-12 text-center">
      <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
        <Icon className="h-6 w-6" />
      </div>
      <h3 className="text-base font-semibold text-slate-900">{title}</h3>
      {description && <p className="mt-1 max-w-md text-sm text-slate-500">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function LoadingSpinner({ label = 'Loading...' }) {
  return (
    <div className="flex items-center justify-center gap-2.5 py-12 text-sm text-slate-500">
      <Loader2 className="h-5 w-5 animate-spin text-blue-600" />
      <span>{label}</span>
    </div>
  );
}

export function Modal({ open, onClose, title, subtitle, children, wide = false }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-slate-900/30 backdrop-blur-[2px]" onClick={onClose} />
      <div
        className={`relative z-10 w-full ${
          wide ? 'max-w-3xl' : 'max-w-xl'
        } max-h-[90vh] overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-xl animate-fade-in-up`}
      >
        <div className="sticky top-0 z-10 flex items-start justify-between border-b border-slate-100 bg-white/95 px-6 py-4 backdrop-blur">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">{title}</h2>
            {subtitle && <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>}
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-600"
            aria-label="Close modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="p-6">{children}</div>
      </div>
    </div>
  );
}

export function IntegrationNotice({ type = 'info', title, children, action }) {
  const styles = {
    info: 'border-blue-200 bg-blue-50/70 text-blue-900',
    warning: 'border-amber-200 bg-amber-50/80 text-amber-900',
    violet: 'border-violet-200 bg-violet-50/75 text-violet-900',
    error: 'border-rose-200 bg-rose-50/80 text-rose-900',
    success: 'border-emerald-200 bg-emerald-50/80 text-emerald-900',
  };
  const IconMap = {
    info: Clock,
    warning: CloudOff,
    violet: Sparkles,
    error: AlertCircle,
    success: CheckCircle2,
  };
  const Icon = IconMap[type] || Clock;
  return (
    <div className={`flex flex-col gap-3 rounded-2xl border p-4 sm:flex-row sm:items-start sm:justify-between ${styles[type]}`}>
      <div className="flex items-start gap-3">
        <Icon className="mt-0.5 h-5 w-5 shrink-0 opacity-85" />
        <div className="text-sm leading-relaxed">
          {title && <p className="font-semibold">{title}</p>}
          <div className="opacity-90">{children}</div>
        </div>
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

export function Toast({ toast, onDismiss }) {
  if (!toast) return null;
  const cls =
    toast.type === 'error'
      ? 'border-rose-200 bg-rose-50 text-rose-800'
      : toast.type === 'warning'
      ? 'border-amber-200 bg-amber-50 text-amber-900'
      : 'border-emerald-200 bg-emerald-50 text-emerald-900';
  return (
    <div className="fixed bottom-5 right-5 z-[60] max-w-sm animate-fade-in-up">
      <div className={`flex items-start gap-3 rounded-2xl border px-4 py-3 text-sm shadow-lg ${cls}`}>
        <div className="flex-1">{toast.message}</div>
        <button onClick={onDismiss} className="opacity-60 hover:opacity-100">
          <X className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}

export function formatDate(value) {
  if (!value) return '—';
  const d = new Date(value.length === 10 ? `${value}T00:00:00` : value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
}

export function formatDateTime(value) {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

export function initials(name = '') {
  return name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((n) => n[0]?.toUpperCase())
    .join('') || '?';
}
