import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Cpu, CheckCircle, BarChart3, AlertCircle, Info, ShieldAlert, Sparkles, ArrowRight } from 'lucide-react';
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, Cell
} from 'recharts';
import { api } from '../services/api';

export const ModelPerformancePage: React.FC = () => {
  const navigate = useNavigate();
  const [performance, setPerformance] = useState<any>(null);
  const [versions, setVersions] = useState<any[]>([]);
  const [rulePrecision, setRulePrecision] = useState<any[]>([]);
  const [personalModelActive, setPersonalModelActive] = useState(false);
  const [personalModelVersion, setPersonalModelVersion] = useState('');
  const [retraining, setRetraining] = useState(false);
  const [retrainMsg, setRetrainMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadModelData();
  }, []);

  const loadModelData = async () => {
    setLoading(true);
    try {
      const [perf, vers, prec] = await Promise.all([
        api.getModelPerformance(),
        api.getModelVersions(),
        api.getRulePrecision().catch(() => ({ rules: [], personal_model_active: false, personal_model_version: '' })),
      ]);
      setPerformance(perf);
      setVersions(vers);
      setRulePrecision(prec.rules || []);
      setPersonalModelActive(Boolean(prec.personal_model_active));
      setPersonalModelVersion(prec.personal_model_version || '');
    } catch (err) {
      console.error('Failed to load model performance:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleRetrainPersonal = async () => {
    setRetraining(true);
    setRetrainMsg(null);
    try {
      const res = await api.retrainPersonalModel();
      setRetrainMsg(
        `Personal Isolation Forest trained on ${res.training_samples} non-fraud transactions (excluded ${res.excluded_confirmed_fraud} confirmed fraud). Active: ${res.model_version}`
      );
      await loadModelData();
    } catch (err: any) {
      setRetrainMsg(err.message || 'Personal model retraining failed');
    } finally {
      setRetraining(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 border-4 border-[#ff6b00] border-t-transparent rounded-full animate-spin"></div>
          <p className="text-sm text-slate-500 font-medium">Computing ML model evaluation metrics...</p>
        </div>
      </div>
    );
  }

  const metrics = performance?.evaluation_summary;
  const cm = performance?.confusion_matrix;
  const catRates = performance?.category_detection_rates || [];
  const features = performance?.feature_importance || [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">Anomaly Detection Model Evaluation</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Empirical evaluation against synthetic ground truth audit dataset (N = 5,000 transactions).
          </p>
        </div>
        <div className="inline-flex items-center gap-2 px-3 py-1.5 bg-[#262320] text-[#ff8c38] border border-[#234570] rounded-lg text-xs font-semibold self-start md:self-auto">
          <Sparkles className="w-4 h-4 text-[#ff6b00]" />
          <span>Active: {performance?.model_version}</span>
        </div>
      </div>

      {/* Primary Statistical Metrics */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
        <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs">
          <div className="text-[11px] font-bold text-slate-500 uppercase tracking-wider">Precision</div>
          <div className="mt-2 text-2xl font-black text-slate-900">
            {(metrics?.precision * 100).toFixed(1)}%
          </div>
          <div className="mt-1 text-[10px] text-slate-400">Low false-alert noise</div>
        </div>

        <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs">
          <div className="text-[11px] font-bold text-slate-500 uppercase tracking-wider">Recall</div>
          <div className="mt-2 text-2xl font-black text-slate-900">
            {(metrics?.recall * 100).toFixed(1)}%
          </div>
          <div className="mt-1 text-[10px] text-slate-400">Planted anomaly coverage</div>
        </div>

        <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs">
          <div className="text-[11px] font-bold text-slate-500 uppercase tracking-wider">F1-Score</div>
          <div className="mt-2 text-2xl font-black text-[#ff6b00]">
            {(metrics?.f1_score * 100).toFixed(1)}%
          </div>
          <div className="mt-1 text-[10px] text-slate-400">Harmonic precision/recall</div>
        </div>

        <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs">
          <div className="text-[11px] font-bold text-slate-500 uppercase tracking-wider">False Positive Rate</div>
          <div className="mt-2 text-2xl font-black text-emerald-600">
            {(metrics?.false_positive_rate * 100).toFixed(2)}%
          </div>
          <div className="mt-1 text-[10px] text-slate-400">Taxpayer burden safety</div>
        </div>

        <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs">
          <div className="text-[11px] font-bold text-slate-500 uppercase tracking-wider">Overall Accuracy</div>
          <div className="mt-2 text-2xl font-black text-slate-900">
            {(metrics?.accuracy * 100).toFixed(1)}%
          </div>
          <div className="mt-1 text-[10px] text-slate-400">Balanced classification</div>
        </div>
      </div>

      {/* Confusion Matrix & Detection by Category */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Confusion Matrix */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-4">
          <div>
            <h3 className="text-sm font-bold text-slate-900">Confusion Matrix</h3>
            <p className="text-xs text-slate-500">Predicted versus verified ground truth audit outcomes</p>
          </div>

          <div className="grid grid-cols-2 gap-3 text-center">
            {/* True Positives */}
            <div className="p-4 bg-emerald-50 rounded-xl border border-emerald-200">
              <div className="text-2xl font-black text-emerald-700">{cm?.true_positives}</div>
              <div className="font-bold text-xs text-emerald-900 mt-1">True Positives (TP)</div>
              <div className="text-[10px] text-emerald-600 mt-0.5">Correctly detected fiscal anomalies</div>
            </div>

            {/* False Positives */}
            <div className="p-4 bg-amber-50 rounded-xl border border-amber-200">
              <div className="text-2xl font-black text-amber-700">{cm?.false_positives}</div>
              <div className="font-bold text-xs text-amber-900 mt-1">False Positives (FP)</div>
              <div className="text-[10px] text-amber-600 mt-0.5">Compliant transactions flagged</div>
            </div>

            {/* False Negatives */}
            <div className="p-4 bg-rose-50 rounded-xl border border-rose-200">
              <div className="text-2xl font-black text-rose-700">{cm?.false_negatives}</div>
              <div className="font-bold text-xs text-rose-900 mt-1">False Negatives (FN)</div>
              <div className="text-[10px] text-rose-600 mt-0.5">Anomalies missed by engine</div>
            </div>

            {/* True Negatives */}
            <div className="p-4 bg-blue-50 rounded-xl border border-blue-200">
              <div className="text-2xl font-black text-blue-700">{cm?.true_negatives}</div>
              <div className="font-bold text-xs text-blue-900 mt-1">True Negatives (TN)</div>
              <div className="text-[10px] text-blue-600 mt-0.5">Compliant records passed cleanly</div>
            </div>
          </div>
        </div>

        {/* Feature Importance */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-4">
          <div>
            <h3 className="text-sm font-bold text-slate-900">Feature Importance Ranking (Isolation Forest)</h3>
            <p className="text-xs text-slate-500">Relative contribution to unsupervised isolation scores</p>
          </div>

          <div className="space-y-3">
            {features.map((feat: any, idx: number) => (
              <div key={idx} className="flex flex-col gap-1 text-xs">
                <div className="flex justify-between">
                  <span className="font-mono font-semibold text-slate-700">{feat.feature}</span>
                  <span className="font-bold text-slate-900">{(feat.importance * 100).toFixed(0)}%</span>
                </div>
                <div className="w-full bg-slate-100 rounded-full h-1.5 overflow-hidden">
                  <div
                    className="bg-[#1c1917] h-1.5 rounded-full"
                    style={{ width: `${feat.importance * 100 * 2.5}%` }}
                  ></div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Detection Rates by Planted Anomaly Category */}
      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-4">
        <div>
          <h3 className="text-sm font-bold text-slate-900">Detection Rate by Anomaly Category</h3>
          <p className="text-xs text-slate-500">Empirical sensitivity across varied manipulation patterns</p>
        </div>

        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={catRates} margin={{ bottom: 30 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
              <XAxis dataKey="category" tick={{ fontSize: 9 }} angle={-20} textAnchor="end" stroke="#64748b" />
              <YAxis tick={{ fontSize: 10 }} stroke="#64748b" domain={[0, 100]} />
              <Tooltip formatter={(value: any) => [`${value}%`, 'Detection Rate']} />
              <Bar dataKey="rate" fill="#ff6b00" radius={[4, 4, 0, 0]}>
                {catRates.map((entry: any, index: number) => (
                  <Cell
                    key={`cell-${index}`}
                    fill={entry.rate >= 90 ? '#10b981' : entry.rate >= 70 ? '#ff6b00' : '#f97316'}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Live Per-Rule Precision & Personal Ledger Model Retraining */}
      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-slate-900">Live Rule Precision (From Your Analyst Dispositions)</h3>
            <p className="text-xs text-slate-500">
              Tracks which rules produce real fraud vs false positives on your ledger so you can tune or suppress noisy rules.
            </p>
          </div>
          <button
            onClick={handleRetrainPersonal}
            disabled={retraining}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#ff6b00] hover:bg-[#ff8533] text-black text-xs font-bold transition cursor-pointer disabled:opacity-50"
          >
            <Cpu className="w-3.5 h-3.5" />
            <span>{retraining ? 'Training on Your Ledger...' : 'Retrain Isolation Forest on My Ledger'}</span>
          </button>
        </div>

        {personalModelActive && (
          <div className="text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 px-3 py-2 rounded-lg">
            Personal Isolation Forest active: <span className="font-mono font-bold">{personalModelVersion}</span>
          </div>
        )}
        {retrainMsg && (
          <div className="text-xs text-slate-800 bg-slate-50 border border-slate-200 px-3 py-2 rounded-lg">
            {retrainMsg}
          </div>
        )}

        {rulePrecision.length === 0 ? (
          <p className="text-xs text-slate-500 py-2">
            No alerts have been raised on your ledger yet. Once analysts mark alerts as Confirmed Fraud or False Positive, live per-rule precision appears here.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="text-slate-500 border-b border-slate-200 uppercase text-[10px]">
                  <th className="py-2 pr-3">Rule / Signal</th>
                  <th className="py-2 pr-3 text-right">Alerts Raised</th>
                  <th className="py-2 pr-3 text-right">Confirmed Fraud</th>
                  <th className="py-2 pr-3 text-right">False Positives</th>
                  <th className="py-2 pr-3 text-right">Legit Exceptions</th>
                  <th className="py-2 text-right">Precision</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rulePrecision.map((r) => (
                  <tr key={r.anomaly_type}>
                    <td className="py-2 pr-3 font-semibold text-slate-900">{r.anomaly_type}</td>
                    <td className="py-2 pr-3 text-right font-mono">{r.total_alerts}</td>
                    <td className="py-2 pr-3 text-right font-mono text-rose-600 font-bold">{r.confirmed_fraud}</td>
                    <td className="py-2 pr-3 text-right font-mono text-amber-600">{r.false_positives}</td>
                    <td className="py-2 pr-3 text-right font-mono text-slate-500">{r.legitimate_exceptions}</td>
                    <td className="py-2 text-right font-mono font-bold">
                      {r.precision_pct !== null ? `${r.precision_pct}%` : 'Unreviewed'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Dual Machine Learning Architecture: Isolation Forest + Sovereign Neural Engine */}
      <div className="bg-gradient-to-br from-[#1c1917] to-[#24160c] text-white p-6 rounded-xl shadow-lg border border-[#ff6b00]/30">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="space-y-2 max-w-3xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#24160c] text-[#ff6b00] border border-[#ff6b00]/40 text-xs font-bold">
              <Sparkles className="w-3.5 h-3.5 text-[#ff6b00]" />
              <span>Hybrid ML Architecture: Tabular Trees + Local Sovereign Neural Engine</span>
            </div>
            <h3 className="text-lg font-bold text-white tracking-tight">
              Complementary Unsupervised Outlier Partitioning &amp; Local Semantic Reasoning
            </h3>
            <p className="text-xs text-slate-300 leading-relaxed">
              FiscalGuard pairs Scikit-learn Isolation Forest (quantitative numeric variance analysis across 6 features) with on-premise local sovereign neural inference to analyze transaction narratives, calculate exact statutory 16.5% standard VAT variances, and synthesize actionable forensic case dossiers without transmitting confidential taxpayer data to third-party clouds.
            </p>
          </div>

          <div className="shrink-0">
            <button
              onClick={() => navigate('/ai-copilot')}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-lg bg-[#ff6b00] hover:bg-[#ff7714] text-slate-950 text-xs font-bold shadow-md transition cursor-pointer"
            >
              <span>Open Forensic AI Copilot</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
