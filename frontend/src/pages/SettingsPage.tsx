import React, { useState, useEffect } from 'react';
import {
  Sliders, Cpu, Shield, Save, RotateCcw, CheckCircle2,
  Server, RefreshCw, Lock
} from 'lucide-react';
import { api } from '../services/api';
import { SystemSettings } from '../types';
import { useAuth } from '../features/auth/AuthContext';
import { useToast } from '../components/ToastContext';

export const SettingsPage: React.FC = () => {
  const { user } = useAuth();
  const { showToast } = useToast();
  const isAdmin = user?.role === 'Administrator';

  const [settings, setSettings] = useState<SystemSettings>({
    standard_vat_rate: 0.165,
    vat_tolerance_absolute: 1.0,
    vat_tolerance_relative: 0.015,
    high_value_threshold_mwk: 100000.0,
    isolation_forest_contamination: 0.05,
    mra_eis_terminal_id: 'FG-MW-TERM-001',
    mra_eis_tax_office_code: 'LLW-01',
    mra_eis_simulation_mode: true,
    auto_detect_on_import: true,
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [suppressions, setSuppressions] = useState<any[]>([]);

  const TUNABLE_RULES = [
    { id: 'RULE-ARITH-001', label: 'Invoice Arithmetic Mismatch' },
    { id: 'RULE-DUP-003', label: 'Duplicate Invoice Number (Cross-Ledger)' },
    { id: 'RULE-PAY-004', label: 'Invoice vs Payment Discrepancy' },
    { id: 'RULE-PAY-005', label: 'High-Value Missing Payment Ref' },
    { id: 'RULE-REF-006', label: 'Negative Value / Credit Note' },
    { id: 'RULE-STAT-007', label: 'Large Invoice vs Vendor Median' },
    { id: 'RULE-ZERO-ORD-CREDIT-008', label: 'Zero Invoice with Active Payment' },
    { id: 'RULE-HIGH-CREDIT-RATIO-009', label: 'Excessive Payment/Credit Ratio' },
    { id: 'RULE-WEEKEND-ORDER-010', label: 'High-Value Weekend Invoice' },
    { id: 'RULE-ROUND-AMOUNT-011', label: 'Unitemized Round-Amount Invoice' },
    { id: 'RULE-VENDOR-ZSCORE-012', label: 'Vendor Baseline Z-Score Spike' },
  ];

  const loadSettings = async () => {
    setLoading(true);
    try {
      const [data, supRes] = await Promise.all([
        api.getSystemSettings(),
        api.getAlertSuppressions(true).catch(() => ({ suppressions: [] })),
      ]);
      setSettings(data);
      setSuppressions(supRes.suppressions || []);
    } catch (err: any) {
      showToast(err.message || 'Failed to load system configuration', 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleRevokeSuppression = async (supId: string) => {
    try {
      await api.revokeAlertSuppression(supId);
      setSuppressions((prev) => prev.filter((s) => s.id !== supId));
      showToast('Suppression revoked — rule will resume flagging this vendor.', 'success');
    } catch (err: any) {
      showToast(err.message || 'Failed to revoke suppression', 'error');
    }
  };

  const toggleRule = (ruleId: string) => {
    if (!isAdmin) return;
    const current = new Set(settings.disabled_rules || []);
    if (current.has(ruleId)) current.delete(ruleId);
    else current.add(ruleId);
    setSettings({ ...settings, disabled_rules: Array.from(current) });
  };

  useEffect(() => {
    loadSettings();
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isAdmin) {
      showToast('Only Administrators can modify statutory and ML parameters.', 'warning');
      return;
    }
    setSaving(true);
    try {
      const updated = await api.updateSystemSettings(settings);
      setSettings(updated);
      showToast(
        'System configuration persisted and live Rule Engine & ML parameters synchronized.',
        'success',
        'Configuration Updated'
      );
    } catch (err: any) {
      showToast(err.message || 'Failed to save system settings', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleReset = async () => {
    if (!isAdmin) return;
    setResetting(true);
    try {
      const resetData = await api.resetSystemSettings();
      setSettings(resetData);
      showToast(
        'Restored statutory Malawi Taxation Act (16.5% VAT) and Isolation Forest defaults.',
        'info',
        'Defaults Restored'
      );
    } catch (err: any) {
      showToast(err.message || 'Failed to reset settings', 'error');
    } finally {
      setResetting(false);
    }
  };

  return (
    <form onSubmit={handleSave} className="space-y-6">
      {/* Header */}
      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-xl font-bold text-slate-900 tracking-tight">
              System Configuration &amp; Statutory Parameters
            </h2>
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[#24160c] text-[#ff6b00] border border-[#ff6b00]/40">
              Live Runtime Engine
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Configure Malawi statutory VAT schedules, deterministic rule thresholds, Isolation Forest contamination, and MRA EIS terminal routing.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={loadSettings}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-semibold cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Reload</span>
          </button>

          {isAdmin && (
            <>
              <button
                type="button"
                onClick={handleReset}
                disabled={resetting || saving}
                className="flex items-center gap-1.5 px-3.5 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-bold cursor-pointer"
              >
                <RotateCcw className="w-3.5 h-3.5 text-[#ff6b00]" />
                <span>{resetting ? 'Resetting...' : 'Reset Defaults'}</span>
              </button>

              <button
                type="submit"
                disabled={saving}
                className="flex items-center gap-1.5 px-4 py-2 bg-[#ff6b00] hover:bg-[#ff7714] text-black rounded-lg text-xs font-bold shadow-md cursor-pointer"
              >
                <Save className="w-3.5 h-3.5" />
                <span>{saving ? 'Persisting...' : 'Save Configuration'}</span>
              </button>
            </>
          )}
        </div>
      </div>

      {!isAdmin && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 flex items-center gap-2.5 text-xs text-amber-800">
          <Lock className="w-4 h-4 text-[#ff6b00] shrink-0" />
          <span>
            You are viewing system parameters in <strong>Read-Only Mode</strong> ({user?.role}). Administrator privileges are required to modify statutory thresholds.
          </span>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-xs">
        {/* 1. Invoice Anomaly & Settlement Thresholds */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-4">
          <div className="flex items-center justify-between font-bold text-sm text-slate-900 pb-2 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <Sliders className="w-4 h-4 text-[#ff6b00]" />
              <span>Deterministic Invoice &amp; Settlement Thresholds</span>
            </div>
            <span className="text-[11px] font-mono text-[#ff6b00]">
              MWK {settings.high_value_threshold_mwk.toLocaleString()}
            </span>
          </div>

          <div className="space-y-3.5">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">
                High-Value Invoice Settlement Proof Threshold (MWK)
              </label>
              <input
                type="number"
                step="5000"
                min="1000"
                disabled={!isAdmin}
                value={settings.high_value_threshold_mwk}
                onChange={(e) =>
                  setSettings({ ...settings, high_value_threshold_mwk: parseFloat(e.target.value) || 100000 })
                }
                className="w-full p-2.5 rounded-lg border border-slate-300 font-mono font-bold text-slate-900"
              />
              <span className="text-[11px] text-slate-500 mt-1 block">
                Triggers RULE-PAY-005 when an invoice exceeds this MWK total without a bank/mobile money reference.
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">
                  Absolute Rounding Tolerance (MWK)
                </label>
                <input
                  type="number"
                  step="0.5"
                  min="0"
                  disabled={!isAdmin}
                  value={settings.vat_tolerance_absolute}
                  onChange={(e) =>
                    setSettings({ ...settings, vat_tolerance_absolute: parseFloat(e.target.value) || 0 })
                  }
                  className="w-full p-2.5 rounded-lg border border-slate-300 font-mono font-bold text-slate-900"
                />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">
                  Relative Settlement Margin (Decimal)
                </label>
                <input
                  type="number"
                  step="0.005"
                  min="0"
                  max="0.5"
                  disabled={!isAdmin}
                  value={settings.payment_tolerance_pct ?? 0.01}
                  onChange={(e) =>
                    setSettings({ ...settings, payment_tolerance_pct: parseFloat(e.target.value) || 0.01 })
                  }
                  className="w-full p-2.5 rounded-lg border border-slate-300 font-mono font-bold text-slate-900"
                />
              </div>
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Round Multiple (MWK)</label>
                <input
                  type="number"
                  step="5000"
                  min="1000"
                  disabled={!isAdmin}
                  value={settings.round_amount_multiple ?? 50000}
                  onChange={(e) => setSettings({ ...settings, round_amount_multiple: parseFloat(e.target.value) || 50000 })}
                  className="w-full p-2 rounded-lg border border-slate-300 font-mono font-bold text-slate-900"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Vendor Z-Score (σ)</label>
                <input
                  type="number"
                  step="0.5"
                  min="1"
                  max="20"
                  disabled={!isAdmin}
                  value={settings.zscore_threshold ?? 3.0}
                  onChange={(e) => setSettings({ ...settings, zscore_threshold: parseFloat(e.target.value) || 3.0 })}
                  className="w-full p-2 rounded-lg border border-slate-300 font-mono font-bold text-slate-900"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Credit Ratio (×)</label>
                <input
                  type="number"
                  step="0.5"
                  min="1.1"
                  max="50"
                  disabled={!isAdmin}
                  value={settings.credit_ratio_multiple ?? 2.0}
                  onChange={(e) => setSettings({ ...settings, credit_ratio_multiple: parseFloat(e.target.value) || 2.0 })}
                  className="w-full p-2 rounded-lg border border-slate-300 font-mono font-bold text-slate-900"
                />
              </div>
            </div>
          </div>
        </div>

        {/* 2. Machine Learning & MRA EIS Parameters */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-4">
          <div className="flex items-center justify-between font-bold text-sm text-slate-900 pb-2 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <Cpu className="w-4 h-4 text-[#ff6b00]" />
              <span>Machine Learning &amp; MRA EIS Gateway</span>
            </div>
            <span className="text-[11px] font-mono text-emerald-500">Synchronized</span>
          </div>

          <div className="space-y-3.5">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">
                Isolation Forest Expected Contamination Ratio (0.005 – 0.45)
              </label>
              <input
                type="number"
                step="0.005"
                min="0.005"
                max="0.45"
                disabled={!isAdmin}
                value={settings.isolation_forest_contamination}
                onChange={(e) =>
                  setSettings({
                    ...settings,
                    isolation_forest_contamination: parseFloat(e.target.value) || 0.05,
                  })
                }
                className="w-full p-2.5 rounded-lg border border-slate-300 font-mono font-bold text-slate-900"
              />
              <span className="text-[11px] text-slate-500 mt-1 block">
                Prior outlier proportion for unsupervised 6-feature anomaly partitioning (Default: 0.05 = 5.0%).
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">
                  MRA EIS Fiscal Terminal ID
                </label>
                <input
                  type="text"
                  disabled={!isAdmin}
                  value={settings.mra_eis_terminal_id}
                  onChange={(e) => setSettings({ ...settings, mra_eis_terminal_id: e.target.value })}
                  className="w-full p-2.5 rounded-lg border border-slate-300 font-mono font-bold text-slate-900"
                />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">
                  MRA Tax Office Code
                </label>
                <input
                  type="text"
                  disabled={!isAdmin}
                  value={settings.mra_eis_tax_office_code}
                  onChange={(e) => setSettings({ ...settings, mra_eis_tax_office_code: e.target.value })}
                  className="w-full p-2.5 rounded-lg border border-slate-300 font-mono font-bold text-slate-900"
                />
              </div>
            </div>

            <div className="pt-2 space-y-2.5">
              <label className="flex items-center justify-between p-3 rounded-lg bg-slate-50 border border-slate-200 cursor-pointer">
                <div>
                  <div className="font-bold text-slate-900">Auto-Execute Detection on CSV Import</div>
                  <div className="text-[11px] text-slate-500">
                    Automatically run 11 statutory rules + Isolation Forest on newly uploaded batches
                  </div>
                </div>
                <input
                  type="checkbox"
                  disabled={!isAdmin}
                  checked={settings.auto_detect_on_import}
                  onChange={(e) => setSettings({ ...settings, auto_detect_on_import: e.target.checked })}
                  className="w-4 h-4 accent-[#ff6b00] rounded"
                />
              </label>

              <label className="flex items-center justify-between p-3 rounded-lg bg-slate-50 border border-slate-200 cursor-pointer">
                <div>
                  <div className="font-bold text-slate-900">MRA EIS Local Cryptographic Sandbox Mode</div>
                  <div className="text-[11px] text-slate-500">
                    Simulate EFD signature verification when offline from MRA private VPN
                  </div>
                </div>
                <input
                  type="checkbox"
                  disabled={!isAdmin}
                  checked={settings.mra_eis_simulation_mode}
                  onChange={(e) => setSettings({ ...settings, mra_eis_simulation_mode: e.target.checked })}
                  className="w-4 h-4 accent-[#ff6b00] rounded"
                />
              </label>
            </div>
          </div>
        </div>

        {/* 2b. Per-Rule Enable / Disable Controls */}
        <div className="md:col-span-2 bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-3">
          <div className="flex items-center justify-between border-b border-slate-100 pb-2">
            <h3 className="font-bold text-sm text-slate-900">Deterministic Rule Controls (Enable / Disable)</h3>
            <span className="text-[11px] text-slate-500">
              {TUNABLE_RULES.length - (settings.disabled_rules?.length || 0)} of {TUNABLE_RULES.length} active
            </span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
            {TUNABLE_RULES.map((r) => {
              const enabled = !(settings.disabled_rules || []).includes(r.id);
              return (
                <label
                  key={r.id}
                  className="flex items-center justify-between p-2.5 rounded-lg bg-slate-50 border border-slate-200 cursor-pointer"
                >
                  <div>
                    <div className="font-semibold text-slate-900">{r.label}</div>
                    <div className="text-[10px] font-mono text-slate-500">{r.id}</div>
                  </div>
                  <input
                    type="checkbox"
                    disabled={!isAdmin}
                    checked={enabled}
                    onChange={() => toggleRule(r.id)}
                    className="w-4 h-4 accent-[#ff6b00]"
                  />
                </label>
              );
            })}
          </div>
        </div>

        {/* 2c. Active False-Positive Suppressions */}
        <div className="md:col-span-2 bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-3">
          <div className="flex items-center justify-between border-b border-slate-100 pb-2">
            <h3 className="font-bold text-sm text-slate-900">Active Vendor / Rule Suppressions ({suppressions.length})</h3>
            <span className="text-[11px] text-slate-500">Created when analysts dismiss false positives with suppression enabled</span>
          </div>
          {suppressions.length === 0 ? (
            <p className="text-xs text-slate-500 py-2">No active vendor suppressions. Dismiss an alert as False Positive to add one.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="text-slate-500 border-b border-slate-200 uppercase text-[10px]">
                    <th className="py-2 pr-3">Vendor</th>
                    <th className="py-2 pr-3">Suppressed Rule</th>
                    <th className="py-2 pr-3">Reason</th>
                    <th className="py-2 pr-3 text-right">Hits Skipped</th>
                    <th className="py-2 pr-3">Expires</th>
                    <th className="py-2 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {suppressions.map((s) => (
                    <tr key={s.id}>
                      <td className="py-2 pr-3 font-semibold text-slate-900">{s.business_name}</td>
                      <td className="py-2 pr-3 text-slate-700">{s.anomaly_type}</td>
                      <td className="py-2 pr-3 text-slate-500 max-w-xs truncate">{s.reason}</td>
                      <td className="py-2 pr-3 text-right font-mono font-bold text-[#ff6b00]">{s.suppressed_hits}</td>
                      <td className="py-2 pr-3 text-slate-500">
                        {s.expires_at ? new Date(s.expires_at).toLocaleDateString() : 'Until revoked'}
                      </td>
                      <td className="py-2 text-right">
                        {isAdmin && (
                          <button
                            type="button"
                            onClick={() => handleRevokeSuppression(s.id)}
                            className="px-2.5 py-1 rounded border border-rose-300 text-rose-600 hover:bg-rose-50 font-semibold cursor-pointer"
                          >
                            Revoke
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* 3. Institutional Governance & Last Updated Telemetry */}
        <div className="md:col-span-2 bg-white p-5 rounded-xl border border-slate-200 shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <Shield className="w-5 h-5 text-[#ff6b00] shrink-0 mt-0.5" />
            <div>
              <div className="font-bold text-sm text-slate-900">
                Institutional Governance &amp; Malawi 2063 Audit Compliance
              </div>
              <p className="text-slate-500 mt-0.5 leading-relaxed">
                Every modification to statutory tax thresholds or machine learning sensitivity parameters is cryptographically logged in the immutable Audit Trail with actor identity and timestamp.
              </p>
            </div>
          </div>

          <div className="shrink-0 text-right font-mono text-[11px] text-slate-500 bg-slate-50 p-3 rounded-lg border border-slate-200">
            <div className="flex items-center gap-1.5 text-emerald-500 font-bold">
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>Persisted in Database</span>
            </div>
            <div className="mt-1">Updated By: {settings.updated_by || 'System'}</div>
            {settings.updated_at && (
              <div>At: {new Date(settings.updated_at).toLocaleString()}</div>
            )}
          </div>
        </div>
      </div>
    </form>
  );
};
