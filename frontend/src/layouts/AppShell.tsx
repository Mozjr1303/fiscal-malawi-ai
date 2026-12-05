import React, { useState, useEffect, useRef } from 'react';
import { NavLink, Outlet, useNavigate, useLocation } from 'react-router-dom';
import {
  LayoutDashboard, ReceiptText, AlertTriangle, Activity, Users,
  CreditCard, FolderGit2, Cpu, FileBarChart, Shield, History,
  Bell, TrendingUp, Sparkles, UploadCloud, Landmark, Key,
  Settings, LogOut, Menu, X, Search, CheckCircle2, ArrowUpRight, Radio
} from 'lucide-react';
import { useAuth } from '../features/auth/AuthContext';
import { api } from '../services/api';
import { AnomalyAlert } from '../types';
import { useToast } from '../components/ToastContext';

interface SidebarItem {
  label: string;
  to: string;
  icon: React.ElementType;
  adminOnly?: boolean;
}

export const AppShell: React.FC = () => {
  const { user, logout } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();

  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [unreadAlerts, setUnreadAlerts] = useState<AnomalyAlert[]>([]);
  const [liveFeed, setLiveFeed] = useState<any[]>([]);
  const [newTxCount, setNewTxCount] = useState(0);
  const [headerSearch, setHeaderSearch] = useState('');

  const seenTxIdsRef = useRef<Set<string>>(new Set());
  const initializedRef = useRef(false);

  const announceLiveTransaction = (tx: any) => {
    const amtStr = `MK ${Number(tx.total_amount).toLocaleString(undefined, { minimumFractionDigits: 2 })}`;
    if (tx.validation_status === 'Flagged') {
      showToast(
        `${tx.invoice_number} • ${tx.business_name} (${amtStr}) — ${tx.top_anomaly_type || 'Risk Signal'} [${tx.risk_band || 'Review'}]`,
        'warning',
        'Live Alert Raised'
      );
    } else {
      showToast(`${tx.invoice_number} • ${tx.business_name} (${amtStr}) — Low priority`, 'success', 'Transaction Scored');
    }
    setNewTxCount((c) => c + 1);
    window.dispatchEvent(new CustomEvent('fiscalguard:live-transaction', { detail: tx }));
  };

  const pollLiveTelemetry = async () => {
    try {
      const [feed, alerts] = await Promise.all([
        api.getLiveTransactionFeed(12, 'personal'),
        api.getAlerts({ alert_status: 'New', page: 1, page_size: 8 }),
      ]);
      setLiveFeed(feed);
      setUnreadAlerts(alerts);

      if (!initializedRef.current) {
        feed.forEach((item) => seenTxIdsRef.current.add(item.id));
        initializedRef.current = true;
      } else {
        const newlyArrived = feed.filter((item) => !seenTxIdsRef.current.has(item.id));
        newlyArrived.reverse().forEach((item) => {
          seenTxIdsRef.current.add(item.id);
          announceLiveTransaction(item);
        });
      }
    } catch {
      // Ignore transient poll errors
    }
  };

  useEffect(() => {
    pollLiveTelemetry();
    const controller = new AbortController();
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let sseConnected = false;

    const connectSse = async () => {
      try {
        const token = localStorage.getItem('fiscalguard_token');
        const res = await fetch('/api/v1/transactions/stream', {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
          signal: controller.signal,
        });
        if (!res.ok || !res.body) throw new Error('SSE unavailable');
        sseConnected = true;
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const frames = buffer.split('\n\n');
          buffer = frames.pop() || '';
          for (const frame of frames) {
            const dataLine = frame.split('\n').find((l) => l.startsWith('data: '));
            if (!dataLine) continue;
            try {
              const payload = JSON.parse(dataLine.slice(6));
              if (payload.type === 'transaction' && payload.id && !seenTxIdsRef.current.has(payload.id)) {
                seenTxIdsRef.current.add(payload.id);
                announceLiveTransaction(payload);
                pollLiveTelemetry();
              }
            } catch {
              // Ignore malformed SSE frame
            }
          }
        }
      } catch {
        sseConnected = false;
      } finally {
        if (!controller.signal.aborted) {
          reconnectTimer = setTimeout(connectSse, 5000);
        }
      }
    };

    connectSse();
    const fallbackTimer = setInterval(() => {
      if (!sseConnected) pollLiveTelemetry();
    }, 12000);

    return () => {
      controller.abort();
      if (reconnectTimer) clearTimeout(reconnectTimer);
      clearInterval(fallbackTimer);
    };
  }, [user?.id]);

  // Exact 15 Modules from Section 4 of the FinGuard AI Document
  const coreModules: SidebarItem[] = [
    { label: 'Dashboard', to: '/dashboard', icon: LayoutDashboard },
    { label: 'Transactions', to: '/transactions', icon: ReceiptText },
    { label: 'Fraud alerts', to: '/alerts', icon: AlertTriangle },
    { label: 'Anomaly detection', to: '/anomaly-detection', icon: Cpu },
    { label: 'Behaviour analytics', to: '/behaviour-analytics', icon: Activity },
    { label: 'Risk analytics', to: '/risk-analytics', icon: TrendingUp },
    { label: 'AI predictions', to: '/ai-predictions', icon: Sparkles },
    { label: 'Customers', to: '/customers', icon: Users },
    { label: 'Accounts', to: '/accounts', icon: CreditCard },
    { label: 'Cases', to: '/cases', icon: FolderGit2 },
    { label: 'AI models', to: '/ai-models', icon: Cpu },
    { label: 'Reports', to: '/reports', icon: FileBarChart },
    { label: 'Rules', to: '/rules', icon: Shield },
    { label: 'Audit logs', to: '/audit-logs', icon: History },
    { label: 'Notifications', to: '/notifications', icon: Bell },
  ];

  const utilityModules: SidebarItem[] = [
    { label: 'CSV Imports', to: '/imports', icon: UploadCloud },
    { label: 'Bank Reconciliation', to: '/reconciliation', icon: Landmark },
    { label: 'API & Live Sources', to: '/developer', icon: Key },
    { label: 'User Management', to: '/users', icon: Users, adminOnly: true },
    { label: 'System Settings', to: '/settings', icon: Settings },
  ];

  const PAGE_META: Record<string, { title: string; subtitle: string }> = {
    '/dashboard': { title: 'Dashboard', subtitle: 'System overview' },
    '/transactions': { title: 'Transaction Monitoring', subtitle: 'Search, filter and inspect transactions' },
    '/alerts': { title: 'Fraud Alerts', subtitle: 'Prioritised queue of suspicious activity' },
    '/anomaly-detection': { title: 'Anomaly Detection', subtitle: 'Unusual patterns detected by unsupervised models' },
    '/behaviour-analytics': { title: 'Behaviour Analytics', subtitle: 'Customer-level patterns and deviations' },
    '/risk-analytics': { title: 'Risk Analytics', subtitle: 'Risk distribution and trend analysis' },
    '/ai-predictions': { title: 'AI Fraud Prediction', subtitle: 'Model predictions and explanations' },
    '/customers': { title: 'Customer Management', subtitle: 'Pseudonymous customer and account reference records' },
    '/accounts': { title: 'Account Monitoring', subtitle: 'Account-level activity and alerts' },
    '/cases': { title: 'Case Management', subtitle: 'Human review and investigation workflow' },
    '/investigations': { title: 'Case Management', subtitle: 'Human review and investigation workflow' },
    '/ai-models': { title: 'AI Model Management', subtitle: 'Model lifecycle, versions and held-out evaluation' },
    '/model-performance': { title: 'AI Model Management', subtitle: 'Model lifecycle, versions and held-out evaluation' },
    '/reports': { title: 'Reports & Analytics', subtitle: 'Operational and research reporting' },
    '/rules': { title: 'Rules Engine', subtitle: 'Configurable non-ML checks and thresholds' },
    '/audit-logs': { title: 'Audit Logs', subtitle: 'Traceable record of system actions' },
    '/notifications': { title: 'Notifications', subtitle: 'Alert delivery and acknowledgement' },
    '/imports': { title: 'Data Imports & File Analysis', subtitle: 'Upload banking statements & CSV files for automated forensic analysis' },
    '/reconciliation': { title: 'Bank Statement Reconciliation', subtitle: 'Match bank statement CSV debits against ledger records' },
    '/developer': { title: 'API & Live Sources', subtitle: 'Scoped API keys & external stream ingestion' },
    '/users': { title: 'User Management', subtitle: 'Role-based access control administration' },
    '/settings': { title: 'System Settings', subtitle: 'Global thresholds & ML parameters' },
  };

  const meta = PAGE_META[location.pathname] || { title: 'FISCAL MALAWI', subtitle: 'Fraud Intelligence' };
  const role = user?.role || 'Analyst';
  const badgeCount = unreadAlerts.length + newTxCount;

  const handleHeaderSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!headerSearch.trim()) return;
    navigate(`/alerts?search=${encodeURIComponent(headerSearch.trim())}`);
  };

  const handleLogout = () => {
    logout();
    navigate('/');
  };

  const renderLinks = (items: SidebarItem[], closeMobile?: boolean) =>
    items.map((item) => {
      if (item.adminOnly && role !== 'Administrator') return null;
      const Icon = item.icon;
      return (
        <NavLink
          key={item.to}
          to={item.to}
          onClick={() => closeMobile && setMobileMenuOpen(false)}
          className={({ isActive }) =>
            `flex items-center gap-2.5 px-3 py-1.5 rounded-lg text-[13px] font-medium transition ${
              isActive
                ? 'bg-[#f97316] text-white font-semibold shadow-xs'
                : 'text-slate-300 hover:bg-white/10 hover:text-white'
            }`
          }
        >
          <Icon className="w-3.5 h-3.5 shrink-0 opacity-85" />
          <span className="truncate">{item.label}</span>
        </NavLink>
      );
    });

  return (
    <div className="flex h-screen bg-[#f4f7fb] text-slate-900 overflow-hidden font-sans">
      {/* Left Deep-Navy Sidebar (Matching Section 4 Mockups) */}
      <aside className="hidden lg:flex flex-col w-60 shrink-0 bg-[#1e293b] text-white">
        {/* FISCAL MALAWI Brand */}
        <div
          onClick={() => navigate('/dashboard')}
          className="px-5 pt-6 pb-4 cursor-pointer"
        >
          <div className="text-xl font-extrabold tracking-tight text-white leading-tight">
            FISCAL MALAWI
          </div>
          <div className="text-[10px] font-semibold uppercase tracking-widest text-slate-400 mt-0.5">
            FRAUD INTELLIGENCE
          </div>
        </div>

        {/* 15 Core Modules + Supporting Tools */}
        <nav className="flex-1 px-3 pb-4 overflow-y-auto space-y-4">
          <div className="space-y-0.5">{renderLinks(coreModules)}</div>
          <div className="pt-2 border-t border-white/10">
            <div className="px-3 mb-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
              Data &amp; Admin Tools
            </div>
            <div className="space-y-0.5">{renderLinks(utilityModules)}</div>
          </div>
        </nav>

        {/* User Footer */}
        <div className="p-3.5 border-t border-white/10 bg-[#172030] flex items-center justify-between">
          <div className="truncate pr-2">
            <div className="text-xs font-bold text-white truncate">{user?.full_name || 'User'}</div>
            <div className="text-[10px] text-orange-400 font-semibold">{role}</div>
          </div>
          <button
            onClick={handleLogout}
            title="Sign Out"
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/10 cursor-pointer"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Clean Top Header Matching Mockup ("Title / Subtitle" left, "Search | Role" pill right) */}
        <header className="h-20 bg-[#f4f7fb] px-6 lg:px-8 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileMenuOpen(true)}
              className="lg:hidden p-2 rounded-lg bg-white border border-slate-200 text-slate-700"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div>
              <h1 className="text-xl lg:text-2xl font-bold text-slate-900 tracking-tight leading-tight">
                {meta.title}
              </h1>
              <p className="text-xs text-slate-500 mt-0.5">{meta.subtitle}</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {/* Search | Role Pill */}
            <form
              onSubmit={handleHeaderSearch}
              className="hidden sm:flex items-center bg-white border border-slate-200 rounded-xl px-3 py-1.5 shadow-2xs text-xs"
            >
              <Search className="w-3.5 h-3.5 text-slate-400 mr-2" />
              <input
                type="text"
                value={headerSearch}
                onChange={(e) => setHeaderSearch(e.target.value)}
                placeholder="Search alerts..."
                className="w-32 lg:w-44 bg-transparent text-slate-700 placeholder-slate-400 focus:outline-none"
              />
              <span className="mx-2.5 text-slate-300">|</span>
              <span className="font-bold text-slate-700 pr-1">{role}</span>
            </form>

            {/* Notification Bell */}
            <div className="relative">
              <button
                onClick={() => {
                  setNotifOpen(!notifOpen);
                  setNewTxCount(0);
                }}
                className="w-9 h-9 rounded-xl bg-white border border-slate-200 flex items-center justify-center text-slate-600 hover:text-orange-600 shadow-2xs relative cursor-pointer"
                title="Live Alerts & Stream"
              >
                <Bell className="w-4 h-4" />
                {badgeCount > 0 && (
                  <span className="absolute -top-1 -right-1 min-w-[17px] h-[17px] px-1 rounded-full bg-rose-500 text-white text-[10px] font-bold flex items-center justify-center">
                    {badgeCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 bg-white border border-slate-200 rounded-2xl shadow-xl z-50 overflow-hidden">
                  <div className="p-3 bg-slate-50 border-b border-slate-200 flex items-center justify-between text-xs font-bold">
                    <span className="flex items-center gap-1.5">
                      <Radio className="w-3.5 h-3.5 text-orange-500" />
                      Live Stream ({liveFeed.length})
                    </span>
                    <button onClick={() => setNotifOpen(false)} className="text-slate-400 hover:text-slate-700 cursor-pointer">✕</button>
                  </div>
                  <div className="max-h-72 overflow-y-auto divide-y divide-slate-100">
                    {liveFeed.length === 0 ? (
                      <div className="p-5 text-center text-xs text-slate-400">No recent transactions.</div>
                    ) : (
                      liveFeed.slice(0, 6).map((tx) => (
                        <button
                          key={tx.id}
                          onClick={() => {
                            setNotifOpen(false);
                            navigate(tx.validation_status === 'Flagged' ? `/alerts?search=${encodeURIComponent(tx.invoice_number)}` : '/transactions');
                          }}
                          className="w-full text-left p-3 hover:bg-slate-50 text-xs block cursor-pointer"
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-mono font-bold text-slate-800">{tx.invoice_number}</span>
                            <span className={tx.validation_status === 'Flagged' ? 'text-rose-600 font-bold' : 'text-emerald-600 font-bold'}>
                              {tx.validation_status === 'Flagged' ? 'Review' : 'Normal'}
                            </span>
                          </div>
                          <div className="text-[11px] text-slate-500 mt-0.5 flex justify-between">
                            <span>{tx.business_name}</span>
                            <span className="font-mono font-semibold">MK {Number(tx.total_amount).toLocaleString()}</span>
                          </div>
                        </button>
                      ))
                    )}
                  </div>
                  <div className="p-2.5 bg-slate-50 border-t border-slate-200 flex justify-between text-[11px]">
                    <button onClick={() => { setNotifOpen(false); navigate('/notifications'); }} className="font-semibold text-slate-600 hover:text-slate-900 cursor-pointer">
                      All Notifications
                    </button>
                    <button onClick={() => { setNotifOpen(false); navigate('/alerts'); }} className="font-bold text-orange-600 flex items-center gap-0.5 cursor-pointer">
                      <span>Fraud Alerts</span>
                      <ArrowUpRight className="w-3 h-3" />
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Mobile Drawer */}
        {mobileMenuOpen && (
          <div className="fixed inset-0 z-50 flex lg:hidden">
            <div className="fixed inset-0 bg-black/50" onClick={() => setMobileMenuOpen(false)} />
            <div className="relative flex flex-col w-64 bg-[#1e293b] text-white p-4 overflow-y-auto">
              <div className="flex items-center justify-between pb-3 border-b border-white/10">
                <div>
                  <div className="font-extrabold text-lg">FISCAL MALAWI</div>
                  <div className="text-[10px] text-slate-400">FRAUD INTELLIGENCE</div>
                </div>
                <button onClick={() => setMobileMenuOpen(false)}><X className="w-5 h-5 text-slate-300" /></button>
              </div>
              <nav className="mt-3 space-y-3">
                <div className="space-y-0.5">{renderLinks(coreModules, true)}</div>
                <div className="pt-2 border-t border-white/10 space-y-0.5">{renderLinks(utilityModules, true)}</div>
              </nav>
            </div>
          </div>
        )}

        {/* Main Workspace Canvas */}
        <main className="flex-1 overflow-y-auto px-6 lg:px-8 pb-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
