import React, { useEffect, useState } from 'react';
import { AlertTriangle, Cpu, Info } from 'lucide-react';
import { api } from '../services/api';

export const AnomalyDetectionPage: React.FC = () => {
  const [data, setData] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.getFinguardAnomalyDetection();
      setData(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    const onLive = () => load();
    window.addEventListener('fiscalguard:live-transaction', onLive);
    return () => window.removeEventListener('fiscalguard:live-transaction', onLive);
  }, []);

  if (loading) {
    return <div className="p-8 text-sm text-slate-500">Loading Isolation Forest anomaly scores...</div>;
  }

  const records = data?.records || [];

  return (
    <div className="space-y-6">
      {/* Prototype & Scientific Disclaimer */}
      <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4 flex items-start gap-3 text-xs text-amber-900">
        <Info className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
        <div>
          <span className="font-bold">Anomaly Signal Notice:</span> {data?.notice || 'An anomaly score measures statistical unusualness only. Anomaly does not equal confirmed fraud.'}
        </div>
      </div>

      {/* 4 KPI Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Scored Records</div>
          <div className="mt-2 text-3xl font-extrabold text-blue-600">{data?.total_scored ?? 0}</div>
        </div>
        <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Statistical Outliers (&ge;60)</div>
          <div className="mt-2 text-3xl font-extrabold text-rose-600">{data?.outliers_count ?? 0}</div>
        </div>
        <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Avg Anomaly Score</div>
          <div className="mt-2 text-3xl font-extrabold text-orange-500">{data?.avg_anomaly_score ?? 0}</div>
        </div>
        <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-2xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Detector</div>
          <div className="mt-2 text-2xl font-extrabold text-emerald-600 flex items-center gap-2">
            <Cpu className="w-5 h-5" />
            <span>Isolation Forest</span>
          </div>
        </div>
      </div>

      {/* Unsupervised Outliers Table */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-2xs overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-bold text-slate-900">Unsupervised Anomaly Queue</h2>
            <p className="text-xs text-slate-500">Expected customer median vs observed amount, outlier features, and model version</p>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-slate-50 text-slate-500 uppercase text-[10px] border-b border-slate-200">
                <th className="py-3 px-4">Reference</th>
                <th className="py-3 px-4">Customer</th>
                <th className="py-3 px-4 text-right">Observed (MK)</th>
                <th className="py-3 px-4 text-right">Expected Median</th>
                <th className="py-3 px-4 text-right">Anomaly Score</th>
                <th className="py-3 px-4">Outlier Features</th>
                <th className="py-3 px-4">Model Version</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {records.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-slate-400">
                    No scored transactions yet. Run a synthetic scenario or upload a CSV to view Isolation Forest scores.
                  </td>
                </tr>
              ) : (
                records.map((r: any) => (
                  <tr key={r.transaction_id} className="hover:bg-slate-50/70">
                    <td className="py-3 px-4 font-mono font-bold text-slate-900">{r.reference}</td>
                    <td className="py-3 px-4 font-medium text-slate-700">{r.customer_name}</td>
                    <td className="py-3 px-4 text-right font-mono font-bold">MK {Number(r.amount).toLocaleString()}</td>
                    <td className="py-3 px-4 text-right font-mono text-slate-500">
                      {r.expected_median > 0 ? `MK ${Number(r.expected_median).toLocaleString()}` : 'Insufficient History'}
                    </td>
                    <td className="py-3 px-4 text-right">
                      <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full font-bold text-[11px] ${
                        r.anomaly_score >= 60 ? 'bg-rose-100 text-rose-700' : 'bg-emerald-100 text-emerald-700'
                      }`}>
                        {r.anomaly_score >= 60 && <AlertTriangle className="w-3 h-3" />}
                        {r.anomaly_score} / 100
                      </span>
                    </td>
                    <td className="py-3 px-4 text-[11px] text-slate-600">
                      {r.outlier_features.amount_vs_median}x median • 1h burst: {r.outlier_features.transactions_1h}
                      {r.outlier_features.new_recipient ? ' • New Recipient' : ''}
                      {r.outlier_features.channel_change ? ' • Channel Shift' : ''}
                    </td>
                    <td className="py-3 px-4 font-mono text-[11px] text-slate-500">{r.model_version}</td>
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
