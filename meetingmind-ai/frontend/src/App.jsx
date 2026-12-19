import React, { useEffect, useState } from 'react';
import {
  Brain,
  CalendarClock,
  CheckSquare,
  LayoutDashboard,
  Menu,
  Settings as SettingsIcon,
  Sparkles,
  Users,
  X,
} from 'lucide-react';
import { api } from './api';
import { Toast } from './components/ui';
import Dashboard from './pages/Dashboard';
import Contacts from './pages/Contacts';
import Meetings from './pages/Meetings';
import PromiseTracker from './pages/PromiseTracker';
import MeetingPreparation from './pages/MeetingPreparation';
import MemoryExplorer from './pages/MemoryExplorer';
import Settings from './pages/Settings';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'contacts', label: 'Contacts', icon: Users },
  { id: 'meetings', label: 'Meetings', icon: CalendarClock },
  { id: 'promises', label: 'Promise Tracker', icon: CheckSquare },
  { id: 'prepare', label: 'Meeting Preparation', icon: Sparkles, highlight: true },
  { id: 'memory', label: 'Memory Explorer', icon: Brain },
  { id: 'settings', label: 'Settings', icon: SettingsIcon },
];

export default function App() {
  const [page, setPage] = useState('dashboard');
  const [navContext, setNavContext] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [toast, setToast] = useState(null);
  const [health, setHealth] = useState(null);

  useEffect(() => {
    api.getHealth().then(setHealth).catch(() => setHealth(null));
  }, [page]);

  const notify = (message, type = 'success') => {
    setToast({ message, type });
    setTimeout(() => setToast((curr) => (curr?.message === message ? null : curr)), 4500);
  };

  const navigate = (targetPage, context = null) => {
    setPage(targetPage);
    setNavContext(context);
    setSidebarOpen(false);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const renderPage = () => {
    const common = { navContext, onClearContext: () => setNavContext(null), onNavigate: navigate, onNotify: notify };
    switch (page) {
      case 'contacts':
        return <Contacts {...common} />;
      case 'meetings':
        return <Meetings {...common} />;
      case 'promises':
        return <PromiseTracker {...common} />;
      case 'prepare':
        return <MeetingPreparation {...common} />;
      case 'memory':
        return <MemoryExplorer {...common} />;
      case 'settings':
        return <Settings {...common} />;
      case 'dashboard':
      default:
        return <Dashboard onNavigate={navigate} onNotify={notify} />;
    }
  };

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/25 backdrop-blur-[1px] lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-slate-200/80 bg-white transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Brand */}
        <div className="flex h-16 items-center justify-between border-b border-slate-100 px-5">
          <button
            onClick={() => navigate('dashboard')}
            className="flex items-center gap-2.5 text-left"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-violet-600 text-white shadow-sm">
              <Brain className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm font-bold leading-tight tracking-tight text-slate-900">
                MeetingMind <span className="text-blue-600">AI</span>
              </p>
              <p className="text-[10px] font-medium text-slate-400">Hindsight Memory Agent</p>
            </div>
          </button>
          <button
            onClick={() => setSidebarOpen(false)}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 lg:hidden"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Navigation */}
        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = page === item.id;
            return (
              <button
                key={item.id}
                onClick={() => navigate(item.id)}
                className={`flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                  active
                    ? item.highlight
                      ? 'bg-violet-50 text-violet-700 ring-1 ring-violet-200/70'
                      : 'bg-blue-50 text-blue-700 ring-1 ring-blue-200/70'
                    : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                }`}
              >
                <Icon
                  className={`h-[18px] w-[18px] ${
                    active ? (item.highlight ? 'text-violet-600' : 'text-blue-600') : 'text-slate-400'
                  }`}
                />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Footer Integration Status */}
        <div className="border-t border-slate-100 p-4">
          <button
            onClick={() => navigate('settings')}
            className="w-full rounded-xl border border-slate-200/80 bg-slate-50 p-3 text-left transition hover:border-blue-200"
          >
            <p className="mb-2 text-[10px] font-semibold uppercase tracking-wide text-slate-400">
              System Status
            </p>
            <div className="space-y-1.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-slate-600">Hindsight</span>
                <span
                  className={`inline-flex items-center gap-1 font-medium ${
                    health?.hindsight_configured ? 'text-emerald-600' : 'text-amber-600'
                  }`}
                >
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      health?.hindsight_configured ? 'bg-emerald-500' : 'bg-amber-500'
                    }`}
                  />
                  {health?.hindsight_configured ? 'Ready' : 'Setup'}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-600">Groq LLM</span>
                <span
                  className={`inline-flex items-center gap-1 font-medium ${
                    health?.groq_configured ? 'text-emerald-600' : 'text-amber-600'
                  }`}
                >
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      health?.groq_configured ? 'bg-emerald-500' : 'bg-amber-500'
                    }`}
                  />
                  {health?.groq_configured ? 'Ready' : 'Setup'}
                </span>
              </div>
            </div>
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Mobile Bar */}
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-slate-200/80 bg-white/95 px-4 backdrop-blur lg:hidden">
          <button
            onClick={() => setSidebarOpen(true)}
            className="rounded-lg p-2 text-slate-600 hover:bg-slate-100"
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="text-sm font-bold text-slate-900">
            MeetingMind <span className="text-blue-600">AI</span>
          </span>
          <button
            onClick={() => navigate('prepare')}
            className="rounded-lg bg-blue-50 p-2 text-blue-600"
            aria-label="Prepare for meeting"
          >
            <Sparkles className="h-4 w-4" />
          </button>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6 lg:p-8">
          {renderPage()}
        </main>
      </div>

      <Toast toast={toast} onDismiss={() => setToast(null)} />
    </div>
  );
}
