import React, { useEffect, useState } from 'react';
import { Activity, Info } from 'lucide-react';
import { api } from '../services/api';

export const BehaviourAnalyticsPage: React.FC = () => {
  const [data, setData] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.getFinguardBehaviourAnalytics()
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="p-8 text-sm text-slate-500">Building customer behavioural profiles...</div>;
  }

  const profiles = data?.profiles || [];

  return (
    <div className="space-y-6">
      <div className="bg-blue-50 border border-blue-200 rounded-2xl p-4 flex items-start gap-3 text-xs text-blue-900">
        <Info className="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
        <div>
          <strong>Past-Only Behavioural Profiling:</strong> Profiles are built strictly from each customer&apos;s earlier transactions. Customers with fewer than 3 historical records are marked <span className="font-mono font-bold">INSUFFICIENT_HISTORY</span> rather than inventing false confidence scores.
        </div>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Customer Profiles</div>
          <div className="mt-2 text-3xl font-extrabold text-blue-600">{data?.total_profiles ?? 0}</div>
        </div>
        <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Active Profiles (&ge;3 Tx)</div>
          <div className="mt-2 text-3xl font-extrabold text-emerald-600">{data?.sufficient_history_profiles ?? 0}</div>
        </div>
        <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Insufficient History</div>
          <div className="mt-2 text-3xl font-extrabold text-orange-500">
            {(data?.total_profiles ?? 0) - (data?.sufficient_history_profiles ?? 0)}
          </div>
        </div>
        <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Leakage Guard</div>
          <div className="mt-2 text-lg font-extrabold text-slate-800 flex items-center gap-2">
            <Activity className="w-5 h-5 text-orange-500" />
            <span>Past-Only Window</span>
          </div>
        </div>
      </div>

      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-2xs overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100">
          <h2 className="text-sm font-bold text-slate-900">Customer-Level Patterns &amp; Deviations</h2>
          <p className="text-xs text-slate-500">Usual transaction range, typical hours, usual channel, sample count, and latest deviation score</p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-slate-50 text-slate-500 uppercase text-[10px] border-b border-slate-200">
                <th className="py-3 px-4">Customer</th>
                <th className="py-3 px-4 text-right">Samples</th>
                <th className="py-3 px-4">Profile Status</th>
                <th className="py-3 px-4">Usual Range (MK)</th>
                <th className="py-3 px-4">Typical Hours</th>
                <th className="py-3 px-4">Usual Channel</th>
                <th className="py-3 px-4 text-right">Deviation Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {profiles.length === 0 ? (
                <tr><td colSpan={7} className="py-8 text-center text-slate-400">No customer history recorded yet.</td></tr>
              ) : (
                profiles.map((p: any) => (
                  <tr key={p.customer_id} className="hover:bg-slate-50/70">
                    <td className="py-3 px-4">
                      <div className="font-bold text-slate-900">{p.customer_name}</div>
                      <div className="text-[11px] font-mono text-slate-400">{p.customer_ref} • {p.history_window}</div>
                    </td>
                    <td className="py-3 px-4 text-right font-mono font-bold">{p.sample_count}</td>
                    <td className="py-3 px-4">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        p.profile_status === 'AVAILABLE' ? 'bg-emerald-100 text-emerald-700' : 'bg-slate-100 text-slate-600'
                      }`}>
                        {p.profile_status}
                      </span>
                    </td>
                    <td className="py-3 px-4 font-mono">
                      {Number(p.min_amount).toLocaleString()} – {Number(p.max_amount).toLocaleString()} (med: {Number(p.median_amount).toLocaleString()})
                    </td>
                    <td className="py-3 px-4 font-mono">{p.typical_hours}</td>
                    <td className="py-3 px-4 uppercase font-semibold text-slate-700">{p.usual_channel}</td>
                    <td className="py-3 px-4 text-right font-mono font-bold">
                      {p.latest_behaviour_score !== null && p.latest_behaviour_score !== undefined
                        ? `${p.latest_behaviour_score} / 100`
                        : 'NOT_AVAILABLE'}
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
