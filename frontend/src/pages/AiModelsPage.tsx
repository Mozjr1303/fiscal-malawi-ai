import React, { useEffect, useState } from 'react';
import { Cpu, RefreshCw, CheckCircle2, Info } from 'lucide-react';
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, Legend
} from 'recharts';
import { api } from '../services/api';
import { useAuth } from '../features/auth/AuthContext';
import { useToast } from '../components/ToastContext';

export const AiModelsPage: React.FC = () => {
  const { user } = useAuth();
  const { showToast } = useToast();
  const isAdmin = user?.role === 'Administrator';
  const isAuditor = user?.role === 'Auditor';

  const [modelsData, setModelsData] = useState<any | null>(null);
  const [precisionData, setPrecisionData] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);
  const [trainingBench, setTrainingBench] = useState(false);
  const [trainingPersonal, setTrainingPersonal] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [m, p] = await Promise.all([
        api.getFinguardModels(),
        api.getRulePrecision().catch(() => ({ rules: [] })),
      ]);
      setModelsData(m);
      setPrecisionData(p);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleBenchmark = async () => {
    setTrainingBench(true);
    try {
      await api.trainFinguardBenchmark();
      showToast('Chronological 60/20/20 held-out test evaluation completed.', 'success');
      await load();
    } catch (err: any) {
      showToast(err.message || 'Training failed', 'error');
    } finally {
      setTrainingBench(false);
    }
  };

  const handlePersonal = async () => {
    setTrainingPersonal(true);
    try {
      const res = await api.retrainPersonalModel();
      showToast(`Personal Isolation Forest trained on ${res.training_samples} non-fraud records.`, 'success');
      await load();
    } catch (err: any) {
      showToast(err.message || 'Personal retraining failed', 'error');
    } finally {
      setTrainingPersonal(false);
    }
  };

  if (loading) {
    return <div className="p-8 text-sm text-slate-500">Loading model lifecycle and held-out test metrics...</div>;
  }

  const models = modelsData?.models || [];
  const comparisonChart = models.map((m: any) => ({
    name: m.algorithm.split(' ')[0] + (m.algorithm.includes('Forest') ? ' Forest' : m.algorithm.includes('Regression') ? ' Reg.' : ''),
    precision: Number(((m.metrics?.precision || 0) * 100).toFixed(1)),
    recall: Number(((m.metrics?.recall || 0) * 100).toFixed(1)),
    f1: Number(((m.metrics?.f1_score || 0) * 100).toFixed(1)),
    pr_auc: Number(((m.metrics?.pr_auc || 0) * 100).toFixed(1)),
  }));

  return (
    <div className="space-y-6">
      <div className="bg-blue-50 border border-blue-200 rounded-2xl p-4 flex items-start justify-between gap-4 text-xs text-blue-900">
        <div className="flex items-start gap-3">
          <Info className="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
          <div>
            <strong>Experimental Comparison (Held-Out Chronological Test Set):</strong> Models are evaluated on a chronological 60/20/20 train/validation/test split using clearly labelled synthetic data. Preprocessing is fit strictly on training rows.
          </div>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {!isAuditor && (
            <button onClick={handlePersonal} disabled={trainingPersonal} className="px-3 py-1.5 rounded-lg bg-white border border-blue-300 text-blue-800 font-bold hover:bg-blue-100 cursor-pointer">
              {trainingPersonal ? 'Training...' : 'Retrain Personal IsoForest'}
            </button>
          )}
          {isAdmin && (
            <button onClick={handleBenchmark} disabled={trainingBench} className="px-3 py-1.5 rounded-lg bg-orange-500 hover:bg-orange-600 text-white font-bold flex items-center gap-1.5 cursor-pointer">
              <RefreshCw className={`w-3.5 h-3.5 ${trainingBench ? 'animate-spin' : ''}`} />
              <span>{trainingBench ? 'Running...' : 'Re-run 60/20/20 Benchmark'}</span>
            </button>
          )}
        </div>
      </div>

      {/* Model Comparison Chart */}
      <div className="bg-white rounded-2xl p-6 border border-slate-200/80 shadow-2xs">
        <h2 className="text-sm font-bold text-slate-900 mb-1">Baseline vs Random Forest vs Isolation Forest vs Hybrid Combined</h2>
        <p className="text-xs text-slate-500 mb-4">Genuine held-out test Precision, Recall, F1-Score, and PR-AUC (%)</p>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={comparisonChart}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend />
              <Bar dataKey="precision" name="Precision %" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              <Bar dataKey="recall" name="Recall %" fill="#f97316" radius={[4, 4, 0, 0]} />
              <Bar dataKey="f1" name="F1-Score %" fill="#10b981" radius={[4, 4, 0, 0]} />
              <Bar dataKey="pr_auc" name="PR-AUC %" fill="#6366f1" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Registered Model Versions Table */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-2xs overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Cpu className="w-4 h-4 text-orange-500" />
            Model Versions, Held-Out Metrics &amp; Governance Approval
          </h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-slate-50 text-slate-500 uppercase text-[10px] border-b border-slate-200">
                <th className="py-3 px-4">Version</th>
                <th className="py-3 px-4">Algorithm</th>
                <th className="py-3 px-4 text-right">Precision</th>
                <th className="py-3 px-4 text-right">Recall</th>
                <th className="py-3 px-4 text-right">F1</th>
                <th className="py-3 px-4 text-right">PR-AUC</th>
                <th className="py-3 px-4 text-right">FPR</th>
                <th className="py-3 px-4">Confusion (TP/FP/TN/FN)</th>
                <th className="py-3 px-4">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {models.map((m: any) => {
                const cm = m.metrics?.confusion_matrix || {};
                return (
                  <tr key={m.id} className="hover:bg-slate-50/70">
                    <td className="py-3 px-4 font-mono font-bold text-slate-900">{m.version}</td>
                    <td className="py-3 px-4">
                      <div className="font-semibold">{m.algorithm}</div>
                      <div className="text-[10px] text-slate-400">{m.split_strategy}</div>
                    </td>
                    <td className="py-3 px-4 text-right font-mono">{((m.metrics?.precision || 0) * 100).toFixed(1)}%</td>
                    <td className="py-3 px-4 text-right font-mono">{((m.metrics?.recall || 0) * 100).toFixed(1)}%</td>
                    <td className="py-3 px-4 text-right font-mono font-bold text-emerald-700">{((m.metrics?.f1_score || 0) * 100).toFixed(1)}%</td>
                    <td className="py-3 px-4 text-right font-mono">{((m.metrics?.pr_auc || 0) * 100).toFixed(1)}%</td>
                    <td className="py-3 px-4 text-right font-mono">{((m.metrics?.false_positive_rate || 0) * 100).toFixed(2)}%</td>
                    <td className="py-3 px-4 font-mono text-[11px]">{cm.tp ?? 0} / {cm.fp ?? 0} / {cm.tn ?? 0} / {cm.fn ?? 0}</td>
                    <td className="py-3 px-4">
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-700">
                        <CheckCircle2 className="w-3 h-3" /> {m.approval_status}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Live Disposition Rule Precision */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-2xs p-6 space-y-3">
        <h3 className="text-sm font-bold text-slate-900">Live Alert Precision (Measured From Human Dispositions)</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-slate-50 text-slate-500 uppercase text-[10px] border-b border-slate-200">
                <th className="py-2 px-3">Signal / Rule</th>
                <th className="py-2 px-3 text-right">Alerts</th>
                <th className="py-2 px-3 text-right">Confirmed Fraud</th>
                <th className="py-2 px-3 text-right">False Positives</th>
                <th className="py-2 px-3 text-right">Precision</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(precisionData?.rules || []).length === 0 ? (
                <tr><td colSpan={5} className="py-4 text-center text-slate-400">No reviewed alerts yet.</td></tr>
              ) : (
                (precisionData?.rules || []).map((r: any) => (
                  <tr key={r.anomaly_type}>
                    <td className="py-2 px-3 font-semibold">{r.anomaly_type}</td>
                    <td className="py-2 px-3 text-right font-mono">{r.total_alerts}</td>
                    <td className="py-2 px-3 text-right font-mono text-rose-600 font-bold">{r.confirmed_fraud}</td>
                    <td className="py-2 px-3 text-right font-mono text-amber-600">{r.false_positives}</td>
                    <td className="py-2 px-3 text-right font-mono font-bold">{r.precision_pct !== null ? `${r.precision_pct}%` : 'Unreviewed'}</td>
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
