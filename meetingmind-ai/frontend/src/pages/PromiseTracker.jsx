import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  ListChecks,
  Plus,
  RotateCcw,
  Trash2,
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

export default function PromiseTracker({ navContext, onClearContext, onNotify }) {
  const [items, setItems] = useState([]);
  const [counts, setCounts] = useState({ all: 0, pending: 0, overdue: 0, completed: 0 });
  const [contacts, setContacts] = useState([]);
  const [statusFilter, setStatusFilter] = useState('all');
  const [ownerFilter, setOwnerFilter] = useState('all');
  const [contactFilter, setContactFilter] = useState('');
  const [loading, setLoading] = useState(true);

  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({
    contact_id: '',
    description: '',
    owner_type: 'user',
    owner_name: 'You',
    deadline: '',
    deadline_text: '',
  });
  const [saving, setSaving] = useState(false);

  const load = async (s = statusFilter, o = ownerFilter, c = contactFilter) => {
    setLoading(true);
    try {
      const [cList, res] = await Promise.all([
        contacts.length ? Promise.resolve(contacts) : api.listContacts(),
        api.listCommitments({
          status: s === 'all' ? undefined : s,
          owner_type: o === 'all' ? undefined : o,
          contact_id: c || undefined,
        }),
      ]);
      if (!contacts.length) setContacts(cList);
      setItems(res.items || []);
      setCounts(res.counts || { all: 0, pending: 0, overdue: 0, completed: 0 });
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load('all', 'all', '');
  }, []);

  useEffect(() => {
    if (navContext?.filter) {
      setStatusFilter(navContext.filter);
      load(navContext.filter, ownerFilter, contactFilter);
      onClearContext?.();
    }
  }, [navContext]);

  const handleStatusChange = (val) => {
    setStatusFilter(val);
    load(val, ownerFilter, contactFilter);
  };

  const handleOwnerChange = (val) => {
    setOwnerFilter(val);
    load(statusFilter, val, contactFilter);
  };

  const handleContactChange = (val) => {
    setContactFilter(val);
    load(statusFilter, ownerFilter, val);
  };

  const toggleComplete = async (item) => {
    const nextStatus = item.computed_status === 'completed' ? 'pending' : 'completed';
    try {
      const res = await api.updateCommitment(item.id, { status: nextStatus });
      const hsSynced = res.hindsight?.synced;
      onNotify?.(
        nextStatus === 'completed'
          ? `Marked completed${hsSynced ? ' & updated in Hindsight!' : '.'}`
          : 'Reopened commitment.',
        'success'
      );
      await load();
    } catch (err) {
      onNotify?.(err.message, 'error');
    }
  };

  const handleDelete = async (item) => {
    if (!window.confirm('Remove this commitment from the tracker?')) return;
    try {
      await api.deleteCommitment(item.id);
      onNotify?.('Commitment deleted.', 'success');
      await load();
    } catch (err) {
      onNotify?.(err.message, 'error');
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!form.contact_id || !form.description.trim()) return;
    setSaving(true);
    try {
      const selectedContact = contacts.find((c) => String(c.id) === String(form.contact_id));
      await api.createCommitment({
        contact_id: Number(form.contact_id),
        description: form.description,
        owner_type: form.owner_type,
        owner_name: form.owner_type === 'user' ? 'You' : selectedContact?.name || form.owner_name || 'Contact',
        deadline: form.deadline || null,
        deadline_text: form.deadline_text || null,
      });
      onNotify?.('Commitment added to tracker & queued for Hindsight.', 'success');
      setModalOpen(false);
      setForm({ contact_id: form.contact_id, description: '', owner_type: 'user', owner_name: 'You', deadline: '', deadline_text: '' });
      await load();
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  const tabs = [
    { key: 'all', label: 'All', count: counts.all, icon: ListChecks },
    { key: 'overdue', label: 'Overdue', count: counts.overdue, icon: AlertTriangle, color: 'text-rose-600' },
    { key: 'pending', label: 'Pending', count: counts.pending, icon: Clock, color: 'text-amber-600' },
    { key: 'completed', label: 'Completed', count: counts.completed, icon: CheckCircle2, color: 'text-emerald-600' },
  ];

  return (
    <div className="space-y-6 animate-fade-in-up">
      <PageHeader
        title="Promise Tracker"
        subtitle="Automatically flags overdue commitments based on due dates and syncs status changes to Hindsight."
        actions={
          <button
            onClick={() => {
              setForm((f) => ({ ...f, contact_id: f.contact_id || (contacts[0]?.id ? String(contacts[0].id) : '') }));
              setModalOpen(true);
            }}
            className="mm-btn-primary"
          >
            <Plus className="h-4 w-4" />
            Add Commitment
          </button>
        }
      />

      {/* Filter Summary Cards */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {tabs.map((t) => {
          const Icon = t.icon;
          const active = statusFilter === t.key;
          return (
            <button
              key={t.key}
              onClick={() => handleStatusChange(t.key)}
              className={`mm-card flex items-center justify-between p-4 text-left transition ${
                active ? 'border-blue-400 bg-blue-50/40 ring-2 ring-blue-100' : 'hover:border-slate-300'
              }`}
            >
              <div>
                <p className="text-xs font-medium text-slate-500">{t.label}</p>
                <p className="mt-1 text-2xl font-bold text-slate-900">{t.count}</p>
              </div>
              <Icon className={`h-6 w-6 ${t.color || 'text-blue-600'}`} />
            </button>
          );
        })}
      </div>

      {/* Filters Row */}
      <div className="mm-card flex flex-wrap items-center gap-3 p-4">
        <div className="flex items-center gap-1.5 rounded-xl bg-slate-100 p-1">
          {[
            { k: 'all', label: 'All Owners' },
            { k: 'user', label: 'My Promises' },
            { k: 'contact', label: 'Their Promises' },
          ].map((o) => (
            <button
              key={o.k}
              onClick={() => handleOwnerChange(o.k)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                ownerFilter === o.k ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-800'
              }`}
            >
              {o.label}
            </button>
          ))}
        </div>
        <select
          value={contactFilter}
          onChange={(e) => handleContactChange(e.target.value)}
          className="mm-input w-auto py-2"
        >
          <option value="">All contacts</option>
          {contacts.map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
      </div>

      {/* Table / List */}
      {loading ? (
        <LoadingSpinner label="Loading commitments..." />
      ) : items.length === 0 ? (
        <EmptyState
          icon={CheckCircle2}
          title="No commitments match this filter"
          description="Try switching filter tabs or log a meeting so MeetingMind extracts promises automatically."
        />
      ) : (
        <div className="mm-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-100 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-3.5">Commitment</th>
                  <th className="px-4 py-3.5">Owner</th>
                  <th className="px-4 py-3.5">Contact</th>
                  <th className="px-4 py-3.5">Deadline</th>
                  <th className="px-4 py-3.5">Status</th>
                  <th className="px-5 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((c) => {
                  const done = c.computed_status === 'completed';
                  return (
                    <tr key={c.id} className="transition hover:bg-slate-50/60">
                      <td className="max-w-md px-5 py-4">
                        <p className={`font-medium ${done ? 'line-through text-slate-400' : 'text-slate-900'}`}>
                          {c.description}
                        </p>
                        {c.meeting_title && (
                          <p className="mt-0.5 text-xs text-slate-500">Source: {c.meeting_title}</p>
                        )}
                      </td>
                      <td className="px-4 py-4">
                        <span
                          className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
                            c.owner_type === 'user'
                              ? 'bg-blue-50 text-blue-700'
                              : 'bg-violet-50 text-violet-700'
                          }`}
                        >
                          {c.owner_name}
                        </span>
                      </td>
                      <td className="px-4 py-4 text-slate-700">
                        <p className="font-medium">{c.contact_name}</p>
                        {c.contact_company && <p className="text-xs text-slate-400">{c.contact_company}</p>}
                      </td>
                      <td className="px-4 py-4 whitespace-nowrap text-xs text-slate-600">
                        <p className="font-medium">{c.deadline ? formatDate(c.deadline) : 'Unspecified'}</p>
                        {c.deadline_text && <p className="text-slate-400">{c.deadline_text}</p>}
                      </td>
                      <td className="px-4 py-4">
                        <StatusBadge status={c.computed_status} />
                      </td>
                      <td className="px-5 py-4 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            onClick={() => toggleComplete(c)}
                            className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
                              done
                                ? 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                                : 'bg-emerald-50 text-emerald-700 hover:bg-emerald-100'
                            }`}
                          >
                            {done ? <RotateCcw className="h-3.5 w-3.5" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
                            {done ? 'Reopen' : 'Complete'}
                          </button>
                          <button
                            onClick={() => handleDelete(c)}
                            className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                            title="Delete"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Add Commitment Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Add Commitment"
        subtitle="Track a promise made by you or a contact. Past deadlines automatically flag as Overdue."
      >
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
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mm-label">Responsible Party *</label>
              <select
                value={form.owner_type}
                onChange={(e) => setForm({ ...form, owner_type: e.target.value })}
                className="mm-input"
              >
                <option value="user">You</option>
                <option value="contact">Contact</option>
              </select>
            </div>
          </div>
          <div>
            <label className="mm-label">Commitment Description *</label>
            <textarea
              required
              rows={3}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="e.g. Send revised pricing breakdown before Friday's call"
              className="mm-input"
            />
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mm-label">Deadline Date</label>
              <input
                type="date"
                value={form.deadline}
                onChange={(e) => setForm({ ...form, deadline: e.target.value })}
                className="mm-input"
              />
            </div>
            <div>
              <label className="mm-label">Deadline Label</label>
              <input
                value={form.deadline_text}
                onChange={(e) => setForm({ ...form, deadline_text: e.target.value })}
                placeholder="e.g. Friday EOD"
                className="mm-input"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="mm-btn-secondary">Cancel</button>
            <button type="submit" disabled={saving} className="mm-btn-primary">
              {saving ? 'Saving...' : 'Add Commitment'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
