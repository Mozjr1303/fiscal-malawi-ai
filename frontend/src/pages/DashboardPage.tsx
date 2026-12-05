import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid
} from 'recharts';
import { Info, Zap, UploadCloud, Landmark, Database } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../features/auth/AuthContext';
import { useToast } from '../components/ToastContext';

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const { showToast } = useToast();

  const role = user?.role || 'Analyst';
  const canViewAll = role === 'Administrator' || role === 'Auditor';

  const [scope, setScope] = useState<'personal' | 'all'>('personal');
  const [overview, setOverview] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);
  const [seeding, setSeeding] = useState(false);
  const [simRunning, setSimRunning] = useState<string | null>(null);

  const load = async (s: 'personal' | 'all' = scope) => {
    setLoading(true);
    try {
      const res = await api.getFinguardOverview(s);
      setOverview(res);
    } catch (err) {
      console.error('Failed to load overview', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load(scope);
    const onLive = () => load(scope);
    window.addEventListener('fiscalguard:live-transaction', onLive);
    return () => window.removeEventListener('fiscalguard:live-transaction', onLive);
  }, [scope]);

  const handleSeed = async () => {
    setSeeding(true);
    try {
      const res = await api.seedPersonalTransactions();
      showToast(res.message, 'success', 'Synthetic Demo Ledger Populated');
      await load('personal');
    } catch (err: any) {
      showToast(err.message || 'Seed failed', 'error');
    } finally {
      setSeeding(false);
    }
  };

  const handleScenario = async (scenario: 'normal' | 'unusual_amount' | 'rapid_burst' | 'new_recipient' | 'combined') => {
    setSimRunning(scenario);
    try {
      const res = await api.simulateLiveTransaction(undefined, scenario);
      showToast(
        `${res.invoice_number} (${scenario.replace('_', ' ')}) scored ${res.combined_risk}/100 [${res.risk_band}]`,
        res.validation_status === 'Flagged' ? 'warning' : 'success',
        'Synthetic Scenario Scored'
      );
      window.dispatchEvent(new CustomEvent('fiscalguard:live-transaction', { detail: res }));
      await load(scope);
    } catch (err: any) {
      showToast(err.message || 'Scenario simulation failed', 'error');
    } finally {
      setSimRunning(null);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[360px]">
        <div className="w-8 h-8 border-3 border-orange-500 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  const kpis = overview?.kpis || {};
  const trend = overview?.activity_trend || [];
  const latest = overview?.latest_activity || [];
  const queue = overview?.work_queue || [];

  return (
    <div className="space-y-6">
      {/* Prototype Scope Banner + Quick Demo Controls */}
      <div className="bg-white rounded-2xl p-4 border border-slate-200/80 shadow-2xs flex flex-col xl:flex-row xl:items-center justify-between gap-3">
        <div className="flex items-start gap-2.5 text-xs text-slate-600">
          <Info className="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
          <span>
            <strong>Independent Prototype:</strong> Uses uploaded public/CSV datasets and clearly labelled synthetic transaction streams. No live bank connection; alerts prioritise human review.
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {canViewAll && (
            <div className="flex items-center bg-slate-100 p-1 rounded-xl text-xs font-semibold mr-1">
              <button
                onClick={() => setScope('personal')}
                className={`px-2.5 py-1 rounded-lg cursor-pointer ${scope === 'personal' ? 'bg-white text-slate-900 shadow-2xs' : 'text-slate-500'}`}
              >
                My Ledger
              </button>
              <button
                onClick={() => setScope('all')}
                className={`px-2.5 py-1 rounded-lg cursor-pointer ${scope === 'all' ? 'bg-white text-slate-900 shadow-2xs' : 'text-slate-500'}`}
              >
                All Users
              </button>
            </div>
          )}

          {role !== 'Auditor' && (
            <>
              <button
                onClick={() => navigate('/imports')}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold cursor-pointer"
              >
                <UploadCloud className="w-3.5 h-3.5" />
                <span>Import CSV</span>
              </button>
              <button
                onClick={() => navigate('/reconciliation')}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold cursor-pointer"
              >
                <Landmark className="w-3.5 h-3.5" />
                <span>Bank Recon</span>
              </button>
              {kpis.total_records === 0 && (
                <button
                  onClick={handleSeed}
                  disabled={seeding}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-orange-500 hover:bg-orange-600 text-white text-xs font-bold cursor-pointer"
                >
                  <Database className="w-3.5 h-3.5" />
                  <span>{seeding ? 'Loading...' : 'Load Demo Data'}</span>
                </button>
              )}
            </>
          )}
        </div>
      </div>

      {/* 4 REAL-DATA KPI CARDS (Matching Section 4.1 Mockup) */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-5">
        <div className="bg-white rounded-2xl p-6 border border-slate-200/80 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">TOTAL RECORDS</div>
          <div className="mt-2 text-4xl font-extrabold text-blue-600 font-sans">
            {Number(kpis.total_records || 0).toLocaleString()}
          </div>
          <div className="text-[11px] text-slate-400 mt-1">
            Volume: MK {Number(kpis.total_volume_mwk || 0).toLocaleString()}
          </div>
        </div>

        <div className="bg-white rounded-2xl p-6 border border-slate-200/80 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">HIGH RISK</div>
          <div className="mt-2 text-4xl font-extrabold text-rose-500">
            {Number(kpis.high_risk || 0).toLocaleString()}
          </div>
          <div className="text-[11px] text-slate-400 mt-1">Awaiting review</div>
        </div>

        <div className="bg-white rounded-2xl p-6 border border-slate-200/80 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">OPEN CASES</div>
          <div className="mt-2 text-4xl font-extrabold text-orange-500">
            {Number(kpis.open_cases || 0).toLocaleString()}
          </div>
          <div className="text-[11px] text-slate-400 mt-1">
            Confirmed Fraud: {kpis.confirmed_fraud || 0}
          </div>
        </div>

        <div className="bg-white rounded-2xl p-6 border border-slate-200/80 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">MODEL HEALTH</div>
          <div className="mt-2 text-4xl font-extrabold text-emerald-600">
            {kpis.model_health || 'Good'}
          </div>
          <div className="text-[11px] text-slate-400 mt-1">RF + IsoForest + Behaviour</div>
        </div>
      </div>

      {/* SECTION 8.1 LIVE SCENARIO SIMULATOR BAR (Quick 1-Click Demo Triggers) */}
      {role !== 'Auditor' && (
        <div className="bg-white rounded-2xl p-4 border border-slate-200/80 shadow-2xs flex flex-wrap items-center justify-between gap-2">
          <div className="text-xs font-bold text-slate-700 flex items-center gap-1.5">
            <Zap className="w-4 h-4 text-orange-500" />
            <span>Synthetic Stream Simulator (Sec 8.1 — Real Model Calculation):</span>
          </div>
          <div className="flex flex-wrap gap-2">
            {[
              { id: 'normal', label: 'Normal Tx' },
              { id: 'unusual_amount', label: 'Unusual Amount' },
              { id: 'rapid_burst', label: 'Rapid Burst (Velocity)' },
              { id: 'new_recipient', label: 'New Recipient' },
              { id: 'combined', label: 'Combined Signals' },
            ].map((sc) => (
              <button
                key={sc.id}
                disabled={simRunning !== null}
                onClick={() => handleScenario(sc.id as any)}
                className="px-3 py-1.5 rounded-xl bg-slate-50 hover:bg-orange-500 hover:text-white border border-slate-200 text-slate-700 text-xs font-semibold transition cursor-pointer disabled:opacity-50"
              >
                {simRunning === sc.id ? 'Scoring...' : `+ ${sc.label}`}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* MIDDLE ROW: Activity and Risk Trend (Left) + Latest Activity (Right) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 bg-white rounded-2xl p-6 border border-slate-200/80 shadow-2xs">
          <h2 className="text-base font-bold text-slate-900 mb-4">Activity and risk trend</h2>
          {trend.length === 0 ? (
            <div className="h-56 flex items-center justify-center text-xs text-slate-400">
              No transaction activity yet. Load demo data or run a synthetic scenario above.
            </div>
          ) : (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trend}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                  <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
                  <Tooltip />
                  <Line type="monotone" dataKey="transactions" name="Transactions" stroke="#2563eb" strokeWidth={2.5} dot={{ r: 4, fill: '#2563eb' }} />
                  <Line type="monotone" dataKey="avg_risk" name="Avg Risk Score" stroke="#f97316" strokeWidth={2} dot={{ r: 3, fill: '#f97316' }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="lg:col-span-5 bg-white rounded-2xl p-6 border border-slate-200/80 shadow-2xs">
          <h2 className="text-base font-bold text-slate-900 mb-4">Latest activity</h2>
          {latest.length === 0 ? (
            <div className="py-12 text-center text-xs text-slate-400">No recent transactions.</div>
          ) : (
            <div className="divide-y divide-slate-100">
              {latest.map((item: any) => {
                const isRev = item.status === 'Review';
                return (
                  <div
                    key={item.id}
                    onClick={() => navigate(isRev ? `/alerts?search=${encodeURIComponent(item.reference)}` : '/transactions')}
                    className="py-3 flex items-center justify-between hover:bg-slate-50/70 px-1 rounded cursor-pointer"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <span className={`w-2.5 h-2.5 rounded-full shrink-0 ${isRev ? 'bg-rose-500' : 'bg-emerald-500'}`} />
                      <div className="min-w-0">
                        <div className="text-xs font-mono font-bold text-slate-800 truncate">{item.reference}</div>
                        <div className="text-[10px] text-slate-400 truncate">{item.customer} • {item.channel}</div>
                      </div>
                    </div>
                    <span className={`text-xs font-semibold ${isRev ? 'text-rose-500' : 'text-emerald-600'}`}>
                      {item.status} ({item.combined_risk})
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* BOTTOM ROW: Key records / work queue (Matching Section 4.1 Mockup) */}
      <div className="bg-white rounded-2xl p-6 border border-slate-200/80 shadow-2xs">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-base font-bold text-slate-900">Key records / work queue</h2>
          <button
            onClick={() => navigate('/transactions')}
            className="text-xs font-semibold text-orange-600 hover:underline cursor-pointer"
          >
            View all transactions →
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="text-slate-400 border-b border-slate-100 text-[11px]">
                <th className="py-2.5 pr-4 font-medium">Reference</th>
                <th className="py-2.5 pr-4 font-medium">Customer</th>
                <th className="py-2.5 pr-4 font-medium">Channel</th>
                <th className="py-2.5 pr-4 font-medium">Amount</th>
                <th className="py-2.5 pr-4 font-medium">Combined Risk</th>
                <th className="py-2.5 font-medium">Risk / status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {queue.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-slate-400">
                    No records in queue yet.
                  </td>
                </tr>
              ) : (
                queue.map((row: any) => (
                  <tr
                    key={row.id}
                    onClick={() => navigate(row.status === 'Flagged' ? `/alerts?search=${encodeURIComponent(row.reference)}` : '/transactions')}
                    className="hover:bg-slate-50/70 cursor-pointer"
                  >
                    <td className="py-3 pr-4 font-mono font-semibold text-slate-800">
                      {row.reference}
                      {row.is_synthetic && (
                        <span className="ml-2 px-1.5 py-0.5 rounded bg-slate-100 text-slate-500 text-[9px] font-sans">Synthetic</span>
                      )}
                    </td>
                    <td className="py-3 pr-4 text-slate-700">{row.customer}</td>
                    <td className="py-3 pr-4 uppercase text-[11px] text-slate-500">{row.channel}</td>
                    <td className="py-3 pr-4 font-mono text-slate-800">
                      MK {Number(row.amount).toLocaleString()}
                    </td>
                    <td className="py-3 pr-4 font-mono font-bold text-slate-900">{row.combined_risk} / 100</td>
                    <td className="py-3 font-semibold">
                      <span className={
                        row.risk_band === 'Urgent review' ? 'text-rose-600'
                        : row.risk_band === 'High priority' ? 'text-orange-600'
                        : row.risk_band === 'Review' ? 'text-amber-600'
                        : 'text-emerald-600'
                      }>
                        {row.risk_band}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
