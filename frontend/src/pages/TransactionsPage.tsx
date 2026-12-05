import React, { useState, useEffect } from 'react';
import { Search, Filter, Receipt, AlertTriangle, Eye, X, CheckCircle, Clock, Plus, Calculator } from 'lucide-react';
import { api } from '../services/api';
import { Transaction, AnomalyAlert } from '../types';
import { useToast } from '../components/ToastContext';

export const TransactionsPage: React.FC = () => {
  const { showToast } = useToast();
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [selectedTxDetails, setSelectedTxDetails] = useState<{ transaction: Transaction; alerts: AnomalyAlert[] } | null>(null);
  const [detailsLoading, setDetailsLoading] = useState(false);

  // Manual Entry Modal State
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [creatingTx, setCreatingTx] = useState(false);
  const [bizRef, setBizRef] = useState('20019283');
  const [bizName, setBizName] = useState('Illovo Sugar Malawi Plc');
  const [invNum, setInvNum] = useState(`INV-MW-${Math.floor(1000 + Math.random() * 9000)}`);
  const [txDate, setTxDate] = useState(new Date().toISOString().split('T')[0]);
  const [taxableAmt, setTaxableAmt] = useState('200000');
  const [vatAmt, setVatAmt] = useState('33000');
  const [totalAmt, setTotalAmt] = useState('233000');
  const [payRef, setPayRef] = useState('EFT-NBM-9012');
  const [payAmt, setPayAmt] = useState('233000');

  useEffect(() => {
    loadTransactions();
    const onLiveTx = () => loadTransactions();
    window.addEventListener('fiscalguard:live-transaction', onLiveTx);
    return () => window.removeEventListener('fiscalguard:live-transaction', onLiveTx);
  }, [page, statusFilter]);

  const loadTransactions = async () => {
    setLoading(true);
    try {
      const data = await api.getTransactions({
        search,
        validation_status: statusFilter,
        page,
        page_size: 25
      });
      setTransactions(data);
    } catch (err) {
      console.error('Failed to load transactions:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    loadTransactions();
  };

  const inspectTransaction = async (id: string) => {
    setDetailsLoading(true);
    try {
      const data = await api.getTransaction(id);
      setSelectedTxDetails(data);
    } catch (err: any) {
      showToast(err.message || 'Failed to load transaction details.', 'error');
    } finally {
      setDetailsLoading(false);
    }
  };

  const handleCreateManualTx = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreatingTx(true);
    try {
      const amt = parseFloat(totalAmt) || 0;
      const created = await api.createManualTransaction({
        business_reference: bizRef,
        business_name: bizName,
        invoice_number: invNum,
        transaction_date: txDate,
        taxable_amount: amt,
        vat_amount: 0,
        total_amount: amt,
        payment_reference: payRef || undefined,
        payment_amount: payAmt ? parseFloat(payAmt) : undefined,
        auto_detect: true,
      });
      setShowCreateModal(false);
      await loadTransactions();
      if (created.validation_status === 'Flagged') {
        showToast(
          `Invoice ${created.invoice_number} recorded and FLAGGED with ${created.alert_count} anomaly alert(s).`,
          'warning',
          'Anomaly Flagged'
        );
      } else {
        showToast(
          `Invoice ${created.invoice_number} recorded and passed fraud & settlement checks.`,
          'success',
          'Invoice Cleared'
        );
      }
    } catch (err: any) {
      showToast(err.message || 'Failed to record invoice transaction.', 'error');
    } finally {
      setCreatingTx(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">Fiscal Invoice Ledger</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Query, audit, and inspect stored invoice records and corresponding settlement proofs.
          </p>
        </div>
        
        {/* Search & Filter Bar */}
        <form onSubmit={handleSearchSubmit} className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="w-3.5 h-3.5 absolute left-3 top-3 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search invoice or taxpayer..."
              className="pl-8 pr-3 py-1.5 text-xs border border-slate-300 rounded-lg focus:ring-1 focus:ring-[#ff6b00] outline-hidden text-slate-800 w-48 sm:w-64"
            />
          </div>

          <select
            value={statusFilter}
            onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}
            className="py-1.5 px-3 text-xs border border-slate-300 rounded-lg text-slate-700 focus:ring-1 focus:ring-[#ff6b00] outline-hidden"
          >
            <option value="">All Statuses</option>
            <option value="Valid">Valid Records</option>
            <option value="Flagged">Flagged Anomalies</option>
            <option value="Quarantine">Quarantine</option>
          </select>

          <button
            type="submit"
            className="px-3 py-1.5 bg-[#1c1917] hover:bg-[#262320] text-white rounded-lg text-xs font-semibold cursor-pointer border border-white/10"
          >
            Filter
          </button>

          <button
            type="button"
            onClick={() => {
              setInvNum(`INV-MW-${Math.floor(1000 + Math.random() * 9000)}`);
              setShowCreateModal(true);
            }}
            className="flex items-center gap-1.5 px-3.5 py-1.5 bg-[#ff6b00] hover:bg-[#ff7714] text-black rounded-lg text-xs font-bold cursor-pointer shadow-sm"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Record Invoice</span>
          </button>
        </form>
      </div>

      {/* Main Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 uppercase tracking-wider font-semibold">
              <tr>
                <th className="py-3 px-4">Invoice #</th>
                <th className="py-3 px-4">Vendor / Business</th>
                <th className="py-3 px-4">Date</th>
                <th className="py-3 px-4 text-right">Invoice Amount (MWK)</th>
                <th className="py-3 px-4 text-right">Settled Amount (MWK)</th>
                <th className="py-3 px-4">Payment Ref</th>
                <th className="py-3 px-4 text-center">Status</th>
                <th className="py-3 px-4 text-center">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={8} className="py-12 text-center text-slate-400">
                    Loading transactions...
                  </td>
                </tr>
              ) : transactions.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-12 text-center text-slate-400">
                    No transactions match the selected filters.
                  </td>
                </tr>
              ) : (
                transactions.map((tx) => (
                  <tr key={tx.id} className="hover:bg-slate-50 transition">
                    <td className="py-3 px-4 font-mono font-semibold text-slate-900">
                      {tx.invoice_number}
                    </td>
                    <td className="py-3 px-4">
                      <div className="font-semibold text-slate-900">{tx.business_name}</div>
                      <div className="text-[10px] text-slate-400 font-mono">{tx.business_reference}</div>
                    </td>
                    <td className="py-3 px-4 text-slate-600 whitespace-nowrap">
                      {new Date(tx.transaction_date).toLocaleDateString()}
                    </td>
                    <td className="py-3 px-4 text-right font-mono font-bold text-slate-900">
                      {Number(tx.total_amount).toLocaleString(undefined, { minimumFractionDigits: 2 })}
                    </td>
                    <td className="py-3 px-4 text-right font-mono text-slate-700">
                      {tx.payment_amount !== null && tx.payment_amount !== undefined
                        ? Number(tx.payment_amount).toLocaleString(undefined, { minimumFractionDigits: 2 })
                        : '—'}
                    </td>
                    <td className="py-3 px-4 text-slate-500 font-mono text-[11px]">
                      {tx.payment_reference || <span className="text-slate-300 italic">None</span>}
                    </td>
                    <td className="py-3 px-4 text-center">
                      {tx.validation_status === 'Flagged' ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-100 text-rose-700">
                          <AlertTriangle className="w-3 h-3" />
                          Flagged ({tx.alert_count ?? 1})
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-100 text-emerald-700">
                          <CheckCircle className="w-3 h-3" />
                          Valid
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-4 text-center">
                      <button
                        onClick={() => inspectTransaction(tx.id)}
                        className="p-1.5 rounded text-slate-600 hover:text-slate-900 hover:bg-slate-100 cursor-pointer"
                        title="View Full Ledger Details"
                      >
                        <Eye className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Bar */}
        <div className="p-4 border-t border-slate-200 flex items-center justify-between text-xs text-slate-500">
          <div>Page {page}</div>
          <div className="flex gap-2">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page === 1}
              className="px-3 py-1 bg-slate-100 hover:bg-slate-200 rounded disabled:opacity-50 cursor-pointer"
            >
              Previous
            </button>
            <button
              onClick={() => setPage((p) => p + 1)}
              disabled={transactions.length < 25}
              className="px-3 py-1 bg-slate-100 hover:bg-slate-200 rounded disabled:opacity-50 cursor-pointer"
            >
              Next
            </button>
          </div>
        </div>
      </div>

      {/* Record Manual Invoice Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-xs">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-2xl border border-slate-200">
            <div className="flex items-center justify-between pb-3 border-b border-slate-200">
              <div className="flex items-center gap-2">
                <Receipt className="w-5 h-5 text-[#ff6b00]" />
                <h3 className="text-base font-bold text-slate-900">Record &amp; Audit Fiscal Invoice</h3>
              </div>
              <button onClick={() => setShowCreateModal(false)} className="text-slate-400 hover:text-slate-700 cursor-pointer">
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleCreateManualTx} className="mt-4 space-y-3.5 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Taxpayer TIN / Reference</label>
                  <input
                    type="text"
                    required
                    value={bizRef}
                    onChange={(e) => setBizRef(e.target.value)}
                    className="w-full p-2 border border-slate-300 rounded-lg font-mono"
                  />
                </div>
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Legal / Trading Name</label>
                  <input
                    type="text"
                    required
                    value={bizName}
                    onChange={(e) => setBizName(e.target.value)}
                    className="w-full p-2 border border-slate-300 rounded-lg"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Invoice Number</label>
                  <input
                    type="text"
                    required
                    value={invNum}
                    onChange={(e) => setInvNum(e.target.value)}
                    className="w-full p-2 border border-slate-300 rounded-lg font-mono"
                  />
                </div>
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Transaction Date</label>
                  <input
                    type="date"
                    required
                    value={txDate}
                    onChange={(e) => setTxDate(e.target.value)}
                    className="w-full p-2 border border-slate-300 rounded-lg"
                  />
                </div>
              </div>

              <div>
                <label className="block font-bold text-slate-700 mb-1">Invoice Total Amount (MWK)</label>
                <input
                  type="number"
                  step="0.01"
                  required
                  value={totalAmt}
                  onChange={(e) => {
                    setTotalAmt(e.target.value);
                    setPayAmt(e.target.value);
                  }}
                  className="w-full p-2.5 border border-slate-300 rounded-lg font-mono font-bold"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Settlement Payment Ref</label>
                  <input
                    type="text"
                    value={payRef}
                    onChange={(e) => setPayRef(e.target.value)}
                    placeholder="e.g. EFT-NBM-9012"
                    className="w-full p-2 border border-slate-300 rounded-lg font-mono"
                  />
                </div>
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Settled Amount (MWK)</label>
                  <input
                    type="number"
                    step="0.01"
                    value={payAmt}
                    onChange={(e) => setPayAmt(e.target.value)}
                    className="w-full p-2 border border-slate-300 rounded-lg font-mono"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-3 border-t border-slate-200">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg font-bold cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creatingTx}
                  className="px-4 py-2 bg-[#ff6b00] hover:bg-[#ff7714] text-black rounded-lg font-bold cursor-pointer shadow-md"
                >
                  {creatingTx ? 'Auditing & Saving...' : 'Record & Run Statutory Audit'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Transaction Details Drawer / Modal */}
      {selectedTxDetails && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50">
          <div className="bg-white rounded-2xl max-w-2xl w-full p-6 shadow-2xl border border-slate-200 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between pb-4 border-b border-slate-200">
              <div className="flex items-center gap-2">
                <Receipt className="w-5 h-5 text-[#ff6b00]" />
                <h3 className="text-base font-bold text-slate-900">
                  Fiscal Record: {selectedTxDetails.transaction.invoice_number}
                </h3>
              </div>
              <button
                onClick={() => setSelectedTxDetails(null)}
                className="text-slate-400 hover:text-slate-700"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Content Details */}
            <div className="mt-4 space-y-4 text-xs">
              <div className="grid grid-cols-2 gap-3 bg-slate-50 p-4 rounded-xl border border-slate-200">
                <div>
                  <span className="text-slate-500">Vendor / Business:</span>
                  <div className="font-bold text-slate-900">{selectedTxDetails.transaction.business_name}</div>
                  <div className="font-mono text-slate-500">{selectedTxDetails.transaction.business_reference}</div>
                </div>
                <div>
                  <span className="text-slate-500">Transaction Date:</span>
                  <div className="font-semibold text-slate-900">
                    {new Date(selectedTxDetails.transaction.transaction_date).toLocaleString()}
                  </div>
                </div>
                <div>
                  <span className="text-slate-500">Total Invoice Amount:</span>
                  <div className="font-mono font-bold text-slate-900 text-sm">
                    MWK {Number(selectedTxDetails.transaction.total_amount).toLocaleString(undefined, { minimumFractionDigits: 2 })}
                  </div>
                </div>
                <div>
                  <span className="text-slate-500">Settled Payment Amount:</span>
                  <div className="font-mono font-semibold text-slate-900">
                    {selectedTxDetails.transaction.payment_amount !== null
                      ? `MWK ${Number(selectedTxDetails.transaction.payment_amount).toLocaleString(undefined, { minimumFractionDigits: 2 })}`
                      : 'Not Recorded'}
                  </div>
                </div>
              </div>

              {/* Triggered Alerts Section */}
              <div>
                <h4 className="font-bold text-slate-900 mb-2 flex items-center gap-1.5">
                  <AlertTriangle className="w-4 h-4 text-amber-600" />
                  <span>Detection Engine Findings ({selectedTxDetails.alerts.length})</span>
                </h4>
                {selectedTxDetails.alerts.length === 0 ? (
                  <div className="p-3 bg-emerald-50 text-emerald-800 rounded-lg">
                    No statutory violations or statistical outliers detected on this record.
                  </div>
                ) : (
                  <div className="space-y-2">
                    {selectedTxDetails.alerts.map((al) => (
                      <div key={al.id} className="p-3.5 rounded-lg border border-rose-200 bg-rose-50/50 space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-rose-900">{al.anomaly_type}</span>
                          <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-rose-100 text-rose-800">
                            Risk {al.risk_score} ({al.risk_level})
                          </span>
                        </div>
                        <p className="text-slate-700 text-xs">{al.explanation}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="mt-6 flex justify-end">
              <button
                onClick={() => setSelectedTxDetails(null)}
                className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 font-bold rounded-lg cursor-pointer"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
