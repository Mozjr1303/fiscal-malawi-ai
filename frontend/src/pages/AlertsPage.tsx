import React, { useState, useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle, Filter, Eye, FolderPlus, CheckCircle, XCircle,
  HelpCircle, ArrowUpRight, ShieldAlert, Sparkles, X, ExternalLink, Search
} from 'lucide-react';
import { api } from '../services/api';
import { AnomalyAlert } from '../types';
import { useToast } from '../components/ToastContext';

export const AlertsPage: React.FC = () => {
  const navigate = useNavigate();
  const { showToast } = useToast();
  const [searchParams] = useSearchParams();
  const [alerts, setAlerts] = useState<AnomalyAlert[]>([]);
  const [searchQuery, setSearchQuery] = useState(searchParams.get('search') || '');
  const [riskFilter, setRiskFilter] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [selectedAlert, setSelectedAlert] = useState<AnomalyAlert | null>(null);
  const [creatingCase, setCreatingCase] = useState(false);
  const [disposition, setDisposition] = useState<'Confirmed Fraud' | 'False Positive' | 'Legitimate Exception'>('False Positive');
  const [dispositionReason, setDispositionReason] = useState('');
  const [suppressForVendor, setSuppressForVendor] = useState(false);
  const [suppressDays, setSuppressDays] = useState<number | null>(90);

  useEffect(() => {
    const urlSearch = searchParams.get('search');
    if (urlSearch !== null && urlSearch !== searchQuery) {
      setSearchQuery(urlSearch);
    }
  }, [searchParams]);

  useEffect(() => {
    loadAlerts();
    const onLiveTx = () => loadAlerts();
    window.addEventListener('fiscalguard:live-transaction', onLiveTx);
    return () => window.removeEventListener('fiscalguard:live-transaction', onLiveTx);
  }, [searchQuery, riskFilter, typeFilter, statusFilter, page]);

  const loadAlerts = async () => {
    setLoading(true);
    try {
      const data = await api.getAlerts({
        search: searchQuery,
        risk_level: riskFilter,
        anomaly_type: typeFilter,
        alert_status: statusFilter,
        page,
        page_size: 25
      });
      setAlerts(data);
    } catch (err) {
      console.error('Failed to load alerts:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleOpenCase = async (alertItem: AnomalyAlert) => {
    if (alertItem.case_id) {
      navigate(`/investigations?id=${alertItem.case_id}`);
      return;
    }
    setCreatingCase(true);
    try {
      const caseFile = await api.createInvestigation({
        alert_id: alertItem.id,
        priority: alertItem.risk_level === 'Critical' ? 'Urgent' : alertItem.risk_level === 'High' ? 'High' : 'Medium',
        initial_note: `Case automatically opened from alert ${alertItem.id} (${alertItem.anomaly_type}). Risk Score: ${alertItem.risk_score}`
      });
      showToast(`Investigation dossier ${caseFile.case_reference} opened.`, 'success');
      navigate(`/investigations?id=${caseFile.id}`);
    } catch (err: any) {
      showToast(err.message || 'Failed to open investigation case.', 'error');
    } finally {
      setCreatingCase(false);
    }
  };

  const handleUpdateStatus = async (
    alertId: string,
    newStatus: string,
    overrideDisposition?: 'Confirmed Fraud' | 'False Positive' | 'Legitimate Exception'
  ) => {
    try {
      const chosenDisposition = overrideDisposition || disposition;
      await api.updateAlertStatus(alertId, newStatus, {
        disposition: chosenDisposition,
        disposition_reason: dispositionReason.trim() || undefined,
        suppress_for_vendor: suppressForVendor && chosenDisposition !== 'Confirmed Fraud',
        suppress_days: suppressDays,
      });
      await loadAlerts();
      if (selectedAlert && selectedAlert.id === alertId) {
        setSelectedAlert({
          ...selectedAlert,
          alert_status: newStatus as any,
          disposition: chosenDisposition,
          disposition_reason: dispositionReason.trim() || undefined,
        });
      }
      setDispositionReason('');
      setSuppressForVendor(false);
      showToast(
        suppressForVendor && chosenDisposition !== 'Confirmed Fraud'
          ? `Alert marked ${newStatus} (${chosenDisposition}) & rule suppressed for this vendor.`
          : `Alert marked ${newStatus} (${chosenDisposition}).`,
        'success'
      );
    } catch (err: any) {
      showToast(err.message || 'Failed to update alert status', 'error');
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">Fiscal Anomaly Alerts</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Suspected tax manipulation, arithmetic errors, and statistical outliers flagged for review.
          </p>
        </div>

        {/* Filters */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="w-3.5 h-3.5 absolute left-3 top-2.5 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => { setSearchQuery(e.target.value); setPage(1); }}
              placeholder="Search invoice, TIN, or anomaly..."
              className="pl-8 pr-3 py-1.5 text-xs border border-slate-300 rounded-lg focus:ring-1 focus:ring-[#ff6b00] outline-hidden text-slate-800 w-48 sm:w-56"
            />
          </div>

          <select
            value={riskFilter}
            onChange={(e) => { setRiskFilter(e.target.value); setPage(1); }}
            className="py-1.5 px-3 text-xs border border-slate-300 rounded-lg text-slate-700 focus:ring-1 focus:ring-[#ff6b00] outline-hidden"
          >
            <option value="">All Risk Levels</option>
            <option value="Critical">Critical Risk</option>
            <option value="High">High Risk</option>
            <option value="Medium">Medium Risk</option>
            <option value="Low">Low Risk</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}
            className="py-1.5 px-3 text-xs border border-slate-300 rounded-lg text-slate-700 focus:ring-1 focus:ring-[#ff6b00] outline-hidden"
          >
            <option value="">All Review Statuses</option>
            <option value="New">New / Unreviewed</option>
            <option value="Investigating">Under Investigation</option>
            <option value="Resolved">Resolved</option>
            <option value="Dismissed">Dismissed</option>
          </select>
        </div>
      </div>

      {/* Main Alerts Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 uppercase tracking-wider font-semibold">
              <tr>
                <th className="py-3 px-4">Taxpayer / Invoice</th>
                <th className="py-3 px-4">Anomaly Classification</th>
                <th className="py-3 px-4">Detection Engine</th>
                <th className="py-3 px-4 text-center">Risk Score</th>
                <th className="py-3 px-4 text-right">Invoice Amount</th>
                <th className="py-3 px-4 text-center">Status</th>
                <th className="py-3 px-4 text-center">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={7} className="py-12 text-center text-slate-400">Loading alerts...</td>
                </tr>
              ) : alerts.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-12 text-center text-slate-400">
                    No anomaly alerts found matching criteria.
                  </td>
                </tr>
              ) : (
                alerts.map((al) => (
                  <tr key={al.id} className="hover:bg-slate-50 transition">
                    <td className="py-3 px-4">
                      <div className="font-semibold text-slate-900">{al.business_name || 'Taxpayer'}</div>
                      <div className="text-[10px] text-slate-400 font-mono">
                        {al.invoice_number} ({al.business_reference})
                      </div>
                    </td>
                    <td className="py-3 px-4">
                      <div className="font-semibold text-slate-900">{al.anomaly_type}</div>
                      <div className="text-[10px] text-slate-500 line-clamp-1 max-w-xs">{al.explanation}</div>
                    </td>
                    <td className="py-3 px-4">
                      <span className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-700">
                        {al.detection_method === 'Deterministic Rule' ? (
                          <span className="w-2 h-2 rounded-full bg-blue-500"></span>
                        ) : (
                          <Sparkles className="w-3 h-3 text-purple-600" />
                        )}
                        {al.detection_method}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-center">
                      <span
                        className={`inline-flex px-2.5 py-0.5 rounded-full text-[10px] font-bold ${
                          al.risk_level === 'Critical'
                            ? 'bg-rose-100 text-rose-700'
                            : al.risk_level === 'High'
                            ? 'bg-orange-100 text-orange-700'
                            : al.risk_level === 'Medium'
                            ? 'bg-amber-100 text-amber-700'
                            : 'bg-blue-100 text-blue-700'
                        }`}
                      >
                        {al.risk_level} ({al.risk_score})
                      </span>
                    </td>
                    <td className="py-3 px-4 text-right font-mono font-bold text-slate-900">
                      MWK {al.total_amount?.toLocaleString(undefined, { minimumFractionDigits: 2 }) ?? '—'}
                    </td>
                    <td className="py-3 px-4 text-center">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                        al.alert_status === 'New' ? 'bg-amber-100 text-amber-800' :
                        al.alert_status === 'Investigating' ? 'bg-blue-100 text-blue-800' :
                        al.alert_status === 'Resolved' ? 'bg-emerald-100 text-emerald-800' :
                        'bg-slate-100 text-slate-600'
                      }`}>
                        {al.alert_status}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-center">
                      <div className="flex items-center justify-center gap-2">
                        <button
                          onClick={() => setSelectedAlert(al)}
                          className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold rounded text-xs cursor-pointer"
                        >
                          Details
                        </button>
                        {al.case_id ? (
                          <button
                            onClick={() => navigate(`/investigations?id=${al.case_id}`)}
                            className="px-2.5 py-1 bg-blue-50 hover:bg-blue-100 text-blue-700 font-semibold rounded text-xs flex items-center gap-1 cursor-pointer"
                          >
                            <span>Case</span>
                            <ArrowUpRight className="w-3 h-3" />
                          </button>
                        ) : (
                          <button
                            onClick={() => handleOpenCase(al)}
                            disabled={creatingCase}
                            className="px-2.5 py-1 bg-[#1c1917] hover:bg-[#262320] text-white font-semibold rounded text-xs flex items-center gap-1 cursor-pointer"
                          >
                            <FolderPlus className="w-3 h-3 text-[#ff6b00]" />
                            <span>Investigate</span>
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="p-4 border-t border-slate-200 flex items-center justify-between text-xs text-slate-500">
          <div>Page {page}</div>
          <div className="flex gap-2">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page === 1}
              className="px-3 py-1 bg-slate-100 hover:bg-slate-200 rounded disabled:opacity-50 cursor-pointer"
            >
              Previous
            </button>
            <button
              onClick={() => setPage((p) => p + 1)}
              disabled={alerts.length < 25}
              className="px-3 py-1 bg-slate-100 hover:bg-slate-200 rounded disabled:opacity-50 cursor-pointer"
            >
              Next
            </button>
          </div>
        </div>
      </div>

      {/* Alert Evidence & Review Modal */}
      {selectedAlert && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50">
          <div className="bg-white rounded-2xl max-w-2xl w-full p-6 shadow-2xl border border-slate-200 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between pb-4 border-b border-slate-200">
              <div className="flex items-center gap-2">
                <AlertTriangle className="w-5 h-5 text-rose-600" />
                <h3 className="text-base font-bold text-slate-900">
                  {selectedAlert.anomaly_type}
                </h3>
              </div>
              <button onClick={() => setSelectedAlert(null)} className="text-slate-400 hover:text-slate-700">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="mt-4 space-y-4 text-xs">
              {/* Risk Badge and Summary */}
              <div className="flex items-center justify-between p-3.5 bg-slate-50 rounded-xl border border-slate-200">
                <div>
                  <div className="font-bold text-slate-900">{selectedAlert.business_name}</div>
                  <div className="text-slate-500 font-mono">Invoice: {selectedAlert.invoice_number}</div>
                </div>
                <div className="text-right">
                  <span
                    className={`inline-block px-3 py-1 rounded-full text-xs font-black ${
                      selectedAlert.risk_level === 'Critical'
                        ? 'bg-rose-100 text-rose-700'
                        : selectedAlert.risk_level === 'High'
                        ? 'bg-orange-100 text-orange-700'
                        : 'bg-amber-100 text-amber-700'
                    }`}
                  >
                    {selectedAlert.risk_level} Risk (Score: {selectedAlert.risk_score}/100)
                  </span>
                  <div className="text-[10px] text-slate-400 mt-1">Engine: {selectedAlert.detection_method}</div>
                </div>
              </div>

              {/* Explanation Text */}
              <div className="p-4 bg-amber-50/60 border border-amber-200 rounded-xl">
                <h4 className="font-bold text-amber-900 mb-1">Fiscal Anomaly Explanation</h4>
                <p className="text-slate-800 leading-relaxed">{selectedAlert.explanation}</p>
              </div>

              {/* Quantitative Evidence JSON */}
              {selectedAlert.evidence_json && (
                <div>
                  <h4 className="font-bold text-slate-900 mb-1">Telemetry & Audit Evidence</h4>
                  <pre className="p-3 bg-slate-900 text-emerald-400 rounded-xl font-mono text-[11px] overflow-x-auto">
                    {JSON.stringify(JSON.parse(selectedAlert.evidence_json), null, 2)}
                  </pre>
                </div>
              )}

              {/* Analyst Disposition & False-Positive Feedback */}
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="font-bold text-slate-900">Analyst Disposition &amp; Feedback</h4>
                  {selectedAlert.disposition && (
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-700">
                      Current: {selectedAlert.disposition}
                    </span>
                  )}
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                  {(['Confirmed Fraud', 'False Positive', 'Legitimate Exception'] as const).map((opt) => (
                    <button
                      key={opt}
                      type="button"
                      onClick={() => setDisposition(opt)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-bold border transition cursor-pointer ${
                        disposition === opt
                          ? opt === 'Confirmed Fraud'
                            ? 'bg-rose-600 text-white border-rose-600'
                            : 'bg-[#ff6b00] text-black border-[#ff6b00]'
                          : 'bg-white text-slate-700 border-slate-300 hover:border-slate-400'
                      }`}
                    >
                      {opt}
                    </button>
                  ))}
                </div>
                <input
                  type="text"
                  value={dispositionReason}
                  onChange={(e) => setDispositionReason(e.target.value)}
                  placeholder="Reason (e.g. 'Supplier pays in two agreed instalments' or 'Confirmed duplicate cheque')"
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-300 bg-white text-slate-900"
                />
                {disposition !== 'Confirmed Fraud' && (
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={suppressForVendor}
                        onChange={(e) => setSuppressForVendor(e.target.checked)}
                        className="accent-[#ff6b00] w-3.5 h-3.5"
                      />
                      <span>
                        Don&apos;t flag <strong>{selectedAlert.anomaly_type}</strong> for <strong>{selectedAlert.business_name}</strong> again
                      </span>
                    </label>
                    {suppressForVendor && (
                      <select
                        value={suppressDays === null ? 'permanent' : String(suppressDays)}
                        onChange={(e) => setSuppressDays(e.target.value === 'permanent' ? null : Number(e.target.value))}
                        className="px-2 py-1 text-xs rounded border border-slate-300 bg-white text-slate-800"
                      >
                        <option value="30">For 30 days</option>
                        <option value="90">For 90 days</option>
                        <option value="180">For 180 days</option>
                        <option value="permanent">Until revoked</option>
                      </select>
                    )}
                  </div>
                )}
              </div>

              {/* Status Update Options */}
              <div className="pt-2 flex flex-wrap items-center justify-between gap-2 border-t border-slate-200">
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleUpdateStatus(selectedAlert.id, 'Dismissed', disposition === 'Confirmed Fraud' ? 'False Positive' : disposition)}
                    className="px-3 py-1.5 text-slate-700 hover:bg-slate-100 border border-slate-300 rounded-lg font-semibold cursor-pointer"
                  >
                    Dismiss Alert
                  </button>
                  <button
                    onClick={() => handleUpdateStatus(selectedAlert.id, 'Resolved', disposition)}
                    className="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg font-bold cursor-pointer"
                  >
                    Save Disposition &amp; Resolve
                  </button>
                </div>

                {selectedAlert.case_id ? (
                  <button
                    onClick={() => navigate(`/investigations?id=${selectedAlert.case_id}`)}
                    className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-bold rounded-lg flex items-center gap-1.5"
                  >
                    <span>Open Case Dossier</span>
                    <ExternalLink className="w-3.5 h-3.5" />
                  </button>
                ) : (
                  <button
                    onClick={() => handleOpenCase(selectedAlert)}
                    disabled={creatingCase}
                    className="px-4 py-2 bg-[#1c1917] hover:bg-[#262320] text-white font-bold rounded-lg flex items-center gap-1.5"
                  >
                    <FolderPlus className="w-3.5 h-3.5 text-[#ff6b00]" />
                    <span>Create Case Dossier</span>
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
