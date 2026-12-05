import React, { useEffect, useState } from 'react';
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, Legend
} from 'recharts';
import { api } from '../services/api';

export const RiskAnalyticsPage: React.FC = () => {
  const [data, setData] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.getFinguardRiskAnalytics()
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="p-8 text-sm text-slate-500">Computing risk distributions...</div>;
  }

  const p = data?.predictions_vs_confirmed || {};

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Predicted Flagged</div>
          <div className="mt-2 text-3xl font-extrabold text-orange-500">{p.predicted_flagged ?? 0}</div>
          <div className="text-[11px] text-slate-400 mt-1">Priority for review (not proof)</div>
        </div>
        <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Confirmed Fraud</div>
          <div className="mt-2 text-3xl font-extrabold text-rose-600">{p.confirmed_fraud ?? 0}</div>
          <div className="text-[11px] text-slate-400 mt-1">Verified by human investigator</div>
        </div>
        <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">False Positives</div>
          <div className="mt-2 text-3xl font-extrabold text-blue-600">{p.false_positives ?? 0}</div>
          <div className="text-[11px] text-slate-400 mt-1">Dismissed legitimate activity</div>
        </div>
        <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Unreviewed Alerts</div>
          <div className="mt-2 text-3xl font-extrabold text-emerald-600">{p.unreviewed_alerts ?? 0}</div>
          <div className="text-[11px] text-slate-400 mt-1">Pending analyst disposition</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-2xl p-6 border border-slate-200/80 shadow-2xs">
          <h3 className="text-sm font-bold text-slate-900 mb-1">Risk &amp; Volume by Channel</h3>
          <p className="text-xs text-slate-500 mb-4">Transaction volume vs flagged alerts across channels</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.by_channel || []}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                <XAxis dataKey="channel" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="count" name="Total Tx" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                <Bar dataKey="flagged" name="Flagged" fill="#f97316" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-2xl p-6 border border-slate-200/80 shadow-2xs">
          <h3 className="text-sm font-bold text-slate-900 mb-1">False-Positive vs Confirmed Fraud Trend</h3>
          <p className="text-xs text-slate-500 mb-4">Tracks analyst dispositions over time</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.false_positive_trend || []}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="confirmed_fraud" name="Confirmed Fraud" fill="#e11d48" radius={[4, 4, 0, 0]} />
                <Bar dataKey="false_positives" name="False Positives" fill="#10b981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
};
