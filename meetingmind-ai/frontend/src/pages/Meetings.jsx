import React, { useEffect, useState } from 'react';
import {
  Brain,
  CalendarClock,
  ChevronDown,
  ChevronUp,
  Copy,
  FileText,
  Mail,
  Plus,
  RefreshCw,
  Sparkles,
  Trash2,
  Upload,
} from 'lucide-react';
import { api } from '../api';
import {
  EmptyState,
  LoadingSpinner,
  Modal,
  PageHeader,
  StatusBadge,
  formatDate,
} from '../components/ui';

export default function Meetings({ navContext, onClearContext, onNavigate, onNotify }) {
  const [contacts, setContacts] = useState([]);
  const [meetings, setMeetings] = useState([]);
  const [filterContact, setFilterContact] = useState('');
  const [loading, setLoading] = useState(true);
  const [expandedId, setExpandedId] = useState(null);
  const [reprocessingId, setReprocessingId] = useState(null);

  // Create Meeting modal
  const [modalOpen, setModalOpen] = useState(false);
  const [mode, setMode] = useState('manual'); // manual | upload
  const [form, setForm] = useState({
    contact_id: '',
    title: '',
    meeting_date: new Date().toISOString().slice(0, 10),
    raw_notes: '',
    auto_process: true,
  });
  const [file, setFile] = useState(null);
  const [saving, setSaving] = useState(false);

  // Follow-up email modal
  const [emailModal, setEmailModal] = useState(null);
  const [emailLoading, setEmailLoading] = useState(false);
  const [emailTone, setEmailTone] = useState('professional');

  const loadAll = async (cid = filterContact) => {
    setLoading(true);
    try {
      const [cList, mList] = await Promise.all([
        api.listContacts(),
        api.listMeetings(cid || undefined),
      ]);
      setContacts(cList);
      setMeetings(mList);
      if (mList.length > 0 && !expandedId) setExpandedId(mList[0].id);
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll('');
  }, []);

  useEffect(() => {
    if (navContext?.openNew) {
      setForm((f) => ({
        ...f,
        contact_id: navContext.contactId ? String(navContext.contactId) : (contacts[0]?.id ? String(contacts[0].id) : ''),
      }));
      setModalOpen(true);
      onClearContext?.();
    } else if (navContext?.contactId) {
      setFilterContact(String(navContext.contactId));
      loadAll(String(navContext.contactId));
      onClearContext?.();
    }
  }, [navContext, contacts.length]);

  const handleFilterChange = (val) => {
    setFilterContact(val);
    loadAll(val);
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!form.contact_id || !form.title.trim()) {
      onNotify?.('Please select a contact and enter a meeting title.', 'warning');
      return;
    }
    setSaving(true);
    try {
      let res;
      if (mode === 'upload') {
        if (!file) {
          onNotify?.('Please attach a .txt, .md, or .pdf file.', 'warning');
          setSaving(false);
          return;
        }
        const fd = new FormData();
        fd.append('contact_id', form.contact_id);
        fd.append('title', form.title);
        fd.append('meeting_date', form.meeting_date);
        fd.append('auto_process', String(form.auto_process));
        fd.append('file', file);
        res = await api.uploadMeeting(fd);
      } else {
        if (!form.raw_notes.trim()) {
          onNotify?.('Please enter meeting notes.', 'warning');
          setSaving(false);
          return;
        }
        res = await api.createMeeting({
          ...form,
          contact_id: Number(form.contact_id),
        });
      }
      const hsSynced = res.hindsight?.synced;
      const msg = hsSynced
        ? 'Meeting saved, processed, and retained inside Hindsight memory!'
        : `Meeting saved. Hindsight status: ${res.hindsight?.sync_status || 'pending_sync'}.`;
      onNotify?.(msg, hsSynced ? 'success' : 'warning');
      setModalOpen(false);
      setForm({
        contact_id: form.contact_id,
        title: '',
        meeting_date: new Date().toISOString().slice(0, 10),
        raw_notes: '',
        auto_process: true,
      });
      setFile(null);
      setExpandedId(res.meeting?.id);
      await loadAll(filterContact);
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleReprocess = async (meetingId) => {
    setReprocessingId(meetingId);
    try {
      const res = await api.processMeeting(meetingId);
      onNotify?.(
        res.hindsight?.synced
          ? 'Re-extracted with Groq & synced to Hindsight!'
          : `Processed (AI: ${res.ai_status}, Hindsight: ${res.hindsight?.sync_status}).`,
        res.hindsight?.synced ? 'success' : 'warning'
      );
      await loadAll(filterContact);
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setReprocessingId(null);
    }
  };

  const handleDelete = async (meeting) => {
    if (!window.confirm(`Delete meeting "${meeting.title}"?`)) return;
    try {
      await api.deleteMeeting(meeting.id);
      onNotify?.('Meeting deleted.', 'success');
      await loadAll(filterContact);
    } catch (err) {
      onNotify?.(err.message, 'error');
    }
  };

  const openFollowUp = async (meeting, tone = emailTone) => {
    setEmailLoading(true);
    setEmailModal({ meeting, loading: true });
    try {
      const res = await api.generateFollowUpEmail({
        contact_id: meeting.contact_id,
        meeting_id: meeting.id,
        tone_override: tone,
      });
      setEmailModal({ meeting, ...res, loading: false });
    } catch (err) {
      onNotify?.(err.message, 'error');
      setEmailModal(null);
    } finally {
      setEmailLoading(false);
    }
  };

  const copyEmail = async () => {
    if (!emailModal) return;
    const text = `Subject: ${emailModal.subject}\n\n${emailModal.body}`;
    await navigator.clipboard.writeText(text);
    onNotify?.('Follow-up email copied to clipboard!', 'success');
  };

  return (
    <div className="space-y-6 animate-fade-in-up">
      <PageHeader
        title="Meetings"
        subtitle="Log manual notes or upload TXT/PDF files to extract commitments and retain memories in Hindsight."
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={filterContact}
              onChange={(e) => handleFilterChange(e.target.value)}
              className="mm-input w-auto py-2"
            >
              <option value="">All contacts</option>
              {contacts.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
            <button
              onClick={() => {
                setForm((f) => ({
                  ...f,
                  contact_id: f.contact_id || (contacts[0]?.id ? String(contacts[0].id) : ''),
                }));
                setModalOpen(true);
              }}
              className="mm-btn-primary"
            >
              <Plus className="h-4 w-4" />
              New Meeting
            </button>
          </div>
        }
      />

      {loading ? (
        <LoadingSpinner label="Loading meetings..." />
      ) : meetings.length === 0 ? (
        <EmptyState
          icon={CalendarClock}
          title="No meetings logged"
          description="Record your first meeting notes (or upload a TXT/PDF transcript) so MeetingMind can extract promises and store them in Hindsight."
          action={<button onClick={() => setModalOpen(true)} className="mm-btn-primary">Log Meeting</button>}
        />
      ) : (
        <div className="space-y-4">
          {meetings.map((m) => {
            const expanded = expandedId === m.id;
            return (
              <div key={m.id} className="mm-card overflow-hidden">
                <div className="flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between">
                  <button
                    onClick={() => setExpandedId(expanded ? null : m.id)}
                    className="flex flex-1 items-start gap-3 text-left"
                  >
                    <div className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
                      <FileText className="h-5 w-5" />
                    </div>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-base font-semibold text-slate-900">{m.title}</h3>
                        <StatusBadge status={m.hindsight_sync_status} />
                        <StatusBadge status={m.ai_status} />
                      </div>
                      <p className="mt-0.5 text-xs text-slate-500">
                        <strong className="text-slate-700">{m.contact_name}</strong>
                        {m.contact_company ? ` (${m.contact_company})` : ''} • {formatDate(m.meeting_date)}
                        {m.source_filename ? ` • Uploaded: ${m.source_filename}` : ''}
                      </p>
                      {m.summary && (
                        <p className="mt-2 line-clamp-2 text-sm text-slate-600">{m.summary}</p>
                      )}
                    </div>
                  </button>
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      onClick={() => openFollowUp(m)}
                      className="mm-btn-secondary px-3 py-1.5 text-xs"
                    >
                      <Mail className="h-3.5 w-3.5" /> Follow-up
                    </button>
                    <button
                      onClick={() => onNavigate('prepare', { contactId: m.contact_id, autoRun: true })}
                      className="mm-btn-violet px-3 py-1.5 text-xs"
                    >
                      <Sparkles className="h-3.5 w-3.5" /> Prepare
                    </button>
                    <button
                      onClick={() => setExpandedId(expanded ? null : m.id)}
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                    >
                      {expanded ? <ChevronUp className="h-5 w-5" /> : <ChevronDown className="h-5 w-5" />}
                    </button>
                  </div>
                </div>

                {expanded && (
                  <div className="border-t border-slate-100 bg-slate-50/60 p-5 space-y-5">
                    {m.hindsight_error && (
                      <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                        <strong>Hindsight Notice:</strong> {m.hindsight_error}
                      </div>
                    )}
                    {m.ai_error && (
                      <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                        <strong>Groq Notice:</strong> {m.ai_error}
                      </div>
                    )}

                    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
                      <ExtractBox title="Topics Discussed" items={m.topics} />
                      <ExtractBox title="Important Decisions" items={m.decisions} />
                      <ExtractBox title="Deadlines" items={m.deadlines} />
                      <ExtractBox
                        title="Promises Made by You"
                        items={(m.user_promises || []).map((p) =>
                          typeof p === 'string' ? p : `${p.description}${p.deadline_text ? ` (${p.deadline_text})` : ''}`
                        )}
                        accent="blue"
                      />
                      <ExtractBox
                        title={`Promises Made by ${m.contact_name}`}
                        items={(m.contact_promises || []).map((p) =>
                          typeof p === 'string' ? p : `${p.description}${p.deadline_text ? ` (${p.deadline_text})` : ''}`
                        )}
                        accent="violet"
                      />
                      <ExtractBox title="Action Items" items={m.action_items} />
                      <ExtractBox title="Follow-up Requirements" items={m.follow_ups} />
                      <ExtractBox title="Concerns & Risks" items={m.concerns} accent="rose" />
                      <ExtractBox title="Contact Preferences" items={m.contact_preferences} />
                    </div>

                    <div className="rounded-xl border border-slate-200 bg-white p-4">
                      <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-slate-400">
                        Raw Meeting Notes
                      </p>
                      <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700">{m.raw_notes}</p>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                      <div className="flex items-center gap-2 text-xs text-slate-500">
                        <Brain className="h-3.5 w-3.5 text-violet-500" />
                        Doc ID: <code className="rounded bg-white px-1.5 py-0.5 border border-slate-200">{m.hindsight_document_id || '—'}</code>
                      </div>
                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => handleReprocess(m.id)}
                          disabled={reprocessingId === m.id}
                          className="mm-btn-secondary px-3 py-1.5 text-xs"
                        >
                          <RefreshCw className={`h-3.5 w-3.5 ${reprocessingId === m.id ? 'animate-spin' : ''}`} />
                          Re-extract &amp; Sync Hindsight
                        </button>
                        <button
                          onClick={() => handleDelete(m)}
                          className="inline-flex items-center gap-1 rounded-xl border border-rose-200 bg-white px-3 py-1.5 text-xs font-medium text-rose-600 hover:bg-rose-50"
                        >
                          <Trash2 className="h-3.5 w-3.5" /> Delete
                        </button>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* New Meeting Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Log New Meeting"
        subtitle="Groq extracts structured decisions & promises; Hindsight retains the long-term memory."
        wide
      >
        <div className="mb-4 flex gap-2 rounded-xl bg-slate-100 p-1">
          <button
            type="button"
            onClick={() => setMode('manual')}
            className={`flex-1 rounded-lg py-2 text-xs font-semibold transition ${
              mode === 'manual' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-700'
            }`}
          >
            Manual Notes
          </button>
          <button
            type="button"
            onClick={() => setMode('upload')}
            className={`flex-1 rounded-lg py-2 text-xs font-semibold transition ${
              mode === 'upload' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-700'
            }`}
          >
            Upload TXT / PDF
          </button>
        </div>

        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mm-label">Contact *</label>
              <select
                required
                value={form.contact_id}
                onChange={(e) => setForm({ ...form, contact_id: e.target.value })}
                className="mm-input"
              >
                <option value="">Select contact...</option>
                {contacts.map((c) => (
                  <option key={c.id} value={c.id}>{c.name} {c.company ? `(${c.company})` : ''}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mm-label">Meeting Date *</label>
              <input
                type="date"
                required
                value={form.meeting_date}
                onChange={(e) => setForm({ ...form, meeting_date: e.target.value })}
                className="mm-input"
              />
            </div>
          </div>

          <div>
            <label className="mm-label">Meeting Title *</label>
            <input
              required
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="e.g. Q2 Proposal Review & Timeline"
              className="mm-input"
            />
          </div>

          {mode === 'manual' ? (
            <div>
              <label className="mm-label">Meeting Notes *</label>
              <textarea
                rows={7}
                value={form.raw_notes}
                onChange={(e) => setForm({ ...form, raw_notes: e.target.value })}
                placeholder="Paste transcript or key takeaways, promises made by both parties, deadlines, budgets, concerns..."
                className="mm-input"
              />
            </div>
          ) : (
            <div>
              <label className="mm-label">Upload Notes File (.txt, .md, .pdf) *</label>
              <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-200 bg-slate-50 px-6 py-8 text-center transition hover:border-blue-400 hover:bg-blue-50/30">
                <Upload className="mb-2 h-7 w-7 text-blue-500" />
                <span className="text-sm font-medium text-slate-700">
                  {file ? file.name : 'Click to select a TXT, MD, or PDF file'}
                </span>
                <span className="mt-1 text-xs text-slate-400">Max 10 MB • Validated server-side</span>
                <input
                  type="file"
                  accept=".txt,.md,.pdf"
                  className="hidden"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                />
              </label>
            </div>
          )}

          <label className="flex items-center gap-2.5 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={form.auto_process}
              onChange={(e) => setForm({ ...form, auto_process: e.target.checked })}
              className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
            />
            Extract summary &amp; commitments with Groq AI and retain in Hindsight automatically
          </label>

          <div className="flex justify-end gap-2.5 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="mm-btn-secondary">
              Cancel
            </button>
            <button type="submit" disabled={saving} className="mm-btn-primary">
              {saving ? 'Saving & Retaining...' : 'Save Meeting'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Follow-up Email Modal */}
      <Modal
        open={Boolean(emailModal)}
        onClose={() => setEmailModal(null)}
        title="Smart Follow-up Email"
        subtitle={emailModal?.meeting ? `To: ${emailModal.meeting.contact_name}` : ''}
        wide
      >
        {emailModal?.loading || emailLoading ? (
          <LoadingSpinner label="Drafting personalized follow-up email..." />
        ) : emailModal ? (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <StatusBadge status={emailModal.ai_status} />
                <span className="text-xs text-slate-500">
                  Hindsight memories used: <strong>{emailModal.memories_used_count ?? 0}</strong>
                </span>
              </div>
              <div className="flex items-center gap-2">
                {['formal', 'professional', 'conversational'].map((t) => (
                  <button
                    key={t}
                    onClick={() => {
                      setEmailTone(t);
                      openFollowUp(emailModal.meeting, t);
                    }}
                    className={`rounded-lg px-2.5 py-1 text-xs font-medium capitalize transition ${
                      emailModal.tone === t
                        ? 'bg-blue-600 text-white'
                        : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                    }`}
                  >
                    {t}
                  </button>
                ))}
              </div>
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
              <label className="mm-label">Email Body</label>
              <textarea readOnly rows={11} value={emailModal.body || ''} className="mm-input bg-slate-50 font-sans leading-relaxed" />
            </div>
            <div className="flex justify-end gap-2">
              <button onClick={() => setEmailModal(null)} className="mm-btn-secondary">Close</button>
              <button onClick={copyEmail} className="mm-btn-primary">
                <Copy className="h-4 w-4" /> Copy Email
              </button>
            </div>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}

function ExtractBox({ title, items = [], accent = 'slate' }) {
  const accentCls = {
    slate: 'border-slate-200 bg-white',
    blue: 'border-blue-100 bg-blue-50/40',
    violet: 'border-violet-100 bg-violet-50/40',
    rose: 'border-rose-100 bg-rose-50/40',
  }[accent];
  return (
    <div className={`rounded-xl border p-3.5 ${accentCls}`}>
      <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500">{title}</p>
      {items.length === 0 ? (
        <p className="text-xs italic text-slate-400">None extracted</p>
      ) : (
        <ul className="space-y-1.5 text-xs leading-relaxed text-slate-700">
          {items.map((it, idx) => (
            <li key={idx} className="flex gap-2">
              <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-slate-400" />
              <span>{it}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
