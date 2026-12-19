import React, { useEffect, useState } from 'react';
import {
  Brain,
  Building2,
  CalendarClock,
  Edit3,
  Mail,
  Plus,
  Search,
  Sparkles,
  Trash2,
  User,
  Users,
} from 'lucide-react';
import { api } from '../api';
import {
  EmptyState,
  LoadingSpinner,
  Modal,
  PageHeader,
  StatusBadge,
  formatDate,
  initials,
} from '../components/ui';

const EMPTY_FORM = { name: '', email: '', company: '', designation: '', notes: '' };

export default function Contacts({ navContext, onClearContext, onNavigate, onNotify }) {
  const [contacts, setContacts] = useState([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);

  const fetchContacts = async (q = search) => {
    setLoading(true);
    try {
      const list = await api.listContacts(q);
      setContacts(list);
      if (!selectedId && list.length > 0 && !navContext?.contactId) {
        setSelectedId(list[0].id);
      }
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  const fetchDetail = async (id) => {
    if (!id) {
      setDetail(null);
      return;
    }
    setDetailLoading(true);
    try {
      const d = await api.getContact(id);
      setDetail(d);
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setDetailLoading(false);
    }
  };

  useEffect(() => {
    fetchContacts('');
  }, []);

  useEffect(() => {
    if (navContext?.openNew) {
      openCreate();
      onClearContext?.();
    } else if (navContext?.contactId) {
      setSelectedId(navContext.contactId);
      onClearContext?.();
    }
  }, [navContext]);

  useEffect(() => {
    fetchDetail(selectedId);
  }, [selectedId]);

  useEffect(() => {
    const timer = setTimeout(() => fetchContacts(search), 220);
    return () => clearTimeout(timer);
  }, [search]);

  const openCreate = () => {
    setEditing(null);
    setForm(EMPTY_FORM);
    setModalOpen(true);
  };

  const openEdit = (contact) => {
    setEditing(contact);
    setForm({
      name: contact.name || '',
      email: contact.email || '',
      company: contact.company || '',
      designation: contact.designation || '',
      notes: contact.notes || '',
    });
    setModalOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    if (!form.name.trim()) return;
    setSaving(true);
    try {
      if (editing) {
        await api.updateContact(editing.id, form);
        onNotify?.(`Updated ${form.name}.`, 'success');
      } else {
        const created = await api.createContact(form);
        onNotify?.(`Added ${created.name} with Hindsight bank ${created.hindsight_bank_id}.`, 'success');
        setSelectedId(created.id);
      }
      setModalOpen(false);
      await fetchContacts(search);
      if (editing && editing.id === selectedId) await fetchDetail(selectedId);
    } catch (err) {
      onNotify?.(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (contact) => {
    if (!window.confirm(`Delete ${contact.name} and all associated meetings and commitments?`)) return;
    try {
      await api.deleteContact(contact.id);
      onNotify?.(`Deleted ${contact.name}.`, 'success');
      if (selectedId === contact.id) {
        setSelectedId(null);
        setDetail(null);
      }
      await fetchContacts(search);
    } catch (err) {
      onNotify?.(err.message, 'error');
    }
  };

  return (
    <div className="space-y-6 animate-fade-in-up">
      <PageHeader
        title="Contacts"
        subtitle="Each contact has an isolated Hindsight memory bank tracking every conversation and promise."
        actions={
          <button onClick={openCreate} className="mm-btn-primary">
            <Plus className="h-4 w-4" />
            Add Contact
          </button>
        }
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left List */}
        <div className="space-y-3 lg:col-span-4">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search contacts, companies..."
              className="mm-input pl-10"
            />
          </div>

          {loading ? (
            <LoadingSpinner label="Loading contacts..." />
          ) : contacts.length === 0 ? (
            <EmptyState
              icon={Users}
              title="No contacts found"
              description="Add a contact to start building persistent Hindsight memory for your meetings."
              action={<button onClick={openCreate} className="mm-btn-primary">Add First Contact</button>}
            />
          ) : (
            <div className="space-y-2.5">
              {contacts.map((c) => {
                const active = selectedId === c.id;
                return (
                  <button
                    key={c.id}
                    onClick={() => setSelectedId(c.id)}
                    className={`mm-card w-full p-4 text-left transition ${
                      active
                        ? 'border-blue-400 bg-blue-50/40 ring-2 ring-blue-100'
                        : 'hover:border-slate-300'
                    }`}
                  >
                    <div className="flex items-start gap-3">
                      <div
                        className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-sm font-semibold ${
                          active ? 'bg-blue-600 text-white' : 'bg-blue-50 text-blue-700'
                        }`}
                      >
                        {initials(c.name)}
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-semibold text-slate-900">{c.name}</p>
                        <p className="truncate text-xs text-slate-500">
                          {c.designation || 'Contact'}
                          {c.company ? ` • ${c.company}` : ''}
                        </p>
                        <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] font-medium text-slate-500">
                          <span>{c.meeting_count} meetings</span>
                          {c.overdue_commitments > 0 && (
                            <span className="rounded-full bg-rose-50 px-2 py-0.5 text-rose-700">
                              {c.overdue_commitments} overdue
                            </span>
                          )}
                          {c.pending_commitments > 0 && (
                            <span className="rounded-full bg-amber-50 px-2 py-0.5 text-amber-700">
                              {c.pending_commitments} pending
                            </span>
                          )}
                        </div>
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* Right Detail Panel */}
        <div className="lg:col-span-8">
          {detailLoading ? (
            <div className="mm-card p-8">
              <LoadingSpinner label="Loading contact profile..." />
            </div>
          ) : !detail ? (
            <EmptyState
              icon={User}
              title="Select a contact"
              description="Choose a contact from the list to inspect their complete meeting history, commitments, and Hindsight memory bank."
            />
          ) : (
            <div className="space-y-5">
              {/* Profile Card */}
              <div className="mm-card p-6">
                <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                  <div className="flex items-start gap-4">
                    <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-blue-600 text-lg font-bold text-white shadow-sm">
                      {initials(detail.name)}
                    </div>
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-xl font-bold text-slate-900">{detail.name}</h2>
                        {detail.hindsight_bank_id && (
                          <span className="inline-flex items-center gap-1 rounded-full border border-violet-200 bg-violet-50 px-2.5 py-0.5 text-[11px] font-medium text-violet-700">
                            <Brain className="h-3 w-3" />
                            {detail.hindsight_bank_id}
                          </span>
                        )}
                      </div>
                      <div className="mt-1 flex flex-wrap items-center gap-3 text-sm text-slate-600">
                        {detail.designation && <span>{detail.designation}</span>}
                        {detail.company && (
                          <span className="inline-flex items-center gap-1">
                            <Building2 className="h-3.5 w-3.5 text-slate-400" />
                            {detail.company}
                          </span>
                        )}
                        {detail.email && (
                          <span className="inline-flex items-center gap-1">
                            <Mail className="h-3.5 w-3.5 text-slate-400" />
                            {detail.email}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <button onClick={() => openEdit(detail)} className="mm-btn-secondary px-3 py-2 text-xs">
                      <Edit3 className="h-3.5 w-3.5" /> Edit
                    </button>
                    <button
                      onClick={() => handleDelete(detail)}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-white px-3 py-2 text-xs font-medium text-rose-600 transition hover:bg-rose-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" /> Delete
                    </button>
                  </div>
                </div>

                {detail.notes && (
                  <p className="mt-4 rounded-xl bg-slate-50 p-3.5 text-sm leading-relaxed text-slate-600">
                    {detail.notes}
                  </p>
                )}

                <div className="mt-4 flex flex-wrap gap-2.5">
                  <button
                    onClick={() => onNavigate('prepare', { contactId: detail.id, autoRun: true })}
                    className="mm-btn-primary text-xs"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    Prepare for Meeting
                  </button>
                  <button
                    onClick={() => onNavigate('meetings', { contactId: detail.id, openNew: true })}
                    className="mm-btn-secondary text-xs"
                  >
                    <CalendarClock className="h-3.5 w-3.5" />
                    Log New Meeting
                  </button>
                  <button
                    onClick={() => onNavigate('memory', { contactId: detail.id })}
                    className="mm-btn-violet text-xs"
                  >
                    <Brain className="h-3.5 w-3.5" />
                    Explore Memory Bank
                  </button>
                </div>
              </div>

              {/* Commitments */}
              <div className="mm-card p-5">
                <h3 className="mb-3 text-sm font-semibold text-slate-900">
                  Tracked Commitments ({detail.commitments?.length || 0})
                </h3>
                {(detail.commitments || []).length === 0 ? (
                  <p className="text-sm text-slate-500">No commitments tracked for this contact yet.</p>
                ) : (
                  <div className="space-y-2.5">
                    {detail.commitments.map((c) => (
                      <div
                        key={c.id}
                        className="flex flex-col gap-2 rounded-xl border border-slate-100 bg-slate-50/70 p-3.5 sm:flex-row sm:items-center sm:justify-between"
                      >
                        <div>
                          <p className="text-sm font-medium text-slate-900">{c.description}</p>
                          <p className="mt-0.5 text-xs text-slate-500">
                            Owner: {c.owner_name} ({c.owner_type === 'user' ? 'You' : 'Contact'}) • Due:{' '}
                            {c.deadline ? formatDate(c.deadline) : c.deadline_text || 'Unspecified'}
                            {c.meeting_title ? ` • From: ${c.meeting_title}` : ''}
                          </p>
                        </div>
                        <StatusBadge status={c.computed_status} />
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Meeting History */}
              <div className="mm-card p-5">
                <h3 className="mb-3 text-sm font-semibold text-slate-900">
                  Meeting History ({detail.meetings?.length || 0})
                </h3>
                {(detail.meetings || []).length === 0 ? (
                  <p className="text-sm text-slate-500">No meetings recorded yet.</p>
                ) : (
                  <div className="space-y-3">
                    {detail.meetings.map((m) => (
                      <div key={m.id} className="rounded-xl border border-slate-100 bg-slate-50/60 p-4">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <p className="text-sm font-semibold text-slate-900">{m.title}</p>
                            <p className="text-xs text-slate-500">{formatDate(m.meeting_date)}</p>
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            <StatusBadge status={m.hindsight_sync_status} />
                          </div>
                        </div>
                        <p className="mt-2 text-sm leading-relaxed text-slate-600">
                          {m.summary || m.raw_notes}
                        </p>
                        {(m.topics || []).length > 0 && (
                          <div className="mt-2.5 flex flex-wrap gap-1.5">
                            {m.topics.map((t, i) => (
                              <span
                                key={i}
                                className="rounded-lg bg-white px-2 py-0.5 text-[11px] font-medium text-slate-600 border border-slate-200"
                              >
                                {t}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Add / Edit Contact Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Edit ${editing.name}` : 'Add New Contact'}
        subtitle="A dedicated Hindsight memory bank ID will be assigned automatically."
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div>
            <label className="mm-label">Full Name *</label>
            <input
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder="e.g. Sarah Johnson"
              className="mm-input"
            />
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mm-label">Email</label>
              <input
                type="email"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                placeholder="sarah@company.com"
                className="mm-input"
              />
            </div>
            <div>
              <label className="mm-label">Company</label>
              <input
                value={form.company}
                onChange={(e) => setForm({ ...form, company: e.target.value })}
                placeholder="NorthStar Retail"
                className="mm-input"
              />
            </div>
          </div>
          <div>
            <label className="mm-label">Designation / Role</label>
            <input
              value={form.designation}
              onChange={(e) => setForm({ ...form, designation: e.target.value })}
              placeholder="Head of Digital Experience"
              className="mm-input"
            />
          </div>
          <div>
            <label className="mm-label">Background Notes</label>
            <textarea
              rows={3}
              value={form.notes}
              onChange={(e) => setForm({ ...form, notes: e.target.value })}
              placeholder="Preferences, priorities, communication style..."
              className="mm-input"
            />
          </div>
          <div className="flex justify-end gap-2.5 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="mm-btn-secondary">
              Cancel
            </button>
            <button type="submit" disabled={saving} className="mm-btn-primary">
              {saving ? 'Saving...' : editing ? 'Save Changes' : 'Create Contact'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
