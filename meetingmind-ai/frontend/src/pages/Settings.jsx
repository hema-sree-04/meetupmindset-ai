import React, { useEffect, useState } from 'react';
import {
  Brain,
  CheckCircle2,
  Cpu,
  KeyRound,
  RefreshCw,
  RotateCcw,
  Save,
  Sparkles,
} from 'lucide-react';
import { api } from '../api';
import { LoadingSpinner, PageHeader, StatusBadge } from '../components/ui';

export default function Settings({ onNotify }) {
  const [status, setStatus] = useState(null);
  const [prefs, setPrefs] = useState(null);
  const [loading, setLoading] = useState(true);

  const [creds, setCreds] = useState({
    hindsight_api_url: '',
    hindsight_api_key: '',
    hindsight_bank_prefix: 'meetingmind',
    groq_api_key: '',
    groq_model: 'llama-3.3-70b-versatile',
  });
  const [savingCreds, setSavingCreds] = useState(false);
  const [savingPrefs, setSavingPrefs] = useState(false);
  const [feedback, setFeedback] = useState('');
  const [learning, setLearning] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [resetting, setResetting] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [st, pr] = await Promise.all([api.getSettingsStatus(), api.getPreferences()]);
      setStatus(st);
      setPrefs(pr);
      setCreds((c) => ({
        ...c,
        hindsight_api_url: st.hindsight?.url || 'https://api.hindsight.vectorize.io',
        hindsight_bank_prefix: st.hindsight?.bank_prefix || 'meetingmind',
        groq_model: st.groq?.model || 'llama-3.3-70b-versatile',
      }));
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const saveCredentials = async (e) => {
    e.preventDefault();
    setSavingCreds(true);
    try {
      const res = await api.updateSettings(creds);
      setStatus(res);
      setCreds((c) => ({ ...c, hindsight_api_key: '', groq_api_key: '' }));
      onNotify?.('Configuration saved to backend/.env and probed live.', 'success');
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setSavingCreds(false);
    }
  };

  const savePrefs = async (e) => {
    e.preventDefault();
    setSavingPrefs(true);
    try {
      const res = await api.updatePreferences({
        summary_length: prefs.summary_length,
        tone: prefs.tone,
        format_style: prefs.format_style,
        focus_area: prefs.focus_area,
        agenda_structure: prefs.agenda_structure,
        custom_instructions: prefs.custom_instructions,
      });
      setPrefs(res);
      onNotify?.(
        res.hindsight?.synced
          ? 'Preferences saved & learned inside Hindsight!'
          : 'Preferences saved locally & queued for Hindsight sync.',
        res.hindsight?.synced ? 'success' : 'warning'
      );
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setSavingPrefs(false);
    }
  };

  const teachPreference = async (e) => {
    e.preventDefault();
    if (!feedback.trim()) return;
    setLearning(true);
    try {
      const res = await api.learnPreferenceFeedback(feedback.trim());
      setPrefs(res);
      setFeedback('');
      onNotify?.(`Learned rule: "${res.learned_rule}"`, 'success');
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setLearning(false);
    }
  };

  const syncPending = async () => {
    setSyncing(true);
    try {
      const res = await api.syncPendingMemories();
      onNotify?.(res.message, res.ok ? 'success' : 'warning');
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setSyncing(false);
    }
  };

  const resetDemo = async () => {
    if (!window.confirm('Reset all contacts, meetings, and commitments back to the clean Hack With Hyderabad demo data (Sarah Johnson, etc.)?')) return;
    setResetting(true);
    try {
      const res = await api.resetDemoData();
      onNotify?.(res.message, 'success');
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setResetting(false);
    }
  };

  if (loading && !status) {
    return <LoadingSpinner label="Checking integration status..." />;
  }

  return (
    <div className="space-y-6 animate-fade-in-up">
      <PageHeader
        title="Settings & Learned Preferences"
        subtitle="Configure Hindsight & Groq credentials securely in backend/.env and teach MeetingMind your meeting prep style."
        actions={
          <button onClick={load} className="mm-btn-secondary text-xs">
            <RefreshCw className="h-3.5 w-3.5" /> Re-check Health
          </button>
        }
      />

      {/* Integration Status Cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div className="mm-card p-5">
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-violet-50 text-violet-600">
                <Brain className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Hindsight Memory Engine</h2>
                <p className="text-xs text-slate-500">{status?.hindsight?.url}</p>
              </div>
            </div>
            <StatusBadge status={status?.hindsight?.status || 'not_configured'} />
          </div>
          <p className="mt-3 text-xs leading-relaxed text-slate-600">{status?.hindsight?.message}</p>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <button onClick={syncPending} disabled={syncing} className="mm-btn-secondary py-1.5 text-xs">
              <RefreshCw className={`h-3.5 w-3.5 ${syncing ? 'animate-spin' : ''}`} />
              Sync Pending Memories
            </button>
            <span className="text-[11px] text-slate-400">
              API Key: {status?.secrets_masked?.hindsight_api_key_set ? 'Configured (hidden)' : 'Not set'}
            </span>
          </div>
        </div>

        <div className="mm-card p-5">
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
                <Cpu className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Groq LLM Inference</h2>
                <p className="text-xs text-slate-500">Model: {status?.groq?.model}</p>
              </div>
            </div>
            <StatusBadge status={status?.groq?.status || 'not_configured'} />
          </div>
          <p className="mt-3 text-xs leading-relaxed text-slate-600">{status?.groq?.message}</p>
          <p className="mt-3 text-[11px] text-slate-400">
            API Key: {status?.secrets_masked?.groq_api_key_set ? 'Configured (hidden)' : 'Not set'} • Never sent to browser
          </p>
        </div>
      </div>

      {/* Credential Configuration Form */}
      <form onSubmit={saveCredentials} className="mm-card p-6 space-y-4">
        <div className="flex items-center gap-2">
          <KeyRound className="h-4.5 w-4.5 text-blue-600" />
          <h2 className="text-base font-semibold text-slate-900">Configure API Credentials (Saved to backend/.env)</h2>
        </div>
        <p className="text-xs text-slate-500">
          Secrets are written strictly to <code className="rounded bg-slate-100 px-1.5 py-0.5">backend/.env</code> and never exposed back to the frontend. Leave a key field blank to keep the existing value.
        </p>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label className="mm-label">Hindsight API URL</label>
            <input
              value={creds.hindsight_api_url}
              onChange={(e) => setCreds({ ...creds, hindsight_api_url: e.target.value })}
              placeholder="https://api.hindsight.vectorize.io or http://localhost:8888"
              className="mm-input"
            />
          </div>
          <div>
            <label className="mm-label">Hindsight API Key (optional for local Docker)</label>
            <input
              type="password"
              value={creds.hindsight_api_key}
              onChange={(e) => setCreds({ ...creds, hindsight_api_key: e.target.value })}
              placeholder={status?.secrets_masked?.hindsight_api_key_set ? '•••••••• (already set)' : 'hsk_...'}
              className="mm-input"
            />
          </div>
          <div>
            <label className="mm-label">Groq API Key</label>
            <input
              type="password"
              value={creds.groq_api_key}
              onChange={(e) => setCreds({ ...creds, groq_api_key: e.target.value })}
              placeholder={status?.secrets_masked?.groq_api_key_set ? '•••••••• (already set)' : 'gsk_...'}
              className="mm-input"
            />
          </div>
          <div>
            <label className="mm-label">Groq Model</label>
            <input
              value={creds.groq_model}
              onChange={(e) => setCreds({ ...creds, groq_model: e.target.value })}
              placeholder="llama-3.3-70b-versatile"
              className="mm-input"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
          <button
            type="button"
            onClick={resetDemo}
            disabled={resetting}
            className="mm-btn-secondary text-xs text-rose-600 border-rose-200 hover:bg-rose-50"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            {resetting ? 'Resetting...' : 'Reset Demo Data'}
          </button>
          <button type="submit" disabled={savingCreds} className="mm-btn-primary">
            <Save className="h-4 w-4" />
            {savingCreds ? 'Saving & Checking...' : 'Save & Test Connection'}
          </button>
        </div>
      </form>

      {/* Learning User Preferences */}
      {prefs && (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
          <form onSubmit={savePrefs} className="mm-card p-6 space-y-4 xl:col-span-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Meeting Preparation Preferences</h2>
                <p className="text-xs text-slate-500">
                  Stored in Hindsight&apos;s user-preferences bank and applied to every future brief.
                </p>
              </div>
              <StatusBadge status={prefs.hindsight_sync_status} />
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="mm-label">Summary Length</label>
                <select
                  value={prefs.summary_length}
                  onChange={(e) => setPrefs({ ...prefs, summary_length: e.target.value })}
                  className="mm-input"
                >
                  <option value="concise">Concise (quick skim)</option>
                  <option value="balanced">Balanced</option>
                  <option value="detailed">Detailed</option>
                </select>
              </div>
              <div>
                <label className="mm-label">Tone</label>
                <select
                  value={prefs.tone}
                  onChange={(e) => setPrefs({ ...prefs, tone: e.target.value })}
                  className="mm-input"
                >
                  <option value="formal">Formal</option>
                  <option value="professional">Professional</option>
                  <option value="conversational">Conversational</option>
                </select>
              </div>
              <div>
                <label className="mm-label">Format Style</label>
                <select
                  value={prefs.format_style}
                  onChange={(e) => setPrefs({ ...prefs, format_style: e.target.value })}
                  className="mm-input"
                >
                  <option value="bullet_points">Bullet-point reports</option>
                  <option value="executive_memo">Executive memo</option>
                  <option value="structured_sections">Structured sections</option>
                </select>
              </div>
              <div>
                <label className="mm-label">Primary Focus</label>
                <select
                  value={prefs.focus_area}
                  onChange={(e) => setPrefs({ ...prefs, focus_area: e.target.value })}
                  className="mm-input"
                >
                  <option value="action_items">Action-item focused</option>
                  <option value="commitments">Commitments &amp; deadlines</option>
                  <option value="relationships">Relationship &amp; rapport</option>
                  <option value="strategic">Strategic decisions</option>
                </select>
              </div>
            </div>

            <div>
              <label className="mm-label">Preferred Meeting Agenda Structure</label>
              <textarea
                rows={4}
                value={prefs.agenda_structure}
                onChange={(e) => setPrefs({ ...prefs, agenda_structure: e.target.value })}
                className="mm-input"
              />
            </div>

            <div>
              <label className="mm-label">Custom Instructions</label>
              <textarea
                rows={3}
                value={prefs.custom_instructions}
                onChange={(e) => setPrefs({ ...prefs, custom_instructions: e.target.value })}
                className="mm-input"
              />
            </div>

            <div className="flex justify-end">
              <button type="submit" disabled={savingPrefs} className="mm-btn-violet">
                <Save className="h-4 w-4" />
                {savingPrefs ? 'Saving to Hindsight...' : 'Save Preferences'}
              </button>
            </div>
          </form>

          {/* Teach via Natural Language */}
          <div className="mm-card p-6 space-y-4">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4.5 w-4.5 text-violet-600" />
              <h2 className="text-base font-semibold text-slate-900">Teach the Agent</h2>
            </div>
            <p className="text-xs leading-relaxed text-slate-500">
              Tell MeetingMind how you want future briefs prepared — it extracts a reusable rule and saves it to Hindsight.
            </p>
            <form onSubmit={teachPreference} className="space-y-3">
              <textarea
                rows={3}
                value={feedback}
                onChange={(e) => setFeedback(e.target.value)}
                placeholder="e.g. Keep briefs super concise with bullet points and put overdue items first."
                className="mm-input"
              />
              <button type="submit" disabled={learning || !feedback.trim()} className="mm-btn-primary w-full">
                <Sparkles className="h-4 w-4" />
                {learning ? 'Learning...' : 'Teach Preference'}
              </button>
            </form>

            <div className="border-t border-slate-100 pt-4">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Learned Preference Rules
              </p>
              {(prefs.learned_notes || []).length === 0 ? (
                <p className="text-xs text-slate-400">No rules learned yet.</p>
              ) : (
                <ul className="space-y-2">
                  {prefs.learned_notes.map((n, i) => (
                    <li key={i} className="flex gap-2 rounded-xl bg-violet-50/50 p-2.5 text-xs text-slate-700 border border-violet-100">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-violet-500" />
                      <span>{n}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
