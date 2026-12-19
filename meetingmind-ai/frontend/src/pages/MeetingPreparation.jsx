import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  Columns2,
  Copy,
  Download,
  FileText,
  History,
  Mail,
  Sparkles,
} from 'lucide-react';
import { api } from '../api';
import {
  EmptyState,
  IntegrationNotice,
  LoadingSpinner,
  Modal,
  PageHeader,
  StatusBadge,
  formatDateTime,
} from '../components/ui';

export default function MeetingPreparation({ navContext, onClearContext, onNotify }) {
  const [contacts, setContacts] = useState([]);
  const [contactId, setContactId] = useState('');
  const [upcomingTitle, setUpcomingTitle] = useState('');
  const [upcomingNotes, setUpcomingNotes] = useState('');
  const [upcomingId, setUpcomingId] = useState(null);
  const [compareMode, setCompareMode] = useState(true);

  const [generating, setGenerating] = useState(false);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [showProvenance, setShowProvenance] = useState(false);
  const [exporting, setExporting] = useState(false);

  // Follow-up email modal
  const [emailModal, setEmailModal] = useState(null);

  const loadInit = async () => {
    try {
      const [cList, hList] = await Promise.all([api.listContacts(), api.listBriefs()]);
      setContacts(cList);
      setHistory(hList);
      if (!contactId && cList.length > 0 && !navContext?.contactId) {
        const sarah = cList.find((c) => c.name.toLowerCase() === 'sarah johnson');
        setContactId(String((sarah || cList[0]).id));
      }
    } catch (err) {
      onNotify?.(err.message, 'error');
    }
  };

  useEffect(() => {
    loadInit();
  }, []);

  useEffect(() => {
    if (navContext?.contactId) {
      const cid = String(navContext.contactId);
      setContactId(cid);
      if (navContext.upcomingTitle) setUpcomingTitle(navContext.upcomingTitle);
      if (navContext.upcomingNotes) setUpcomingNotes(navContext.upcomingNotes);
      if (navContext.upcomingId) setUpcomingId(navContext.upcomingId);
      if (navContext.autoRun) {
        runPrepare(Number(cid), navContext.upcomingTitle, navContext.upcomingNotes, navContext.upcomingId);
      }
      onClearContext?.();
    }
  }, [navContext]);

  const runPrepare = async (
    targetCid = Number(contactId),
    title = upcomingTitle,
    notes = upcomingNotes,
    uId = upcomingId
  ) => {
    if (!targetCid) {
      onNotify?.('Please select a contact first.', 'warning');
      return;
    }
    setGenerating(true);
    try {
      const res = await api.prepareMeeting({
        contact_id: targetCid,
        upcoming_title: title || undefined,
        upcoming_notes: notes || undefined,
        upcoming_meeting_id: uId || undefined,
        compare_without_memory: true,
      });
      setResult(res);
      const hList = await api.listBriefs();
      setHistory(hList);
      onNotify?.(
        res.provenance?.memory_source === 'hindsight'
          ? `Prepared brief using ${res.provenance.memories_used_count} Hindsight memories!`
          : 'Brief prepared from structured SQLite facts (Hindsight not connected).',
        res.provenance?.memory_source === 'hindsight' ? 'success' : 'warning'
      );
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setGenerating(false);
    }
  };

  const handleExportPdf = async () => {
    if (!result?.brief_id) return;
    setExporting(true);
    try {
      const blob = await api.exportBriefPdf(result.brief_id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `MeetingMind_Brief_${(result.contact?.name || 'contact').replace(/\s+/g, '_')}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      onNotify?.('PDF preparation brief downloaded!', 'success');
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setExporting(false);
    }
  };

  const handleFollowUp = async () => {
    if (!result?.contact?.id) return;
    setEmailModal({ loading: true });
    try {
      const res = await api.generateFollowUpEmail({ contact_id: result.contact.id });
      setEmailModal({ ...res, loading: false });
    } catch (err) {
      onNotify?.(err.message, 'error');
      setEmailModal(null);
    }
  };

  const brief = result?.brief;
  const prov = result?.provenance;

  return (
    <div className="space-y-6 animate-fade-in-up">
      <PageHeader
        title="AI Meeting Preparation"
        subtitle="Recall past meetings from Hindsight, check overdue promises, apply learned preferences, and walk in prepared."
        badge={<StatusBadge status="hindsight" label="Core Feature" />}
        actions={
          result && (
            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => setCompareMode((v) => !v)}
                className="mm-btn-secondary text-xs"
              >
                <Columns2 className="h-4 w-4" />
                {compareMode ? 'Hide Baseline Comparison' : 'Compare Without Memory'}
              </button>
              <button onClick={handleFollowUp} className="mm-btn-secondary text-xs">
                <Mail className="h-4 w-4" />
                Follow-up Email
              </button>
              <button onClick={handleExportPdf} disabled={exporting} className="mm-btn-primary text-xs">
                <Download className="h-4 w-4" />
                {exporting ? 'Exporting...' : 'Export PDF'}
              </button>
            </div>
          )
        }
      />

      {/* Prep Form Card */}
      <div className="mm-card p-5">
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="lg:col-span-3">
            <label className="mm-label">Select Contact</label>
            <select
              value={contactId}
              onChange={(e) => setContactId(e.target.value)}
              className="mm-input"
            >
              {contacts.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} {c.company ? `(${c.company})` : ''}
                </option>
              ))}
            </select>
          </div>
          <div className="lg:col-span-4">
            <label className="mm-label">Upcoming Meeting Title (Optional)</label>
            <input
              value={upcomingTitle}
              onChange={(e) => setUpcomingTitle(e.target.value)}
              placeholder="e.g. Proposal & Mobile Optimization Review"
              className="mm-input"
            />
          </div>
          <div className="lg:col-span-3">
            <label className="mm-label">Focus Notes (Optional)</label>
            <input
              value={upcomingNotes}
              onChange={(e) => setUpcomingNotes(e.target.value)}
              placeholder="e.g. Align on delivery timeline"
              className="mm-input"
            />
          </div>
          <div className="flex items-end lg:col-span-2">
            <button
              onClick={() => runPrepare()}
              disabled={generating || !contactId}
              className="mm-btn-primary w-full shadow-soft"
            >
              <Sparkles className="h-4 w-4" />
              {generating ? 'Preparing...' : 'Prepare for Meeting'}
            </button>
          </div>
        </div>
      </div>

      {generating && (
        <div className="mm-card p-10">
          <LoadingSpinner label="Recalling Hindsight memories, auditing promises, and crafting your personalized brief..." />
        </div>
      )}

      {!generating && !result && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="lg:col-span-2">
            <EmptyState
              icon={Sparkles}
              title="Ready to prepare your next meeting"
              description='Select a contact (try Sarah Johnson!) and click "Prepare for Meeting" to retrieve persistent memories from Hindsight and surface overdue commitments.'
              action={
                <button onClick={() => runPrepare()} disabled={!contactId} className="mm-btn-primary">
                  <Sparkles className="h-4 w-4" /> Prepare for Meeting
                </button>
              }
            />
          </div>
          <div className="mm-card p-5">
            <div className="mb-3 flex items-center gap-2">
              <History className="h-4 w-4 text-slate-400" />
              <h3 className="text-sm font-semibold text-slate-900">Recent Briefs</h3>
            </div>
            {history.length === 0 ? (
              <p className="text-xs text-slate-500">Generated briefs will appear here for quick PDF export.</p>
            ) : (
              <div className="space-y-2">
                {history.slice(0, 6).map((h) => (
                  <button
                    key={h.id}
                    onClick={() =>
                      setResult({
                        brief_id: h.id,
                        contact: { id: h.contact_id, name: h.contact_name },
                        upcoming_title: h.upcoming_title,
                        brief: h.brief,
                        provenance: {
                          memory_source: h.memory_source,
                          memories_used_count: h.memories_used_count,
                          ai_model: h.ai_model,
                          ai_status: h.ai_status,
                          memories_retrieved: [],
                        },
                        created_at: h.created_at,
                      })
                    }
                    className="w-full rounded-xl border border-slate-100 bg-slate-50/70 p-3 text-left hover:border-blue-200 hover:bg-blue-50/30"
                  >
                    <p className="text-xs font-semibold text-slate-900">{h.contact_name}</p>
                    <p className="truncate text-[11px] text-slate-500">{h.upcoming_title}</p>
                    <p className="mt-1 text-[10px] text-slate-400">{formatDateTime(h.created_at)}</p>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {!generating && result && brief && (
        <div className="space-y-6">
          {/* Provenance Bar */}
          <IntegrationNotice
            type={prov?.memory_source === 'hindsight' ? 'violet' : 'warning'}
            title={
              prov?.memory_source === 'hindsight'
                ? `Live Hindsight recall active (${prov.memories_used_count} memories from ${prov.hindsight_bank_id})`
                : `Hindsight status: ${prov?.hindsight_status || 'unavailable'} — showing confirmed SQLite structured records only`
            }
            action={
              <button
                onClick={() => setShowProvenance((s) => !s)}
                className="mm-btn-secondary py-1.5 text-xs"
              >
                <Brain className="h-3.5 w-3.5 text-violet-600" />
                {showProvenance ? 'Hide Provenance' : 'Inspect Provenance'}
              </button>
            }
          >
            <div className="mt-1 flex flex-wrap items-center gap-3 text-xs">
              <span>AI Status: <strong>{prov?.ai_status}</strong> {prov?.ai_model ? `(${prov.ai_model})` : ''}</span>
              <span>•</span>
              <span>Meetings read: <strong>{prov?.structured_meetings_count ?? 0}</strong></span>
              <span>•</span>
              <span>Commitments checked: <strong>{prov?.structured_commitments_count ?? 0}</strong></span>
              {prov?.ai_error && <span className="text-amber-800">• {prov.ai_error}</span>}
            </div>
          </IntegrationNotice>

          {showProvenance && (
            <div className="mm-card p-5 space-y-4">
              <h3 className="text-sm font-semibold text-slate-900">Hindsight Memory Provenance</h3>
              {prov?.hindsight_reflection && (
                <div className="rounded-xl border border-violet-200 bg-violet-50/60 p-4 text-sm text-slate-800">
                  <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-violet-700">
                    Hindsight Reflect Synthesis
                  </p>
                  <p className="leading-relaxed">{prov.hindsight_reflection}</p>
                </div>
              )}
              {(prov?.memories_retrieved || []).length > 0 ? (
                <div className="space-y-2">
                  {prov.memories_retrieved.map((m, idx) => (
                    <div key={idx} className="rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs text-slate-700">
                      <span className="mr-2 rounded bg-violet-100 px-1.5 py-0.5 font-semibold text-violet-700">
                        {m.type || 'memory'}
                      </span>
                      {m.text}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-500">
                  {prov?.hindsight_error || 'No remote Hindsight memory units returned for this query.'}
                </p>
              )}
            </div>
          )}

          {/* Side-by-Side Comparison: No Memory vs Hindsight */}
          {compareMode && result.no_memory_comparison && (
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-5">
                <div className="mb-2 flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-slate-700">Baseline Agent (No Memory)</h3>
                  <StatusBadge status="unavailable" label="No Hindsight" />
                </div>
                <p className="text-sm text-slate-600">{result.no_memory_comparison.contact_overview}</p>
                <div className="mt-3 space-y-1.5 text-xs text-slate-500">
                  <p><strong>Last discussion:</strong> {result.no_memory_comparison.last_discussion}</p>
                  <p><strong>Pending promises recalled:</strong> {result.no_memory_comparison.pending_commitments?.length || 0}</p>
                  <p><strong>Missed follow-ups flagged:</strong> {result.no_memory_comparison.missed_follow_ups?.length || 0}</p>
                </div>
              </div>
              <div className="rounded-2xl border border-violet-200 bg-violet-50/40 p-5">
                <div className="mb-2 flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-violet-900">MeetingMind AI (With Hindsight)</h3>
                  <StatusBadge status="hindsight" label="Persistent Memory" />
                </div>
                <p className="text-sm text-slate-700">{brief.contact_overview}</p>
                <div className="mt-3 space-y-1.5 text-xs text-slate-700">
                  <p><strong>Last discussion:</strong> {brief.last_discussion}</p>
                  <p><strong>Pending promises recalled:</strong> {brief.pending_commitments?.length || 0}</p>
                  <p><strong>Missed follow-ups flagged:</strong> {brief.missed_follow_ups?.length || 0}</p>
                </div>
              </div>
            </div>
          )}

          {/* Full Structured Brief */}
          <div className="mm-card p-6 space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
              <div>
                <h2 className="text-xl font-bold text-slate-900">
                  Meeting Brief: {result.contact?.name}
                </h2>
                <p className="text-xs text-slate-500">
                  {result.upcoming_title} • Prepared {formatDateTime(result.created_at)}
                </p>
              </div>
              <div className="flex gap-2">
                <StatusBadge status="fact" label="Confirmed Facts" />
                <StatusBadge status="suggestion" label="AI Suggestions" />
              </div>
            </div>

            {/* Missed / Pending Alert Highlight */}
            {((brief.missed_follow_ups || []).length > 0 || (brief.pending_commitments || []).length > 0) && (
              <div className="rounded-2xl border border-rose-200 bg-rose-50/60 p-4">
                <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-rose-800">
                  <AlertTriangle className="h-4 w-4" />
                  Action Required: Missed Follow-ups &amp; Pending Commitments
                </div>
                <ul className="space-y-1.5 text-sm text-rose-900/90">
                  {(brief.missed_follow_ups || []).map((item, idx) => (
                    <li key={idx} className="flex gap-2">
                      <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-rose-500" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
              <BriefTextBlock title="Contact Overview" text={brief.contact_overview} kind="fact" />
              <BriefTextBlock title="Last Discussion" text={brief.last_discussion} kind="fact" />
            </div>

            <BriefListBlock title="Previous Meeting Summaries" items={brief.previous_meeting_summaries} kind="fact" />

            {/* Promises by both parties */}
            <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
              <PromiseBlock title="Promises Made by You" items={brief.promises_made?.by_user || []} />
              <PromiseBlock title={`Promises Made by ${result.contact?.name}`} items={brief.promises_made?.by_contact || []} />
            </div>

            <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
              <BriefListBlock title="Important Concerns & Constraints" items={brief.important_concerns} kind="fact" />
              <BriefListBlock
                title="Pending Commitments"
                items={(brief.pending_commitments || []).map((c) =>
                  typeof c === 'string'
                    ? c
                    : `${c.text} — ${c.owner || 'Owner TBD'}${c.deadline ? ` (Due: ${c.deadline})` : ''}`
                )}
                kind="fact"
              />
            </div>

            <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
              <BriefListBlock title="Suggested Discussion Points" items={brief.suggested_discussion_points} kind="suggestion" />
              <BriefListBlock title="Questions to Ask" items={brief.questions_to_ask} kind="suggestion" />
            </div>

            <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
              <BriefListBlock title="Recommended Meeting Agenda" items={brief.recommended_agenda} kind="suggestion" />
              <BriefListBlock title="Suggested Next Actions" items={brief.suggested_next_actions} kind="suggestion" />
            </div>
          </div>
        </div>
      )}

      {/* Follow-up Email Modal */}
      <Modal
        open={Boolean(emailModal)}
        onClose={() => setEmailModal(null)}
        title="Smart Follow-up Email"
        subtitle={result?.contact ? `To: ${result.contact.name}` : ''}
        wide
      >
        {emailModal?.loading ? (
          <LoadingSpinner label="Generating personalized follow-up email..." />
        ) : emailModal ? (
          <div className="space-y-4">
            <div className="flex items-center gap-2">
              <StatusBadge status={emailModal.ai_status} />
              <span className="text-xs text-slate-500">Tone: <strong className="capitalize">{emailModal.tone}</strong></span>
            </div>
            {emailModal.error && (
              <p className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                {emailModal.error}
              </p>
            )}
            <div>
              <label className="mm-label">Subject</label>
              <input readOnly value={emailModal.subject || ''} className="mm-input bg-slate-50 font-medium" />
            </div>
            <div>
              <label className="mm-label">Body</label>
              <textarea readOnly rows={10} value={emailModal.body || ''} className="mm-input bg-slate-50 leading-relaxed" />
            </div>
            <div className="flex justify-end gap-2">
              <button onClick={() => setEmailModal(null)} className="mm-btn-secondary">Close</button>
              <button
                onClick={async () => {
                  await navigator.clipboard.writeText(`Subject: ${emailModal.subject}\n\n${emailModal.body}`);
                  onNotify?.('Email copied to clipboard!', 'success');
                }}
                className="mm-btn-primary"
              >
                <Copy className="h-4 w-4" /> Copy Email
              </button>
            </div>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}

function BriefTextBlock({ title, text, kind }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-4">
      <div className="mb-2 flex items-center justify-between gap-2">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</h3>
        <StatusBadge status={kind} label={kind === 'fact' ? 'Fact' : 'AI'} />
      </div>
      <p className="text-sm leading-relaxed text-slate-700">{text || 'None recorded.'}</p>
    </div>
  );
}

function BriefListBlock({ title, items = [], kind }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4">
      <div className="mb-2.5 flex items-center justify-between gap-2">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</h3>
        <StatusBadge status={kind} label={kind === 'fact' ? 'Fact' : 'AI'} />
      </div>
      {items.length === 0 ? (
        <p className="text-xs italic text-slate-400">None recorded.</p>
      ) : (
        <ul className="space-y-2 text-sm leading-relaxed text-slate-700">
          {items.map((item, idx) => (
            <li key={idx} className="flex gap-2.5">
              {kind === 'fact' ? (
                <CheckCircle2 className="mt-1 h-3.5 w-3.5 shrink-0 text-blue-500" />
              ) : (
                <FileText className="mt-1 h-3.5 w-3.5 shrink-0 text-violet-500" />
              )}
              <span>{typeof item === 'string' ? item : JSON.stringify(item)}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function PromiseBlock({ title, items = [] }) {
  return (
    <div className="rounded-xl border border-blue-100 bg-blue-50/30 p-4">
      <div className="mb-2.5 flex items-center justify-between">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-blue-800">{title}</h3>
        <StatusBadge status="fact" label="Fact" />
      </div>
      {items.length === 0 ? (
        <p className="text-xs italic text-slate-400">No promises recorded.</p>
      ) : (
        <div className="space-y-2">
          {items.map((p, idx) => {
            const obj = typeof p === 'string' ? { text: p } : p;
            return (
              <div key={idx} className="rounded-lg border border-white bg-white p-3 text-sm shadow-sm">
                <div className="flex items-start justify-between gap-2">
                  <p className="font-medium text-slate-900">{obj.text}</p>
                  {obj.status && <StatusBadge status={obj.status} />}
                </div>
                {obj.deadline && <p className="mt-1 text-xs text-slate-500">Due: {obj.deadline}</p>}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
