import React, { useEffect, useState } from 'react';
import { Sparkles, Send } from 'lucide-react';
import { api } from '../services/api';

export const AiPredictionsPage: React.FC = () => {
  const [data, setData] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);

  const [custRef, setCustRef] = useState('CUST-2001');
  const [amount, setAmount] = useState('1450000');
  const [channel, setChannel] = useState('web');
  const [recipientId, setRecipientId] = useState('REC-UNKNOWN-88');
  const [liveScore, setLiveScore] = useState<any | null>(null);
  const [scoring, setScoring] = useState(false);

  const load = () => {
    setLoading(true);
    api.getFinguardPredictions()
      .then(setData)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const handleScore = async (e: React.FormEvent) => {
    e.preventDefault();
    setScoring(true);
    try {
      const res = await api.scoreFinguardTransaction({
        customer_reference: custRef,
        amount: parseFloat(amount) || 50000,
        channel,
        transaction_type: 'transfer',
        recipient_id: recipientId || undefined,
      });
      setLiveScore(res);
    } finally {
      setScoring(false);
    }
  };

  const preds = data?.predictions || [];

  return (
    <div className="space-y-6">
      {/* On-Demand Calibrated Risk Scorer */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form onSubmit={handleScore} className="lg:col-span-5 bg-white rounded-2xl p-6 border border-slate-200/80 shadow-2xs space-y-4">
          <div>
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-orange-500" />
              Test Hybrid Transaction Scoring
            </h2>
            <p className="text-xs text-slate-500">Calculates Random Forest, Logistic Regression baseline, Isolation Forest, and Behavioural score</p>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block font-semibold text-slate-600 mb-1">Customer Ref</label>
              <input value={custRef} onChange={(e) => setCustRef(e.target.value)} className="w-full px-3 py-2 rounded-lg border border-slate-300" required />
            </div>
            <div>
              <label className="block font-semibold text-slate-600 mb-1">Amount (MWK)</label>
              <input type="number" step="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} className="w-full px-3 py-2 rounded-lg border border-slate-300 font-mono" required />
            </div>
            <div>
              <label className="block font-semibold text-slate-600 mb-1">Channel</label>
              <select value={channel} onChange={(e) => setChannel(e.target.value)} className="w-full px-3 py-2 rounded-lg border border-slate-300">
                <option value="mobile">Mobile</option>
                <option value="web">Web</option>
                <option value="pos">POS</option>
                <option value="atm">ATM</option>
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-600 mb-1">Recipient ID</label>
              <input value={recipientId} onChange={(e) => setRecipientId(e.target.value)} className="w-full px-3 py-2 rounded-lg border border-slate-300" />
            </div>
          </div>

          <button type="submit" disabled={scoring} className="w-full py-2.5 rounded-xl bg-orange-500 hover:bg-orange-600 text-white font-bold text-xs flex items-center justify-center gap-2 cursor-pointer">
            <Send className="w-3.5 h-3.5" />
            <span>{scoring ? 'Scoring...' : 'Calculate Calibrated Risk Score'}</span>
          </button>
        </form>

        <div className="lg:col-span-7 bg-white rounded-2xl p-6 border border-slate-200/80 shadow-2xs">
          <h3 className="text-sm font-bold text-slate-900 mb-3">Component Breakdown &amp; Threshold</h3>
          {liveScore ? (
            <div className="space-y-4">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-[10px] text-slate-400 uppercase font-bold">Combined Risk</div>
                  <div className="text-2xl font-extrabold text-orange-500">{liveScore.combined_risk}</div>
                  <div className="text-[10px] font-bold text-slate-700">{liveScore.risk_band}</div>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-[10px] text-slate-400 uppercase font-bold">Random Forest</div>
                  <div className="text-2xl font-extrabold text-blue-600">{liveScore.fraud_score}%</div>
                  <div className="text-[10px] text-slate-500">Threshold: {(liveScore.threshold * 100).toFixed(0)}%</div>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-[10px] text-slate-400 uppercase font-bold">Isolation Forest</div>
                  <div className="text-2xl font-extrabold text-rose-600">{liveScore.anomaly_score}</div>
                  <div className="text-[10px] text-slate-500">0–100 outlier scale</div>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-[10px] text-slate-400 uppercase font-bold">Behaviour</div>
                  <div className="text-xl font-extrabold text-emerald-600">
                    {liveScore.behaviour_score !== null && liveScore.behaviour_score !== undefined ? liveScore.behaviour_score : 'N/A'}
                  </div>
                  <div className="text-[10px] text-slate-500">{liveScore.behaviour_status}</div>
                </div>
              </div>
              <div className="text-xs text-slate-600 bg-slate-50 p-3 rounded-xl border border-slate-200">
                <span className="font-bold text-slate-800 block mb-1">Estimate Notice:</span>
                {liveScore.estimate_disclaimer}
                {liveScore.reasons?.length > 0 && (
                  <ul className="mt-2 list-disc pl-4 space-y-1">
                    {liveScore.reasons.map((r: string, i: number) => <li key={i}>{r}</li>)}
                  </ul>
                )}
              </div>
            </div>
          ) : (
            <div className="text-xs text-slate-400 py-10 text-center">
              Submit the form on the left to inspect calibrated model probabilities, thresholds, and contributing factors.
            </div>
          )}
        </div>
      </div>

      {/* Stored Hybrid Predictions Table */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-2xs overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
          <h3 className="text-sm font-bold text-slate-900">Stored Hybrid Transaction Predictions</h3>
          <span className="text-xs text-slate-500">Weights: RF 35% + IsoForest 25% + Behaviour 20% + Rules 20%</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-slate-50 text-slate-500 uppercase text-[10px] border-b border-slate-200">
                <th className="py-3 px-4">Reference</th>
                <th className="py-3 px-4">Customer</th>
                <th className="py-3 px-4 text-right">Amount (MK)</th>
                <th className="py-3 px-4 text-right">RF Prob</th>
                <th className="py-3 px-4 text-right">Anomaly</th>
                <th className="py-3 px-4 text-right">Behaviour</th>
                <th className="py-3 px-4 text-right">Rules</th>
                <th className="py-3 px-4 text-right">Combined Risk</th>
                <th className="py-3 px-4">Band</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr><td colSpan={9} className="py-6 text-center text-slate-400">Loading predictions...</td></tr>
              ) : preds.length === 0 ? (
                <tr><td colSpan={9} className="py-6 text-center text-slate-400">No scored predictions yet.</td></tr>
              ) : (
                preds.map((p: any) => (
                  <tr key={p.transaction_id} className="hover:bg-slate-50/70">
                    <td className="py-3 px-4 font-mono font-bold">{p.reference}</td>
                    <td className="py-3 px-4">{p.customer_name}</td>
                    <td className="py-3 px-4 text-right font-mono">MK {Number(p.amount).toLocaleString()}</td>
                    <td className="py-3 px-4 text-right font-mono">{p.fraud_score}%</td>
                    <td className="py-3 px-4 text-right font-mono">{p.anomaly_score}</td>
                    <td className="py-3 px-4 text-right font-mono">{p.behaviour_score ?? 'N/A'}</td>
                    <td className="py-3 px-4 text-right font-mono">{p.rule_score}</td>
                    <td className="py-3 px-4 text-right font-mono font-extrabold text-slate-900">{p.combined_risk}</td>
                    <td className="py-3 px-4">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        p.risk_band === 'Urgent review' ? 'bg-rose-100 text-rose-700'
                        : p.risk_band === 'High priority' ? 'bg-orange-100 text-orange-700'
                        : p.risk_band === 'Review' ? 'bg-amber-100 text-amber-700'
                        : 'bg-emerald-100 text-emerald-700'
                      }`}>{p.risk_band}</span>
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
