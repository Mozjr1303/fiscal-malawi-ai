import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './features/auth/AuthContext';
import { ToastProvider } from './components/ToastContext';
import { AppShell } from './layouts/AppShell';
import { HomePage } from './pages/HomePage';
import { LoginPage } from './pages/LoginPage';

const DashboardPage = lazy(() => import('./pages/DashboardPage').then((m) => ({ default: m.DashboardPage })));
const ImportsPage = lazy(() => import('./pages/ImportsPage').then((m) => ({ default: m.ImportsPage })));
const TransactionsPage = lazy(() => import('./pages/TransactionsPage').then((m) => ({ default: m.TransactionsPage })));
const AlertsPage = lazy(() => import('./pages/AlertsPage').then((m) => ({ default: m.AlertsPage })));
const AnomalyDetectionPage = lazy(() => import('./pages/AnomalyDetectionPage').then((m) => ({ default: m.AnomalyDetectionPage })));
const BehaviourAnalyticsPage = lazy(() => import('./pages/BehaviourAnalyticsPage').then((m) => ({ default: m.BehaviourAnalyticsPage })));
const RiskAnalyticsPage = lazy(() => import('./pages/RiskAnalyticsPage').then((m) => ({ default: m.RiskAnalyticsPage })));
const AiPredictionsPage = lazy(() => import('./pages/AiPredictionsPage').then((m) => ({ default: m.AiPredictionsPage })));
const CustomersPage = lazy(() => import('./pages/CustomersAccountsPage').then((m) => ({ default: m.CustomersPage })));
const AccountsPage = lazy(() => import('./pages/CustomersAccountsPage').then((m) => ({ default: m.AccountsPage })));
const InvestigationsPage = lazy(() => import('./pages/InvestigationsPage').then((m) => ({ default: m.InvestigationsPage })));
const AiModelsPage = lazy(() => import('./pages/AiModelsPage').then((m) => ({ default: m.AiModelsPage })));
const ReportsPage = lazy(() => import('./pages/ReportsPage').then((m) => ({ default: m.ReportsPage })));
const RulesPage = lazy(() => import('./pages/RulesPage').then((m) => ({ default: m.RulesPage })));
const AuditLogsPage = lazy(() => import('./pages/AuditLogsPage').then((m) => ({ default: m.AuditLogsPage })));
const NotificationsPage = lazy(() => import('./pages/NotificationsPage').then((m) => ({ default: m.NotificationsPage })));
const UsersPage = lazy(() => import('./pages/UsersPage').then((m) => ({ default: m.UsersPage })));
const SettingsPage = lazy(() => import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage })));
const DeveloperPortalPage = lazy(() => import('./pages/DeveloperPortalPage').then((m) => ({ default: m.DeveloperPortalPage })));
const ReconciliationPage = lazy(() => import('./pages/ReconciliationPage').then((m) => ({ default: m.ReconciliationPage })));

const RouteLoader: React.FC = () => (
  <div className="flex items-center justify-center min-h-[360px] text-slate-600">
    <div className="flex flex-col items-center gap-3">
      <div className="w-7 h-7 border-3 border-orange-500 border-t-transparent rounded-full animate-spin" />
      <span className="text-xs text-slate-500">Loading module...</span>
    </div>
  </div>
);

const ProtectedLayout: React.FC = () => {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-[#f4f7fb] text-slate-800">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 border-4 border-orange-500 border-t-transparent rounded-full animate-spin" />
          <span className="text-xs text-slate-500">Verifying FISCAL MALAWI credentials...</span>
        </div>
      </div>
    );
  }

  if (!user && !localStorage.getItem('fiscalguard_token')) {
    return <Navigate to="/" replace />;
  }

  return <AppShell />;
};

export function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <Suspense fallback={<RouteLoader />}>
            <Routes>
              <Route path="/" element={<HomePage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<Navigate to="/login?mode=signup" replace />} />
              <Route path="/signup" element={<Navigate to="/login?mode=signup" replace />} />
              <Route element={<ProtectedLayout />}>
                {/* 15 Core FinGuard AI Modules */}
                <Route path="/dashboard" element={<DashboardPage />} />
                <Route path="/transactions" element={<TransactionsPage />} />
                <Route path="/alerts" element={<AlertsPage />} />
                <Route path="/anomaly-detection" element={<AnomalyDetectionPage />} />
                <Route path="/behaviour-analytics" element={<BehaviourAnalyticsPage />} />
                <Route path="/risk-analytics" element={<RiskAnalyticsPage />} />
                <Route path="/ai-predictions" element={<AiPredictionsPage />} />
                <Route path="/customers" element={<CustomersPage />} />
                <Route path="/accounts" element={<AccountsPage />} />
                <Route path="/cases" element={<InvestigationsPage />} />
                <Route path="/ai-models" element={<AiModelsPage />} />
                <Route path="/reports" element={<ReportsPage />} />
                <Route path="/rules" element={<RulesPage />} />
                <Route path="/audit-logs" element={<AuditLogsPage />} />
                <Route path="/notifications" element={<NotificationsPage />} />

                {/* Supporting Tools & Backwards-Compatible Aliases */}
                <Route path="/imports" element={<ImportsPage />} />
                <Route path="/reconciliation" element={<ReconciliationPage />} />
                <Route path="/ai-copilot" element={<Navigate to="/dashboard" replace />} />
                <Route path="/developer" element={<DeveloperPortalPage />} />
                <Route path="/users" element={<UsersPage />} />
                <Route path="/settings" element={<SettingsPage />} />
                <Route path="/investigations" element={<Navigate to="/cases" replace />} />
                <Route path="/model-performance" element={<Navigate to="/ai-models" replace />} />
                <Route path="/fraud-analytics" element={<Navigate to="/ai-predictions" replace />} />
              </Route>
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  );
}

export default App;
