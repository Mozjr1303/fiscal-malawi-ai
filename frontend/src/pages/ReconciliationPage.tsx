import React, { useEffect, useState } from 'react';
import {
  Landmark, UploadCloud, RefreshCw, CheckCircle2, AlertTriangle,
  Link2, Unlink, FileSpreadsheet, ShieldAlert
} from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../features/auth/AuthContext';
import { useToast } from '../components/ToastContext';

export const ReconciliationPage: React.FC = () => {
  const { user } = useAuth();
  const { showToast } = useToast();
  const isAuditor = user?.role === 'Auditor';

  const [statements, setStatements] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<any | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>('All');
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [bankName, setBankName] = useState('National Bank of Malawi');
  const [accountNumber, setAccountNumber] = useState('');
  const [file, setFile] = useState<File | null>(null);

  // Manual match modal state
  const [matchingLine, setMatchingLine] = useState<any | null>(null);
  const [selectedTxId, setSelectedTxId] = useState<string>('');

  const loadStatements = async (selectId?: string) => {
    setLoading(true);
    try {
      const res = await api.listBankStatements();
      setStatements(res.statements || []);
      const target = selectId || selectedId || res.statements?.[0]?.id || null;
      setSelectedId(target);
      if (target) {
        const d = await api.getBankStatementDetail(target, statusFilter);
        setDetail(d);
      } else {
        setDetail(null);
      }
    } catch (err: any) {
      showToast(err.message || 'Failed to load bank statements', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStatements();
  }, []);

  useEffect(() => {
    if (selectedId) {
      api.getBankStatementDetail(selectedId, statusFilter)
        .then(setDetail)
        .catch(() => {});
    }
  }, [selectedId, statusFilter]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      showToast('Select a CSV bank statement file first', 'warning');
      return;
    }
    setUploading(true);
    try {
      const res = await api.uploadBankStatement(file, bankName, accountNumber || undefined);
      const recon = res.reconciliation;
      showToast(
        `Statement reconciled: ${recon?.match_rate_pct ?? 0}% matched, ${recon?.alerts_raised ?? 0} reconciliation alert(s) raised.`,
        recon?.alerts_raised > 0 ? 'warning' : 'success',
        'Bank Statement Reconciled'
      );
      setFile(null);
      await loadStatements(res.statement.id);
    } catch (err: any) {
      showToast(err.message || 'Bank statement upload failed', 'error');
    } finally {
      setUploading(false);
    }
  };

  const handleRerun = async () => {
    if (!selectedId) return;
    try {
      const recon = await api.rerunStatementReconciliation(selectedId);
      showToast(`Re-matched: ${recon.match_rate_pct}% matched, ${recon.alerts_raised} new alert(s).`, 'info');
      await loadStatements(selectedId);
    } catch (err: any) {
      showToast(err.message || 'Reconciliation failed', 'error');
    }
  };

  const handleManualMatch = async () => {
    if (!matchingLine || !selectedTxId) return;
    try {
      await api.manualMatchBankLine(matchingLine.id, selectedTxId);
      showToast('Bank debit manually matched to invoice (audit-logged).', 'success');
      setMatchingLine(null);
      setSelectedTxId('');
      await loadStatements(selectedId || undefined);
    } catch (err: any) {
      showToast(err.message || 'Manual match failed', 'error');
    }
  };

  const handleUnmatch = async (lineId: string) => {
    try {
      await api.manualUnmatchBankLine(lineId);
      showToast('Bank line unmatched.', 'info');
      await loadStatements(selectedId || undefined);
    } catch (err: any) {
      showToast(err.message || 'Unmatch failed', 'error');
    }
  };

  const summary = detail?.summary;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <Landmark className="w-5 h-5 text-[#ff6b00]" />
            Bank Statement Reconciliation
          </h2>
          <p className="text-sm text-slate-500 mt-0.5">
            Verify ledger payments against exported bank &amp; mobile-money statements (detects ghost payments, amount variances, payee mismatches, and unsupported withdrawals).
          </p>
        </div>
        {selectedId && !isAuditor && (
          <button
            onClick={handleRerun}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#1c1917] hover:bg-[#262320] text-[#ff6b00] border border-[#ff6b00]/40 text-xs font-semibold transition cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Re-run Matching
          </button>
        )}
      </div>

      {/* Upload Statement Form */}
      {!isAuditor && (
        <form onSubmit={handleUpload} className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <UploadCloud className="w-4 h-4 text-[#ff6b00]" />
              Upload Bank Statement CSV
            </h3>
            <span className="text-xs text-slate-500">Auto-detects Date, Narrative/Particulars, Reference/Cheque No, Debit/Withdrawal &amp; Credit</span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Bank / Mobile Money</label>
              <input
                type="text"
                value={bankName}
                onChange={(e) => setBankName(e.target.value)}
                placeholder="e.g. National Bank of Malawi"
                className="w-full px-3 py-2 text-xs rounded-lg border border-slate-300"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Account Number (Optional)</label>
              <input
                type="text"
                value={accountNumber}
                onChange={(e) => setAccountNumber(e.target.value)}
                placeholder="1002348811"
                className="w-full px-3 py-2 text-xs rounded-lg border border-slate-300"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Statement CSV File</label>
              <input
                type="file"
                accept=".csv,text/csv"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="w-full text-xs text-slate-600 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-[#ff6b00] file:text-black file:font-semibold"
                required
              />
            </div>
            <button
              type="submit"
              disabled={uploading}
              className="px-4 py-2 rounded-lg bg-[#ff6b00] hover:bg-[#ff8533] text-black font-bold text-xs transition cursor-pointer disabled:opacity-50"
            >
              {uploading ? 'Reconciling...' : 'Upload & Reconcile'}
            </button>
          </div>
        </form>
      )}

      {/* Statement Selector & Summary KPIs */}
      {statements.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          {statements.map((s) => (
            <button
              key={s.id}
              onClick={() => setSelectedId(s.id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition cursor-pointer flex items-center gap-2 ${
                selectedId === s.id
                  ? 'bg-[#ff6b00] text-black border-[#ff6b00]'
                  : 'bg-white text-slate-700 border-slate-200 hover:border-[#ff6b00]/50'
              }`}
            >
              <FileSpreadsheet className="w-3.5 h-3.5" />
              <span>{s.bank_name} • {s.file_name}</span>
              <span className="font-mono text-[10px] opacity-80">({s.match_rate_pct}%)</span>
            </button>
          ))}
        </div>
      )}

      {summary && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-white rounded-xl border border-slate-200 p-4">
            <div className="text-xs text-slate-500 font-semibold uppercase">Match Rate</div>
            <div className="text-2xl font-extrabold text-emerald-600 font-mono mt-1">{summary.match_rate_pct}%</div>
            <div className="text-xs text-slate-500 mt-1">{summary.matched_lines} matched • {summary.partial_lines} partial</div>
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-4">
            <div className="text-xs text-slate-500 font-semibold uppercase">Bank Debits Checked</div>
            <div className="text-2xl font-extrabold text-slate-900 font-mono mt-1">{summary.total_debit_lines}</div>
            <div className="text-xs text-slate-500 mt-1">{detail.statement.bank_name}</div>
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-4">
            <div className="text-xs text-slate-500 font-semibold uppercase">Unmatched Bank Debits</div>
            <div className="text-2xl font-extrabold text-rose-600 font-mono mt-1">
              MWK {Number(summary.unmatched_bank_value_mwk).toLocaleString()}
            </div>
            <div className="text-xs text-slate-500 mt-1">{summary.unmatched_bank_lines} unsupported debit(s)</div>
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-4">
            <div className="text-xs text-slate-500 font-semibold uppercase">Unreconciled Ledger Payments</div>
            <div className="text-2xl font-extrabold text-amber-600 font-mono mt-1">
              MWK {Number(summary.unmatched_ledger_value_mwk).toLocaleString()}
            </div>
            <div className="text-xs text-slate-500 mt-1">{summary.unmatched_ledger_count} ledger invoice(s) without bank debit</div>
          </div>
        </div>
      )}

      {/* Side-by-Side Bank vs Ledger Table */}
      {detail ? (
        <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
            <h3 className="text-sm font-bold text-slate-900">Bank Debits vs Matched Ledger Invoices</h3>
            <div className="flex items-center gap-1.5">
              {['All', 'Matched', 'Partial', 'Unmatched', 'Manual'].map((st) => (
                <button
                  key={st}
                  onClick={() => setStatusFilter(st)}
                  className={`px-2.5 py-1 rounded-md text-xs font-semibold cursor-pointer ${
                    statusFilter === st ? 'bg-[#ff6b00] text-black' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                  }`}
                >
                  {st}
                </button>
              ))}
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-slate-50 text-slate-500 uppercase text-[11px] border-b border-slate-200">
                  <th className="py-3 px-4">Bank Date</th>
                  <th className="py-3 px-4">Bank Reference / Narrative</th>
                  <th className="py-3 px-4 text-right">Bank Debit (MWK)</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Matched Invoice</th>
                  <th className="py-3 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(detail.lines || []).map((ln: any) => (
                  <tr key={ln.id} className="hover:bg-slate-50/70">
                    <td className="py-3 px-4 font-mono whitespace-nowrap">
                      {ln.line_date ? new Date(ln.line_date).toLocaleDateString() : '—'}
                    </td>
                    <td className="py-3 px-4">
                      <div className="font-semibold text-slate-900">{ln.reference || 'No Ref'}</div>
                      <div className="text-[11px] text-slate-500 max-w-xs truncate">{ln.narrative || '—'}</div>
                    </td>
                    <td className="py-3 px-4 text-right font-mono font-bold text-slate-900">
                      {Number(ln.amount).toLocaleString(undefined, { minimumFractionDigits: 2 })}
                    </td>
                    <td className="py-3 px-4">
                      <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        ln.match_status === 'Matched' || ln.match_status === 'Manual'
                          ? 'bg-emerald-100 text-emerald-700'
                          : ln.match_status === 'Partial'
                          ? 'bg-amber-100 text-amber-700'
                          : 'bg-rose-100 text-rose-700'
                      }`}>
                        {ln.match_status === 'Matched' || ln.match_status === 'Manual' ? <CheckCircle2 className="w-3 h-3" /> : <AlertTriangle className="w-3 h-3" />}
                        {ln.match_status} {ln.match_confidence ? `(${ln.match_confidence}%)` : ''}
                      </span>
                    </td>
                    <td className="py-3 px-4">
                      {ln.matched_transaction ? (
                        <div>
                          <div className="font-semibold text-slate-900">{ln.matched_transaction.invoice_number}</div>
                          <div className="text-[11px] text-slate-500">
                            {ln.matched_transaction.business_name} • MWK {Number(ln.matched_transaction.total_amount).toLocaleString()}
                          </div>
                        </div>
                      ) : (
                        <span className="text-rose-600 font-semibold">No matching invoice (RECON-005)</span>
                      )}
                    </td>
                    <td className="py-3 px-4 text-right">
                      {!isAuditor && (
                        ln.matched_transaction ? (
                          <button
                            onClick={() => handleUnmatch(ln.id)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-300 hover:bg-slate-100 text-slate-700 text-[11px] font-semibold cursor-pointer"
                          >
                            <Unlink className="w-3 h-3" /> Unmatch
                          </button>
                        ) : (
                          <button
                            onClick={() => {
                              setMatchingLine(ln);
                              setSelectedTxId(detail.unmatched_ledger?.[0]?.id || '');
                            }}
                            disabled={!detail.unmatched_ledger?.length}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-[#ff6b00] hover:bg-[#ff8533] text-black text-[11px] font-bold cursor-pointer disabled:opacity-40"
                          >
                            <Link2 className="w-3 h-3" /> Match
                          </button>
                        )
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        !loading && (
          <div className="bg-white rounded-xl border border-slate-200 p-10 text-center text-slate-500 text-sm">
            Upload a bank statement CSV above to start verifying ledger payments against actual bank debits.
          </div>
        )
      )}

      {/* RECON-005 Unsupported Bank Debits */}
      {detail?.unsupported_bank_exceptions?.length > 0 && (
        <div className="bg-white rounded-xl border border-rose-200 p-5 space-y-3">
          <h3 className="text-sm font-bold text-rose-700 flex items-center gap-2">
            <ShieldAlert className="w-4 h-4" />
            RECON-005: Unsupported Bank Debits ({detail.unsupported_bank_exceptions.length})
          </h3>
          <div className="space-y-2">
            {detail.unsupported_bank_exceptions.map((ex: any) => (
              <div key={ex.bank_line_id} className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-900 flex items-center justify-between gap-3">
                <div>
                  <div className="font-bold">{ex.reference || 'No Ref'} — MWK {Number(ex.amount).toLocaleString()}</div>
                  <div className="text-rose-700 mt-0.5">{ex.explanation}</div>
                </div>
                <span className="font-mono text-[11px] text-rose-600 whitespace-nowrap">
                  {ex.line_date ? new Date(ex.line_date).toLocaleDateString() : ''}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Manual Match Modal */}
      {matchingLine && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl border border-slate-200 max-w-md w-full p-5 space-y-4">
            <h4 className="text-sm font-bold text-slate-900">Manual Bank Match</h4>
            <div className="text-xs text-slate-600 bg-slate-50 p-3 rounded-lg border border-slate-200">
              <div><strong>Bank Debit:</strong> MWK {Number(matchingLine.amount).toLocaleString()}</div>
              <div><strong>Reference:</strong> {matchingLine.reference || '—'}</div>
              <div><strong>Narrative:</strong> {matchingLine.narrative || '—'}</div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Select Unmatched Ledger Invoice</label>
              <select
                value={selectedTxId}
                onChange={(e) => setSelectedTxId(e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-lg border border-slate-300"
              >
                {(detail?.unmatched_ledger || []).map((tx: any) => (
                  <option key={tx.id} value={tx.id}>
                    {tx.invoice_number} — {tx.business_name} (MWK {Number(tx.total_amount).toLocaleString()})
                  </option>
                ))}
              </select>
            </div>
            <div className="flex justify-end gap-2">
              <button
                onClick={() => setMatchingLine(null)}
                className="px-3 py-1.5 text-xs font-semibold rounded-lg border border-slate-300 text-slate-700 cursor-pointer"
              >
                Cancel
              </button>
              <button
                onClick={handleManualMatch}
                className="px-4 py-1.5 text-xs font-bold rounded-lg bg-[#ff6b00] text-black cursor-pointer"
              >
                Confirm Match
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
