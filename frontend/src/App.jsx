import React, { useCallback, useEffect, useState } from 'react';
import {
  ArrowLeft,
  Bell,
  History,
  LayoutGrid,
  Loader2,
  LogOut,
  Menu,
  PackageSearch,
  PlusCircle,
  SearchCheck,
  ShieldAlert,
  ShieldCheck,
  X,
} from 'lucide-react';
import { api, getToken, setToken } from './api';
import AdminPanelView from './components/AdminPanelView';
import AuthView from './components/AuthView';
import BrowseReportsView from './components/BrowseReportsView';
import DashboardView from './components/DashboardView';
import HistoryView from './components/HistoryView';
import MatchesView from './components/MatchesView';
import NotificationsView from './components/NotificationsView';
import ReportFormView from './components/ReportFormView';

const DEFAULT_CATEGORIES = [
  'Electronics',
  'Bags & Backpacks',
  'ID & Cards',
  'Keys & Lanyards',
  'Clothing & Accessories',
  'Academic & Books',
  'Bottles & Tumblers',
  'Jewelry & Watches',
  'Sports & Gear',
  'Other',
];

export default function App() {
  const [health, setHealth] = useState(null);
  const [user, setUser] = useState(null);
  const [booting, setBooting] = useState(true);
  const [activeTab, setActiveTab] = useState('dashboard');
  const [tabHistory, setTabHistory] = useState(['dashboard']);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [dashboardData, setDashboardData] = useState(null);
  const [selectedReportId, setSelectedReportId] = useState('');
  const [unreadCount, setUnreadCount] = useState(0);

  const loadDashboard = useCallback(async () => {
    try {
      const dash = await api.dashboard();
      setDashboardData(dash);
      setUnreadCount(dash.stats?.unread_notifications || 0);
    } catch {
      // ignore transient errors
    }
  }, []);

  useEffect(() => {
    const init = async () => {
      try {
        const h = await api.health();
        setHealth(h);
      } catch {
        setHealth({ status: 'offline', categories: DEFAULT_CATEGORIES });
      }

      const tok = getToken();
      if (tok) {
        try {
          const me = await api.me();
          setUser(me.user);
          await loadDashboard();
        } catch {
          setToken('');
          setUser(null);
        }
      }
      setBooting(false);
    };
    init();
  }, [loadDashboard]);

  useEffect(() => {
    const onPopState = (e) => {
      const prevTab = e.state?.tab;
      if (prevTab) {
        setActiveTab(prevTab);
        setSelectedReportId('');
      }
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  const handleAuthSuccess = async (token, authUser) => {
    setToken(token);
    setUser(authUser);
    setActiveTab('dashboard');
    setTabHistory(['dashboard']);
    await loadDashboard();
  };

  const handleLogout = () => {
    setToken('');
    setUser(null);
    setDashboardData(null);
    setActiveTab('dashboard');
    setTabHistory(['dashboard']);
  };

  const navigate = (tabId) => {
    setMobileMenuOpen(false);
    if (tabId !== activeTab) {
      setTabHistory((prev) => [...prev, tabId]);
      window.history.pushState({ tab: tabId }, '');
    }
    setActiveTab(tabId);
    if (tabId === 'dashboard') loadDashboard();
  };

  const handleGoBack = () => {
    setMobileMenuOpen(false);
    setSelectedReportId('');
    setTabHistory((prev) => {
      if (prev.length > 1) {
        const next = prev.slice(0, -1);
        const target = next[next.length - 1];
        setActiveTab(target);
        if (target === 'dashboard') loadDashboard();
        return next;
      }
      setActiveTab('dashboard');
      loadDashboard();
      return ['dashboard'];
    });
  };

  if (booting) {
    return (
      <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center gap-3">
        <Loader2 className="w-7 h-7 text-blue-600 animate-spin" />
        <p className="text-sm font-medium text-slate-500">Loading TrackBack Campus...</p>
      </div>
    );
  }

  if (!user) {
    return <AuthView health={health} onAuthSuccess={handleAuthSuccess} />;
  }

  const categories = health?.categories || DEFAULT_CATEGORIES;
  const pendingVerCount = dashboardData?.stats?.pending_verification || 0;

  const navItems = [
    { id: 'dashboard', label: 'Overview', icon: LayoutGrid },
    { id: 'report', label: 'Report', icon: PlusCircle },
    { id: 'browse', label: 'Browse', icon: PackageSearch },
    { id: 'matches', label: 'Verification', icon: ShieldCheck, badge: pendingVerCount },
    { id: 'history', label: 'History', icon: History },
  ];
  if (user.role === 'admin') {
    navItems.push({ id: 'admin', label: 'Admin', icon: ShieldAlert });
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
      {/* Sleek Minimal Top Navigation Shell */}
      <header className="sticky top-0 z-30 bg-white/85 backdrop-blur-md border-b border-slate-200/80">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-3">
          {/* Left: Back button + Brand */}
          <div className="flex items-center gap-2.5">
            {(activeTab !== 'dashboard' || tabHistory.length > 1) && (
              <button
                type="button"
                onClick={handleGoBack}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl border border-slate-200 bg-slate-50 hover:bg-slate-100 text-xs font-semibold text-slate-700 transition cursor-pointer"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                Back
              </button>
            )}

            <button
              type="button"
              onClick={() => navigate('dashboard')}
              className="flex items-center gap-2.5 cursor-pointer"
            >
              <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-blue-600 to-sky-500 text-white flex items-center justify-center shadow-xs">
                <SearchCheck className="w-4 h-4" />
              </div>
              <span className="font-bold text-base tracking-tight text-slate-900">TrackBack Campus</span>
            </button>
          </div>

          {/* Center: Clean Pill Navigation (Desktop) */}
          <nav className="hidden md:flex items-center gap-1 bg-slate-100/90 p-1 rounded-2xl">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => navigate(item.id)}
                  className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-semibold transition cursor-pointer ${
                    active
                      ? 'bg-white text-blue-600 shadow-xs'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{item.label}</span>
                  {item.badge > 0 && (
                    <span className="px-1.5 py-0.2 rounded-full text-[10px] font-bold bg-blue-600 text-white">
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>

          {/* Right: Notifications, User, Logout & Mobile Toggle */}
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => navigate('notifications')}
              className={`relative p-2 rounded-xl transition cursor-pointer ${
                activeTab === 'notifications'
                  ? 'bg-blue-50 text-blue-600'
                  : 'text-slate-500 hover:bg-slate-100'
              }`}
              title="Notifications"
            >
              <Bell className="w-4 h-4" />
              {unreadCount > 0 && (
                <span className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-blue-600" />
              )}
            </button>

            <div className="hidden sm:flex items-center gap-2 pl-2 border-l border-slate-200">
              <div className="w-7 h-7 rounded-full bg-blue-100 text-blue-700 font-bold text-xs flex items-center justify-center">
                {(user.name || 'U').charAt(0).toUpperCase()}
              </div>
              <span className="text-xs font-semibold text-slate-700 max-w-[110px] truncate">
                {user.name}
              </span>
            </div>

            <button
              type="button"
              onClick={handleLogout}
              title="Sign Out"
              className="p-2 rounded-xl text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition cursor-pointer"
            >
              <LogOut className="w-4 h-4" />
            </button>

            <button
              type="button"
              onClick={() => setMobileMenuOpen((v) => !v)}
              className="md:hidden p-2 rounded-xl text-slate-600 hover:bg-slate-100 cursor-pointer"
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Mobile Dropdown Nav */}
        {mobileMenuOpen && (
          <div className="md:hidden border-t border-slate-200 bg-white px-4 py-3 space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => navigate(item.id)}
                  className={`w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-sm font-semibold cursor-pointer ${
                    active ? 'bg-blue-50 text-blue-700' : 'text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className="w-4 h-4" />
                    {item.label}
                  </span>
                  {item.badge > 0 && (
                    <span className="px-2 py-0.5 rounded-full text-[11px] font-bold bg-blue-600 text-white">
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        )}
      </header>

      {/* Focused Main Content */}
      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 py-7">
        {activeTab === 'dashboard' && (
          <DashboardView
            dashboardData={dashboardData}
            onNavigate={navigate}
            onSelectReport={(rep) => {
              setSelectedReportId(rep.id);
              navigate('browse');
            }}
          />
        )}

        {activeTab === 'report' && (
          <ReportFormView
            categories={categories}
            onCreated={loadDashboard}
            onNavigateMatches={() => navigate('matches')}
          />
        )}

        {activeTab === 'browse' && (
          <BrowseReportsView
            categories={categories}
            user={user}
            selectedReportId={selectedReportId}
            onClearSelectedReport={() => setSelectedReportId('')}
            onNavigateMatches={() => navigate('matches')}
          />
        )}

        {activeTab === 'matches' && (
          <MatchesView user={user} onRefreshDashboard={loadDashboard} />
        )}

        {activeTab === 'history' && (
          <HistoryView
            onSelectReport={(rep) => {
              setSelectedReportId(rep.id);
              navigate('browse');
            }}
          />
        )}

        {activeTab === 'notifications' && (
          <NotificationsView
            onNavigateMatches={() => navigate('matches')}
            onUnreadChange={(c) => setUnreadCount(c)}
          />
        )}

        {activeTab === 'admin' && user.role === 'admin' && (
          <AdminPanelView onRefreshDashboard={loadDashboard} />
        )}
      </main>
    </div>
  );
}
