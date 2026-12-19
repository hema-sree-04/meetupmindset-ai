import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Brain,
  CalendarClock,
  CheckCircle2,
  Clock,
  FilePlus2,
  Lightbulb,
  Sparkles,
  UserPlus,
  Users,
  RefreshCw,
} from 'lucide-react';
import { api } from '../api';
import {
  IntegrationNotice,
  LoadingSpinner,
  StatusBadge,
  formatDateTime,
  initials,
} from '../components/ui';

export default function Dashboard({ onNavigate, onNotify }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.getDashboard();
      setData(res);
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSync = async () => {
    setSyncing(true);
    try {
      const res = await api.syncPendingMemories();
      onNotify?.(res.message, res.ok ? 'success' : 'warning');
      await load();
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setSyncing(false);
    }
  };

  if (loading && !data) {
    return <LoadingSpinner label="Loading your MeetingMind workspace..." />;
  }

  const stats = data?.stats || {};
  const integrations = data?.integrations || {};
  const sarahId = data?.sarah_demo_contact_id;

  const kpis = [
    { label: 'Total Contacts', value: stats.total_contacts ?? 0, icon: Users, color: 'text-blue-600 bg-blue-50', page: 'contacts' },
    { label: 'Total Meetings', value: stats.total_meetings ?? 0, icon: CalendarClock, color: 'text-indigo-600 bg-indigo-50', page: 'meetings' },
    { label: 'Pending Commitments', value: stats.pending_commitments ?? 0, icon: Clock, color: 'text-amber-600 bg-amber-50', page: 'promises' },
    { label: 'Overdue Follow-ups', value: stats.overdue_follow_ups ?? 0, icon: AlertTriangle, color: 'text-rose-600 bg-rose-50', page: 'promises' },
    { label: 'Memories in Hindsight', value: stats.memories_synced ?? 0, sub: stats.memories_queued ? `${stats.memories_queued} queued` : 'All synced', icon: Brain, color: 'text-violet-600 bg-violet-50', page: 'memory' },
  ];

  return (
    <div className="space-y-6 animate-fade-in-up">
      {/* Welcome Hero */}
      <div className="mm-card relative overflow-hidden p-6 sm:p-7">
        <div className="pointer-events-none absolute -right-12 -top-12 h-48 w-48 rounded-full bg-blue-50 blur-2xl" />
        <div className="pointer-events-none absolute -bottom-16 right-28 h-48 w-48 rounded-full bg-violet-50 blur-2xl" />
        <div className="relative flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="mb-2 inline-flex items-center gap-2 rounded-full border border-violet-200 bg-violet-50 px-3 py-1 text-xs font-medium text-violet-700">
              <Sparkles className="h-3.5 w-3.5" />
              Powered by Hindsight Memory &amp; Groq AI
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              Welcome back to MeetingMind AI
            </h1>
            <p className="mt-1.5 max-w-2xl text-sm text-slate-600">
              Every Conversation Remembered. Every Commitment Tracked. Every Meeting Prepared.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            {sarahId && (
              <button
                onClick={() => onNavigate('prepare', { contactId: sarahId, autoRun: true })}
                className="mm-btn-primary shadow-soft"
              >
                <Sparkles className="h-4 w-4" />
                Prepare for Sarah&apos;s Meeting
              </button>
            )}
            <button onClick={() => onNavigate('meetings', { openNew: true })} className="mm-btn-secondary">
              <FilePlus2 className="h-4 w-4" />
              New Meeting
            </button>
            <button onClick={() => onNavigate('contacts', { openNew: true })} className="mm-btn-secondary">
              <UserPlus className="h-4 w-4" />
              Add Contact
            </button>
          </div>
        </div>
      </div>

      {/* Honest Integration Banner */}
      {(!integrations.hindsight_configured || !integrations.groq_configured) && (
        <IntegrationNotice
          type="warning"
          title="Connect Hindsight & Groq to unlock live memory recall and AI synthesis"
          action={
            <div className="flex flex-wrap gap-2">
              {integrations.hindsight_configured && stats.memories_queued > 0 && (
                <button onClick={handleSync} disabled={syncing} className="mm-btn-secondary text-xs py-2">
                  <RefreshCw className={`h-3.5 w-3.5 ${syncing ? 'animate-spin' : ''}`} />
                  Sync Pending
                </button>
              )}
              <button onClick={() => onNavigate('settings')} className="mm-btn-primary text-xs py-2">
                Open Settings
              </button>
            </div>
          }
        >
          <div className="mt-1 flex flex-wrap items-center gap-3 text-xs">
            <span>
              Hindsight:{' '}
              <strong>{integrations.hindsight_configured ? 'Configured' : 'Not Configured'}</strong>
            </span>
            <span>•</span>
            <span>
              Groq API:{' '}
              <strong>{integrations.groq_configured ? `Configured (${integrations.groq_model})` : 'Not Configured'}</strong>
            </span>
            {stats.memories_queued > 0 && (
              <>
                <span>•</span>
                <span>{stats.memories_queued} memory log(s) queued honestly — never faked.</span>
              </>
            )}
          </div>
        </IntegrationNotice>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <button
              key={kpi.label}
              onClick={() => onNavigate(kpi.page)}
              className="mm-card group p-4 text-left transition hover:-translate-y-0.5 hover:border-blue-200 hover:shadow-soft"
            >
              <div className="flex items-center justify-between">
                <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${kpi.color}`}>
                  <Icon className="h-4.5 w-4.5 h-[18px] w-[18px]" />
                </div>
                <ArrowRight className="h-4 w-4 text-slate-300 transition group-hover:translate-x-0.5 group-hover:text-blue-500" />
              </div>
              <p className="mt-3 text-2xl font-bold tracking-tight text-slate-900">{kpi.value}</p>
              <p className="mt-0.5 text-xs font-medium text-slate-500">{kpi.label}</p>
              {kpi.sub && <p className="mt-1 text-[11px] font-medium text-violet-600">{kpi.sub}</p>}
            </button>
          );
        })}
      </div>

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        {/* Upcoming Meetings */}
        <div className="mm-card p-5 xl:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Upcoming Meetings</h2>
              <p className="text-xs text-slate-500">Click Prepare to pull contact history from Hindsight</p>
            </div>
            <button onClick={() => onNavigate('prepare')} className="text-xs font-semibold text-blue-600 hover:text-blue-700">
              View Prep Studio →
            </button>
          </div>
          <div className="space-y-3">
            {(data?.upcoming_meetings || []).length === 0 ? (
              <p className="rounded-xl bg-slate-50 p-6 text-center text-sm text-slate-500">
                No upcoming meetings scheduled yet.
              </p>
            ) : (
              data.upcoming_meetings.map((um) => (
                <div
                  key={um.id}
                  className="flex flex-col gap-3 rounded-xl border border-slate-100 bg-slate-50/60 p-4 transition hover:border-blue-200 hover:bg-blue-50/20 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="flex items-start gap-3">
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-100 text-sm font-semibold text-blue-700">
                      {initials(um.contact_name)}
                    </div>
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-sm font-semibold text-slate-900">{um.title}</p>
                        {um.prepared && <StatusBadge status="completed" label="Brief Ready" />}
                      </div>
                      <p className="text-xs text-slate-600">
                        {um.contact_name}
                        {um.contact_company ? ` • ${um.contact_company}` : ''}
                      </p>
                      <p className="mt-0.5 text-[11px] font-medium text-slate-500">
                        {formatDateTime(um.scheduled_for)}
                      </p>
                    </div>
                  </div>
                  <button
                    onClick={() =>
                      onNavigate('prepare', {
                        contactId: um.contact_id,
                        upcomingTitle: um.title,
                        upcomingNotes: um.agenda_notes || '',
                        upcomingId: um.id,
                        autoRun: true,
                      })
                    }
                    className="mm-btn-primary shrink-0 px-3.5 py-2 text-xs"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    Prepare for Meeting
                  </button>
                </div>
              ))
            )}
          </div>
        </div>

        {/* AI Insights */}
        <div className="mm-card p-5">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-violet-50 text-violet-600">
                <Lightbulb className="h-4 w-4" />
              </div>
              <div>
                <h2 className="text-base font-semibold text-slate-900">Agent Insights</h2>
                <p className="text-[11px] text-slate-500">
                  {data?.insights_source === 'groq' ? 'Synthesized by Groq AI' : 'Grounded factual alerts'}
                </p>
              </div>
            </div>
            <StatusBadge
              status={data?.insights_source === 'groq' ? 'suggestion' : 'fact'}
              label={data?.insights_source === 'groq' ? 'AI' : 'Fact'}
            />
          </div>
          <div className="space-y-3">
            {(data?.insights || []).map((insight, idx) => (
              <div
                key={idx}
                className="rounded-xl border border-violet-100 bg-violet-50/50 p-3.5 text-sm leading-relaxed text-slate-700"
              >
                {insight}
              </div>
            ))}
          </div>

          {/* Demo Scenario Quick Link */}
          {sarahId && (
            <div className="mt-4 rounded-xl border border-blue-200 bg-blue-50/60 p-3.5">
              <p className="text-xs font-semibold text-blue-900">Try the Sarah Johnson Demo</p>
              <p className="mt-1 text-xs text-blue-800/80">
                Ask: &ldquo;What did I promise Sarah during our first meeting?&rdquo; in Memory Explorer.
              </p>
              <button
                onClick={() =>
                  onNavigate('memory', {
                    contactId: sarahId,
                    question: 'What did I promise Sarah during our first meeting?',
                  })
                }
                className="mt-2.5 inline-flex items-center gap-1.5 text-xs font-semibold text-blue-700 hover:text-blue-800"
              >
                Test Hindsight Recall <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Bottom Grid: Overdue & Recent Activity */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <div className="mm-card p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Overdue Commitments</h2>
            <button onClick={() => onNavigate('promises', { filter: 'overdue' })} className="text-xs font-semibold text-rose-600 hover:text-rose-700">
              Manage all →
            </button>
          </div>
          {(data?.overdue_commitments || []).length === 0 ? (
            <div className="flex items-center gap-2 rounded-xl bg-emerald-50/70 p-4 text-sm text-emerald-700">
              <CheckCircle2 className="h-4.5 w-4.5" />
              All commitments are on track. No overdue items!
            </div>
          ) : (
            <div className="space-y-2.5">
              {data.overdue_commitments.map((c) => (
                <div key={c.id} className="flex items-start justify-between gap-3 rounded-xl border border-rose-100 bg-rose-50/40 p-3.5">
                  <div>
                    <p className="text-sm font-medium text-slate-900">{c.description}</p>
                    <p className="mt-1 text-xs text-slate-600">
                      {c.contact_name} • Owner: {c.owner_name} • Due {c.deadline || c.deadline_text}
                    </p>
                  </div>
                  <StatusBadge status="overdue" />
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="mm-card p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Recent Activity</h2>
            <button onClick={() => onNavigate('meetings')} className="text-xs font-semibold text-blue-600 hover:text-blue-700">
              All meetings →
            </button>
          </div>
          <div className="space-y-2.5">
            {(data?.recent_activity || []).map((item) => (
              <button
                key={item.id}
                onClick={() =>
                  onNavigate(item.type === 'overdue' ? 'promises' : 'contacts', {
                    contactId: item.contact_id,
                  })
                }
                className="flex w-full items-center justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50/60 p-3 text-left transition hover:border-slate-200 hover:bg-slate-50"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-slate-900">{item.title}</p>
                  <p className="truncate text-xs text-slate-500">{item.subtitle}</p>
                </div>
                <StatusBadge status={item.status} />
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
