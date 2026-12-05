import React, { useEffect, useState } from 'react';
import { Shield, Lock } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../features/auth/AuthContext';
import { useToast } from '../components/ToastContext';

export const RulesPage: React.FC = () => {
  const { user } = useAuth();
  const { showToast } = useToast();
  const isAdmin = user?.role === 'Administrator';

  const [rules, setRules] = useState<any[]>([]);
  const [suppressions, setSuppressions] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const [rRes, sRes] = await Promise.all([
        api.getFinguardRules(),
        api.getAlertSuppressions(true).catch(() => ({ suppressions: [] })),
      ]);
      setRules(rRes.rules || []);
      setSuppressions(sRes.suppressions || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleToggle = async (rule: any) => {
    if (!isAdmin) return;
    const reason = window.prompt(
      `Governance Reason for ${rule.enabled ? 'disabling' : 'enabling'} ${rule.rule_id}:`,
      rule.enabled ? 'Reducing false-positive noise after review' : 'Re-enabling control after threshold review'
    );
    if (!reason || reason.trim().length < 3) return;
    try {
      await api.updateFinguardRule(rule.rule_id, { enabled: !rule.enabled, reason });
      showToast(`Rule ${rule.rule_id} ${rule.enabled ? 'disabled' : 'enabled'} (audit-logged).`, 'success');
      await load();
    } catch (err: any) {
      showToast(err.message || 'Rule update failed', 'error');
    }
  };

  const handleRevokeSup = async (id: string) => {
    try {
      await api.revokeAlertSuppression(id);
      showToast('Vendor suppression revoked.', 'success');
      await load();
    } catch (err: any) {
      showToast(err.message || 'Failed to revoke', 'error');
    }
  };

  return (
    <div className="space-y-6">
      {!isAdmin && (
        <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4 flex items-center gap-3 text-xs text-amber-900">
          <Lock className="w-4 h-4 text-amber-600 shrink-0" />
          <span>Read-Only Mode ({user?.role}). Only Administrators can enable, disable, or change rule thresholds.</span>
        </div>
      )}

      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-2xs overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Shield className="w-4 h-4 text-orange-500" />
              Configurable Rules Engine ({rules.filter((r) => r.enabled).length} of {rules.length} Active)
            </h2>
            <p className="text-xs text-slate-500">Every rule change requires a documented governance reason and writes to Audit Logs</p>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-slate-50 text-slate-500 uppercase text-[10px] border-b border-slate-200">
                <th className="py-3 px-4">Rule ID</th>
                <th className="py-3 px-4">Rule Name</th>
                <th className="py-3 px-4">Condition</th>
                <th className="py-3 px-4 text-right">Threshold</th>
                <th className="py-3 px-4">Severity</th>
                <th className="py-3 px-4">Version</th>
                <th className="py-3 px-4 text-right">Status / Audit</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr><td colSpan={7} className="py-8 text-center text-slate-400">Loading rules...</td></tr>
              ) : (
                rules.map((r) => (
                  <tr key={r.rule_id} className="hover:bg-slate-50/70">
                    <td className="py-3 px-4 font-mono font-bold text-slate-800">{r.rule_id}</td>
                    <td className="py-3 px-4 font-semibold text-slate-900">{r.name}</td>
                    <td className="py-3 px-4 font-mono text-[11px] text-slate-500">{r.condition_summary}</td>
                    <td className="py-3 px-4 text-right font-mono">{Number(r.threshold_value).toLocaleString()}</td>
                    <td className="py-3 px-4">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        r.severity === 'Critical' ? 'bg-rose-100 text-rose-700'
                        : r.severity === 'High' ? 'bg-orange-100 text-orange-700'
                        : 'bg-amber-100 text-amber-700'
                      }`}>{r.severity}</span>
                    </td>
                    <td className="py-3 px-4 font-mono text-slate-400">{r.version}</td>
                    <td className="py-3 px-4 text-right">
                      <button
                        disabled={!isAdmin}
                        onClick={() => handleToggle(r)}
                        className={`px-3 py-1 rounded-full text-[11px] font-bold cursor-pointer disabled:opacity-60 ${
                          r.enabled ? 'bg-emerald-100 text-emerald-700' : 'bg-slate-200 text-slate-600'
                        }`}
                      >
                        {r.enabled ? 'Enabled' : 'Disabled'}
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Active False-Positive Suppressions */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-2xs p-6 space-y-3">
        <h3 className="text-sm font-bold text-slate-900">Active Customer / Rule Suppressions ({suppressions.length})</h3>
        {suppressions.length === 0 ? (
          <p className="text-xs text-slate-400">No active suppressions. Mark a false positive on Fraud Alerts to create one.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="text-slate-500 border-b border-slate-200 uppercase text-[10px]">
                  <th className="py-2 pr-3">Customer</th>
                  <th className="py-2 pr-3">Rule</th>
                  <th className="py-2 pr-3">Reason</th>
                  <th className="py-2 pr-3 text-right">Skipped Hits</th>
                  <th className="py-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {suppressions.map((s) => (
                  <tr key={s.id}>
                    <td className="py-2 pr-3 font-semibold">{s.business_name}</td>
                    <td className="py-2 pr-3">{s.anomaly_type}</td>
                    <td className="py-2 pr-3 text-slate-500">{s.reason}</td>
                    <td className="py-2 pr-3 text-right font-mono font-bold text-orange-600">{s.suppressed_hits}</td>
                    <td className="py-2 text-right">
                      {isAdmin && (
                        <button onClick={() => handleRevokeSup(s.id)} className="px-2.5 py-1 rounded border border-rose-300 text-rose-600 font-semibold cursor-pointer">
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
    </div>
  );
};
