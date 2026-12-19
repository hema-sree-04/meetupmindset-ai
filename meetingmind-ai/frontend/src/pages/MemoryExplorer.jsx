import React, { useEffect, useState } from 'react';
import {
  Brain,
  Clock,
  Database,
  MessageSquareText,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
} from 'lucide-react';
import { api } from '../api';
import {
  IntegrationNotice,
  LoadingSpinner,
  Modal,
  PageHeader,
  StatusBadge,
  formatDateTime,
} from '../components/ui';

export default function MemoryExplorer({ navContext, onClearContext, onNavigate, onNotify }) {
  const [contacts, setContacts] = useState([]);
  const [contactId, setContactId] = useState('');
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);

  // Q&A Demo (With Hindsight vs Without Memory)
  const [question, setQuestion] = useState('What did I promise Sarah during our first meeting?');
  const [asking, setAsking] = useState(false);
  const [qaResult, setQaResult] = useState(null);

  // Direct Hindsight recall search
  const [recallQuery, setRecallQuery] = useState('');
  const [recalling, setRecalling] = useState(false);
  const [recallResult, setRecallResult] = useState(null);
  const [useReflect, setUseReflect] = useState(true);

  // Retain new memory modal
  const [retainOpen, setRetainOpen] = useState(false);
  const [retainForm, setRetainForm] = useState({ content: '', memory_category: 'preference', context: 'manual note' });
  const [retaining, setRetaining] = useState(false);

  const loadOverview = async (cid) => {
    setLoading(true);
    try {
      const ov = await api.getMemoryOverview(cid ? Number(cid) : undefined);
      setOverview(ov);
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    (async () => {
      try {
        const list = await api.listContacts();
        setContacts(list);
        const sarah = list.find((c) => c.name.toLowerCase() === 'sarah johnson');
        const initialId = navContext?.contactId
          ? String(navContext.contactId)
          : sarah
          ? String(sarah.id)
          : list[0]?.id
          ? String(list[0].id)
          : '';
        setContactId(initialId);
        await loadOverview(initialId);
      } catch (err) {
        onNotify?.(err.message, 'error');
      }
    })();
  }, []);

  useEffect(() => {
    if (navContext?.contactId || navContext?.question) {
      const cid = navContext.contactId ? String(navContext.contactId) : contactId;
      if (navContext.contactId) {
        setContactId(cid);
        loadOverview(cid);
      }
      if (navContext.question) {
        setQuestion(navContext.question);
        runAsk(cid, navContext.question);
      }
      onClearContext?.();
    }
  }, [navContext]);

  const handleContactSwitch = (val) => {
    setContactId(val);
    setQaResult(null);
    setRecallResult(null);
    loadOverview(val);
  };

  const handleSyncPending = async () => {
    setSyncing(true);
    try {
      const res = await api.syncPendingMemories();
      onNotify?.(res.message, res.ok ? 'success' : 'warning');
      await loadOverview(contactId);
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setSyncing(false);
    }
  };

  const runAsk = async (cid = contactId, q = question) => {
    if (!cid || !q.trim()) {
      onNotify?.('Select a contact and enter a question.', 'warning');
      return;
    }
    setAsking(true);
    try {
      const res = await api.askMemoryQuestion({ contact_id: Number(cid), question: q.trim() });
      setQaResult(res);
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setAsking(false);
    }
  };

  const runRecall = async (e) => {
    e.preventDefault();
    if (!contactId || !recallQuery.trim()) return;
    setRecalling(true);
    try {
      const res = await api.recallMemories({
        contact_id: Number(contactId),
        query: recallQuery.trim(),
        use_reflect: useReflect,
      });
      setRecallResult(res);
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setRecalling(false);
    }
  };

  const handleRetain = async (e) => {
    e.preventDefault();
    if (!retainForm.content.trim()) return;
    setRetaining(true);
    try {
      const res = await api.retainMemory({
        contact_id: contactId ? Number(contactId) : null,
        ...retainForm,
      });
      onNotify?.(
        res.hindsight?.synced
          ? 'Memory retained directly inside Hindsight!'
          : `Queued honestly (${res.hindsight?.sync_status}). Connect Hindsight to sync.`,
        res.hindsight?.synced ? 'success' : 'warning'
      );
      setRetainOpen(false);
      setRetainForm({ content: '', memory_category: 'preference', context: 'manual note' });
      await loadOverview(contactId);
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setRetaining(false);
    }
  };

  const health = overview?.hindsight_health;
  const counts = overview?.counts || {};
  const selectedContact = contacts.find((c) => String(c.id) === String(contactId));

  return (
    <div className="space-y-6 animate-fade-in-up">
      <PageHeader
        title="Hindsight Memory Explorer"
        subtitle="Inspect contact-wise long-term memories, test live recall vs. no-memory baselines, and track sync honesty."
        badge={<StatusBadge status={health?.status || 'not_configured'} />}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={contactId}
              onChange={(e) => handleContactSwitch(e.target.value)}
              className="mm-input w-auto py-2"
            >
              <option value="">All contacts</option>
              {contacts.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
            <button onClick={handleSyncPending} disabled={syncing} className="mm-btn-secondary text-xs">
              <RefreshCw className={`h-3.5 w-3.5 ${syncing ? 'animate-spin' : ''}`} />
              Sync Pending ({(counts.pending_sync || 0) + (counts.failed || 0)})
            </button>
            <button onClick={() => setRetainOpen(true)} className="mm-btn-violet text-xs">
              <Plus className="h-3.5 w-3.5" />
              Retain Memory
            </button>
          </div>
        }
      />

      {/* Live Hindsight Health Banner */}
      <IntegrationNotice
        type={health?.status === 'connected' ? 'success' : 'warning'}
        title={
          health?.status === 'connected'
            ? `Connected to Hindsight (${health.url}) • Bank: ${overview?.selected_bank_id || 'All banks'}`
            : `Hindsight is ${health?.status || 'not_configured'} (${health?.url || ''})`
        }
        action={
          health?.status !== 'connected' && (
            <button onClick={() => onNavigate('settings')} className="mm-btn-primary text-xs py-1.5">
              Configure Hindsight
            </button>
          )
        }
      >
        <p className="mt-0.5 text-xs">
          {health?.message}{' '}
          {health?.status !== 'connected' &&
            'MeetingMind never fabricates remote memories or pretends SQLite logs came from Hindsight.'}
        </p>
      </IntegrationNotice>

      {/* Metrics Strip */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <MetricCard label="Synced in Hindsight" value={counts.synced ?? 0} tone="emerald" />
        <MetricCard label="Queued (Pending Sync)" value={counts.pending_sync ?? 0} tone="amber" />
        <MetricCard label="Sync Failures" value={counts.failed ?? 0} tone="rose" />
        <MetricCard label="Live Units Retrieved" value={counts.live_units_in_hindsight ?? 0} tone="violet" />
      </div>

      {/* Flagship Demo Q&A: With Hindsight vs Without Memory */}
      <div className="mm-card p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-violet-50 text-violet-600">
              <MessageSquareText className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Memory Recall Demo: With Hindsight vs. Without Memory
              </h2>
              <p className="text-xs text-slate-500">
                Ask any question about past discussions or promises for {selectedContact?.name || 'a contact'}.
              </p>
            </div>
          </div>
          <button
            onClick={() => setQuestion('What did I promise Sarah during our first meeting?')}
            className="text-xs font-medium text-violet-600 hover:text-violet-700"
          >
            Use Sarah Demo Question
          </button>
        </div>

        <div className="flex flex-col gap-2.5 sm:flex-row">
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && runAsk()}
            placeholder="e.g. What did I promise Sarah during our first meeting?"
            className="mm-input flex-1"
          />
          <button onClick={() => runAsk()} disabled={asking || !contactId} className="mm-btn-violet shrink-0">
            <Sparkles className="h-4 w-4" />
            {asking ? 'Querying Hindsight...' : 'Ask Memory Agent'}
          </button>
        </div>

        {qaResult && (
          <div className="grid grid-cols-1 gap-4 pt-2 lg:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-5">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Agent Without Memory
                </h3>
                <StatusBadge status="unavailable" label="No History" />
              </div>
              <p className="text-sm leading-relaxed text-slate-600">{qaResult.without_memory?.answer}</p>
            </div>

            <div className="rounded-2xl border border-violet-200 bg-violet-50/45 p-5">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-violet-800">
                  MeetingMind AI (Hindsight Memory)
                </h3>
                <StatusBadge
                  status={qaResult.hindsight_available ? 'hindsight' : 'warning'}
                  label={qaResult.hindsight_available ? 'Live Hindsight' : 'Not Connected'}
                />
              </div>
              <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-800">
                {qaResult.with_hindsight?.answer}
              </p>
              {(qaResult.with_hindsight?.confirmed_facts || []).length > 0 && (
                <div className="mt-3 space-y-1.5 border-t border-violet-100 pt-3">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-blue-700">
                    Confirmed Facts from Hindsight
                  </p>
                  {qaResult.with_hindsight.confirmed_facts.map((f, i) => (
                    <p key={i} className="text-xs text-slate-700">• {f}</p>
                  ))}
                </div>
              )}
              {(qaResult.with_hindsight?.memories_retrieved || []).length > 0 && (
                <p className="mt-2 text-[11px] font-medium text-violet-700">
                  Bank: <code>{qaResult.bank_id}</code> • {qaResult.with_hindsight.memories_retrieved.length} unit(s) retrieved
                </p>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Direct Recall & Reflect Search */}
      <div className="mm-card p-6 space-y-4">
        <h2 className="text-base font-semibold text-slate-900">Direct Hindsight Recall &amp; Reflect</h2>
        <form onSubmit={runRecall} className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
            <input
              value={recallQuery}
              onChange={(e) => setRecallQuery(e.target.value)}
              placeholder="Search semantic/temporal memories (e.g. budget, mobile optimization, Friday)..."
              className="mm-input pl-10"
            />
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-600 whitespace-nowrap">
            <input
              type="checkbox"
              checked={useReflect}
              onChange={(e) => setUseReflect(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-violet-600"
            />
            Include Reflect
          </label>
          <button type="submit" disabled={recalling || !contactId} className="mm-btn-primary shrink-0">
            {recalling ? 'Searching...' : 'Recall'}
          </button>
        </form>

        {recallResult && (
          <div className="space-y-3 pt-2">
            {recallResult.recall?.error && (
              <p className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                {recallResult.recall.error}
              </p>
            )}
            {recallResult.reflection?.text && (
              <div className="rounded-xl border border-violet-200 bg-violet-50/50 p-4">
                <p className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-violet-700">
                  Hindsight Reflect Synthesis
                </p>
                <p className="text-sm text-slate-800">{recallResult.reflection.text}</p>
              </div>
            )}
            {(recallResult.recall?.results || []).length > 0 && (
              <div className="space-y-2">
                {recallResult.recall.results.map((m, i) => (
                  <div key={i} className="rounded-xl border border-slate-100 bg-slate-50 p-3.5 text-sm text-slate-700">
                    <div className="mb-1 flex items-center gap-2">
                      <StatusBadge status="hindsight" label={m.type || 'fact'} />
                      {m.occurred_start && (
                        <span className="text-[11px] text-slate-400">{formatDateTime(m.occurred_start)}</span>
                      )}
                    </div>
                    <p>{m.text}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Two Columns: Live Hindsight Memory Units & Sync Audit Timeline */}
      {loading ? (
        <LoadingSpinner label="Inspecting memory banks..." />
      ) : (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
          <div className="mm-card p-5">
            <div className="mb-3 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Brain className="h-4.5 w-4.5 text-violet-600" />
                <h3 className="text-sm font-semibold text-slate-900">Live Units in Hindsight</h3>
              </div>
              <StatusBadge status={overview?.live_status || 'not_configured'} />
            </div>
            {(overview?.live_hindsight_memories || []).length === 0 ? (
              <p className="rounded-xl bg-slate-50 p-6 text-center text-xs text-slate-500">
                {overview?.live_error || 'No live memory units retrieved yet for this contact.'}
              </p>
            ) : (
              <div className="max-h-[420px] space-y-2.5 overflow-y-auto pr-1">
                {overview.live_hindsight_memories.map((m, i) => (
                  <div key={m.id || i} className="rounded-xl border border-violet-100 bg-violet-50/40 p-3.5">
                    <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
                      <StatusBadge status="hindsight" label={m.type || 'fact'} />
                      {m.occurred_start && (
                        <span className="text-[11px] text-slate-400">{formatDateTime(m.occurred_start)}</span>
                      )}
                    </div>
                    <p className="text-xs leading-relaxed text-slate-700">{m.text}</p>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="mm-card p-5">
            <div className="mb-3 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Database className="h-4.5 w-4.5 text-blue-600" />
                <h3 className="text-sm font-semibold text-slate-900">Memory Timeline &amp; Sync Audit Log</h3>
              </div>
              <span className="text-xs text-slate-400">
                {(overview?.sync_audit_timeline || []).length} events
              </span>
            </div>
            <div className="max-h-[420px] space-y-3 overflow-y-auto pr-1">
              {(overview?.sync_audit_timeline || []).map((log) => (
                <div key={log.id} className="relative rounded-xl border border-slate-100 bg-slate-50/70 p-3.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Clock className="h-3.5 w-3.5 text-slate-400" />
                      <span className="text-xs font-semibold text-slate-900">{log.contact_name}</span>
                      <span className="rounded bg-white px-1.5 py-0.5 text-[10px] font-medium uppercase text-slate-500 border border-slate-200">
                        {log.memory_category}
                      </span>
                    </div>
                    <StatusBadge status={log.sync_status} />
                  </div>
                  <p className="mt-2 line-clamp-3 text-xs leading-relaxed text-slate-600">{log.content}</p>
                  <p className="mt-1.5 text-[11px] text-slate-400">
                    Bank: <code>{log.bank_id}</code> • {formatDateTime(log.event_timestamp || log.created_at)}
                  </p>
                  {log.hindsight_error && (
                    <p className="mt-1.5 text-[11px] text-amber-700">{log.hindsight_error}</p>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Manual Retain Modal */}
      <Modal
        open={retainOpen}
        onClose={() => setRetainOpen(false)}
        title="Retain New Memory in Hindsight"
        subtitle={
          selectedContact
            ? `Will store into ${selectedContact.name}'s bank (${selectedContact.hindsight_bank_id})`
            : 'Will store into global user preferences bank'
        }
      >
        <form onSubmit={handleRetain} className="space-y-4">
          <div>
            <label className="mm-label">Category</label>
            <select
              value={retainForm.memory_category}
              onChange={(e) => setRetainForm({ ...retainForm, memory_category: e.target.value })}
              className="mm-input"
            >
              <option value="preference">Contact Preference</option>
              <option value="interaction">Discussion Note</option>
              <option value="decision">Decision</option>
              <option value="commitment">Commitment</option>
              <option value="follow_up">Follow-up</option>
            </select>
          </div>
          <div>
            <label className="mm-label">Memory Content *</label>
            <textarea
              required
              rows={4}
              value={retainForm.content}
              onChange={(e) => setRetainForm({ ...retainForm, content: e.target.value })}
              placeholder="e.g. Sarah prefers concise bullet-point proposals and Friday morning calls."
              className="mm-input"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setRetainOpen(false)} className="mm-btn-secondary">Cancel</button>
            <button type="submit" disabled={retaining} className="mm-btn-violet">
              {retaining ? 'Retaining...' : 'Store in Hindsight'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

function MetricCard({ label, value, tone }) {
  const colors = {
    emerald: 'text-emerald-700 bg-emerald-50/60 border-emerald-100',
    amber: 'text-amber-700 bg-amber-50/60 border-amber-100',
    rose: 'text-rose-700 bg-rose-50/60 border-rose-100',
    violet: 'text-violet-700 bg-violet-50/60 border-violet-100',
  }[tone];
  return (
    <div className={`rounded-2xl border p-4 ${colors}`}>
      <p className="text-2xl font-bold">{value}</p>
      <p className="mt-0.5 text-xs font-medium opacity-80">{label}</p>
    </div>
  );
}
