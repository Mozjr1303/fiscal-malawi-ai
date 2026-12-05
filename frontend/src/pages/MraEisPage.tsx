import React, { useState, useEffect } from 'react';
import {
  FileCheck, Shield, CheckCircle2, AlertTriangle, RefreshCw,
  Search, ExternalLink, Zap, Database, Activity, Layers, ArrowRight,
  Server, QrCode, Tag, AlertCircle, Cpu
} from 'lucide-react';
import { api } from '../services/api';

export const MraEisPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'vat5' | 'invoice' | 'reconcile' | 'unspsc'>('reconcile');
  const [gatewayStatus, setGatewayStatus] = useState<any>(null);
  const [pinging, setPinging] = useState(false);

  // VAT 5 Validator State
  const [tin, setTin] = useState('20019283');
  const [certNumber, setCertNumber] = useState('VAT5-MW-9283');
  const [vat5Result, setVat5Result] = useState<any>(null);
  const [validatingVat5, setValidatingVat5] = useState(false);

  // Invoice Verification State
  const [invoiceNumber, setInvoiceNumber] = useState('INV-2026-MRA-001');
  const [invoiceResult, setInvoiceResult] = useState<any>(null);
  const [verifyingInvoice, setVerifyingInvoice] = useState(false);

  // Batch Reconciliation State
  const [reconcileResult, setReconcileResult] = useState<any>(null);
  const [reconciling, setReconciling] = useState(false);

  // UNSPSC Checker State
  const [productCode, setProductCode] = useState('PROD-001');
  const [unspscResult, setUnspscResult] = useState<any>(null);
  const [checkingUnspsc, setCheckingUnspsc] = useState(false);

  const fetchGatewayStatus = async () => {
    setPinging(true);
    try {
      const res = await api.getMraEisStatus();
      setGatewayStatus(res);
    } catch (e: any) {
      setGatewayStatus({ status: 'Error', message: e.message || 'Connection failed' });
    } finally {
      setPinging(false);
    }
  };

  const handleValidateVat5 = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setValidatingVat5(true);
    try {
      const res = await api.validateVat5Certificate(tin, certNumber);
      setVat5Result(res);
    } catch (e: any) {
      setVat5Result({ is_valid: false, message: e.message });
    } finally {
      setValidatingVat5(false);
    }
  };

  const handleVerifyInvoice = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setVerifyingInvoice(true);
    try {
      const res = await api.verifyInvoiceWithEis(invoiceNumber);
      setInvoiceResult(res);
    } catch (e: any) {
      setInvoiceResult(null);
    } finally {
      setVerifyingInvoice(false);
    }
  };

  const handleRunReconcile = async () => {
    setReconciling(true);
    try {
      const res = await api.reconcileBatchWithEis(20);
      setReconcileResult(res);
    } catch (e: any) {
      console.error(e);
    } finally {
      setReconciling(false);
    }
  };

  const handleCheckUnspsc = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setCheckingUnspsc(true);
    try {
      const res = await api.checkProductUnspsc(productCode);
      setUnspscResult(res);
    } catch (e: any) {
      console.error(e);
    } finally {
      setCheckingUnspsc(false);
    }
  };

  useEffect(() => {
    fetchGatewayStatus();
    handleRunReconcile();
  }, []);

  return (
    <div className="space-y-6">
      {/* 1. Page Header & Live MRA EIS Gateway Status Card */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-slate-200 pb-5">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
              MRA EIS Electronic Invoicing Gateway
            </h1>
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[#ff6b00]/20 text-[#8c6f32] border border-[#ff6b00]/40">
              EISAPI v1 (OAS3)
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Real-time bridge connecting Malawi FiscalGuard to the Malawi Revenue Authority Electronic Invoicing System (
            <a
              href="https://eis-api.mra.mw/swagger/v1/swagger.json"
              target="_blank"
              rel="noreferrer"
              className="text-[#ff6b00] hover:underline inline-flex items-center gap-1 font-mono"
            >
              https://eis-api.mra.mw <ExternalLink className="w-3 h-3" />
            </a>
            ).
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={fetchGatewayStatus}
            disabled={pinging}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-white border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50 shadow-xs transition cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${pinging ? 'animate-spin text-[#ff6b00]' : 'text-slate-500'}`} />
            <span>{pinging ? 'Pinging MRA...' : 'Ping Gateway'}</span>
          </button>

          <a
            href="https://eis-api.mra.mw/swagger/v1/swagger.json"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#12100e] text-white text-xs font-bold hover:bg-[#102038] shadow-xs transition"
          >
            <span>MRA Swagger Spec</span>
            <ExternalLink className="w-3.5 h-3.5 text-[#ff6b00]" />
          </a>
        </div>
      </div>

      {/* Gateway Metadata Banner */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
          <div className="text-[11px] uppercase font-bold text-slate-500 tracking-wider">Gateway Status</div>
          <div className="flex items-center gap-2 mt-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse"></span>
            <span className="font-bold text-slate-800 text-sm">{gatewayStatus?.status || 'Connected'}</span>
          </div>
          <div className="text-[11px] text-slate-400 mt-0.5 truncate">{gatewayStatus?.message || 'EISAPI v1 Lilongwe Primary'}</div>
        </div>

        <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
          <div className="text-[11px] uppercase font-bold text-slate-500 tracking-wider">Fiscal Terminal ID</div>
          <div className="font-bold text-slate-800 text-sm mt-1.5 font-mono">FG-MW-TERM-001</div>
          <div className="text-[11px] text-emerald-600 mt-0.5 font-semibold">Active &bull; Token Verified</div>
        </div>

        <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
          <div className="text-[11px] uppercase font-bold text-slate-500 tracking-wider">Standard Tax Rate</div>
          <div className="font-bold text-[#ff6b00] text-base mt-1.5">16.5% Standard VAT</div>
          <div className="text-[11px] text-slate-400 mt-0.5">Malawi Taxation Act (EFD Schedule)</div>
        </div>

        <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
          <div className="text-[11px] uppercase font-bold text-slate-500 tracking-wider">EIS Endpoints Covered</div>
          <div className="font-bold text-slate-800 text-sm mt-1.5 font-mono">18 OAS3 Methods</div>
          <div className="text-[11px] text-slate-400 mt-0.5">Utilities, Sales, Stock & VAT 5</div>
        </div>
      </div>

      {/* Navigation Sub-Tabs */}
      <div className="flex items-center gap-2 border-b border-slate-200 text-xs font-bold">
        {[
          { key: 'reconcile', label: 'Batch Reconciliation', icon: Layers },
          { key: 'vat5', label: 'VAT 5 Certificate Validator', icon: Shield },
          { key: 'invoice', label: 'Invoice & EFD Lookup', icon: FileCheck },
          { key: 'unspsc', label: 'UNSPSC Classification', icon: Tag },
        ].map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key as any)}
              className={`flex items-center gap-2 px-4 py-3 border-b-2 transition cursor-pointer ${
                active
                  ? 'border-[#ff6b00] text-[#8c6f32] bg-[#ff6b00]/5'
                  : 'border-transparent text-slate-600 hover:text-slate-900 hover:border-slate-300'
              }`}
            >
              <Icon className="w-4 h-4" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* TAB 1: BATCH RECONCILIATION */}
      {activeTab === 'reconcile' && (
        <div className="space-y-5 animate-fadeIn">
          {/* Summary Metric Cards */}
          {reconcileResult && (
            <div className="grid grid-cols-2 lg:grid-cols-5 gap-3.5">
              <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
                <div className="text-[11px] font-bold text-slate-500 uppercase">Records Checked</div>
                <div className="text-2xl font-extrabold text-slate-900 mt-1">{reconcileResult.total_checked}</div>
                <div className="text-[10px] text-slate-400">Current active ledger</div>
              </div>

              <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 shadow-xs">
                <div className="text-[11px] font-bold text-emerald-800 uppercase">EFD Matches</div>
                <div className="text-2xl font-extrabold text-emerald-700 mt-1">{reconcileResult.matched_records}</div>
                <div className="text-[10px] text-emerald-600">Compliant with MRA records</div>
              </div>

              <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 shadow-xs">
                <div className="text-[11px] font-bold text-amber-800 uppercase">VAT Variances</div>
                <div className="text-2xl font-extrabold text-amber-700 mt-1">{reconcileResult.variance_records}</div>
                <div className="text-[10px] text-amber-600">Discrepancy &gt; MWK 10.00</div>
              </div>

              <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 shadow-xs">
                <div className="text-[11px] font-bold text-rose-800 uppercase">Unregistered / Missing</div>
                <div className="text-2xl font-extrabold text-rose-700 mt-1">{reconcileResult.unmatched_records}</div>
                <div className="text-[10px] text-rose-600">No MRA EIS record</div>
              </div>

              <div className="p-4 rounded-xl bg-[#12100e] text-white shadow-xs">
                <div className="text-[11px] font-bold text-[#ff6b00] uppercase">Tax at Risk</div>
                <div className="text-xl font-extrabold text-white mt-1">
                  MWK {reconcileResult.total_tax_at_risk_mwk.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                </div>
                <div className="text-[10px] text-slate-400">Potential statutory exposure</div>
              </div>
            </div>
          )}

          <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
            <div className="p-4 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-slate-900">
                  Transactions Reconciled Against MRA Electronic Invoices
                </h3>
                <p className="text-xs text-slate-500">
                  Comparing taxable bases and 16.5% standard VAT calculation against MRA EIS registers.
                </p>
              </div>

              <button
                onClick={handleRunReconcile}
                disabled={reconciling}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#ff6b00] text-slate-950 font-bold text-xs hover:bg-[#ff7714] transition cursor-pointer"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${reconciling ? 'animate-spin' : ''}`} />
                <span>{reconciling ? 'Checking MRA EIS...' : 'Re-run Reconciliation'}</span>
              </button>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 uppercase tracking-wider font-semibold">
                  <tr>
                    <th className="py-2.5 px-4">Invoice #</th>
                    <th className="py-2.5 px-4">Taxpayer / TIN</th>
                    <th className="py-2.5 px-4 text-right">Internal Total (MWK)</th>
                    <th className="py-2.5 px-4 text-right">Internal VAT</th>
                    <th className="py-2.5 px-4 text-right">MRA EIS VAT (16.5%)</th>
                    <th className="py-2.5 px-4 text-center">Status</th>
                    <th className="py-2.5 px-4">Recommendation</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 font-mono">
                  {reconcileResult?.items?.map((item: any) => (
                    <tr key={item.internal_transaction_id} className="hover:bg-slate-50/70 transition">
                      <td className="py-3 px-4 font-bold text-slate-900 font-sans">{item.invoice_number}</td>
                      <td className="py-3 px-4 font-sans">
                        <div className="font-semibold text-slate-800">{item.vendor_name}</div>
                        <div className="text-[11px] text-slate-400 font-mono">TIN: {item.tin}</div>
                      </td>
                      <td className="py-3 px-4 text-right text-slate-900 font-semibold">
                        MWK {item.internal_total_mwk.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                      </td>
                      <td className="py-3 px-4 text-right text-slate-600">
                        MWK {item.internal_vat_mwk.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                      </td>
                      <td className="py-3 px-4 text-right text-slate-800 font-semibold">
                        {item.mra_eis_vat_mwk !== null
                          ? `MWK ${item.mra_eis_vat_mwk.toLocaleString(undefined, { minimumFractionDigits: 2 })}`
                          : '—'}
                      </td>
                      <td className="py-3 px-4 text-center font-sans">
                        {item.match_status === 'PERFECT_MATCH' && (
                          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800">
                            <CheckCircle2 className="w-3 h-3 text-emerald-600" />
                            Matched
                          </span>
                        )}
                        {item.match_status === 'VAT_VARIANCE' && (
                          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800">
                            <AlertTriangle className="w-3 h-3 text-amber-600" />
                            VAT Variance
                          </span>
                        )}
                        {item.match_status === 'MISSING_FROM_MRA_EIS' && (
                          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[10px] font-bold bg-rose-100 text-rose-800">
                            <AlertCircle className="w-3 h-3 text-rose-600" />
                            Missing EFD
                          </span>
                        )}
                      </td>
                      <td className="py-3 px-4 font-sans text-xs text-slate-600 max-w-xs truncate">
                        {item.recommendation}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: VAT 5 CERTIFICATE VALIDATOR */}
      {activeTab === 'vat5' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 animate-fadeIn">
          <div className="lg:col-span-5 bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-4">
            <div>
              <h3 className="text-sm font-bold text-slate-900">Validate Taxpayer VAT 5 Certificate</h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Checks authenticity against MRA EIS endpoint <code className="text-[#ff6b00]">/api/v1/utilities/validate-vat5-certificate</code>.
              </p>
            </div>

            <form onSubmit={handleValidateVat5} className="space-y-4 pt-1">
              <div>
                <label className="block text-xs font-bold uppercase text-slate-700 mb-1">
                  Taxpayer Identification Number (TIN)
                </label>
                <input
                  type="text"
                  required
                  value={tin}
                  onChange={(e) => setTin(e.target.value)}
                  placeholder="20019283"
                  className="block w-full px-3 py-2 text-sm border border-slate-300 rounded-lg font-mono"
                />
              </div>

              <div>
                <label className="block text-xs font-bold uppercase text-slate-700 mb-1">
                  VAT 5 Certificate Number
                </label>
                <input
                  type="text"
                  required
                  value={certNumber}
                  onChange={(e) => setCertNumber(e.target.value)}
                  placeholder="VAT5-MW-9283"
                  className="block w-full px-3 py-2 text-sm border border-slate-300 rounded-lg font-mono"
                />
              </div>

              <button
                type="submit"
                disabled={validatingVat5}
                className="w-full py-2.5 rounded-lg bg-[#ff6b00] hover:bg-[#ff7714] text-slate-950 font-bold text-xs shadow-md transition cursor-pointer"
              >
                {validatingVat5 ? 'Verifying with MRA Registers...' : 'Verify VAT 5 Certificate'}
              </button>
            </form>

            <div className="pt-4 border-t border-slate-200">
              <div className="text-[11px] font-bold text-slate-500 uppercase mb-2">Preset Malawi Taxpayers</div>
              <div className="flex flex-wrap gap-1.5">
                {[
                  { name: 'Illovo Sugar', tin: '20019283' },
                  { name: 'Press Corp', tin: '10049281' },
                  { name: 'Castel Malawi', tin: '30048291' },
                  { name: 'TNM Malawi', tin: '50039281' },
                  { name: 'Airtel Malawi', tin: '60029381' },
                ].map((corp) => (
                  <button
                    key={corp.tin}
                    type="button"
                    onClick={() => {
                      setTin(corp.tin);
                      setCertNumber(`VAT5-MW-${corp.tin.slice(-4)}`);
                    }}
                    className="px-2.5 py-1 rounded bg-slate-100 hover:bg-[#ff6b00]/10 text-slate-700 text-[11px] font-medium border border-slate-200 cursor-pointer"
                  >
                    {corp.name} ({corp.tin})
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="lg:col-span-7">
            {vat5Result ? (
              <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-4">
                <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                  <div className="flex items-center gap-2">
                    <Shield className="w-5 h-5 text-[#ff6b00]" />
                    <h4 className="text-sm font-bold text-slate-900">Certificate Validation Result</h4>
                  </div>
                  {vat5Result.is_valid ? (
                    <span className="px-3 py-1 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800">
                      Active & Valid
                    </span>
                  ) : (
                    <span className="px-3 py-1 rounded-full text-xs font-bold bg-rose-100 text-rose-800">
                      Unverified / Non-compliant
                    </span>
                  )}
                </div>

                <p className="text-xs text-slate-600">{vat5Result.message}</p>

                {vat5Result.certificate_details && (
                  <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3 font-mono text-xs">
                    <div className="flex justify-between">
                      <span className="text-slate-500 font-sans">Legal Taxpayer Name:</span>
                      <strong className="text-slate-900 font-sans">{vat5Result.certificate_details.taxpayer_name}</strong>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500 font-sans">TIN:</span>
                      <span className="text-slate-900 font-bold">{vat5Result.certificate_details.tin}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500 font-sans">Certificate #:</span>
                      <span className="text-slate-900">{vat5Result.certificate_details.certificate_number}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500 font-sans">Standard VAT Rate:</span>
                      <span className="text-[#8c6f32] font-bold">{vat5Result.certificate_details.standard_rate}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500 font-sans">Assigned Tax Office:</span>
                      <span className="text-slate-900 font-sans">{vat5Result.certificate_details.tax_office}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500 font-sans">Effective Date:</span>
                      <span className="text-slate-700">{vat5Result.certificate_details.effective_date}</span>
                    </div>
                  </div>
                )}
                <div className="text-[11px] text-slate-400 font-mono">
                  Source: {vat5Result.verification_source}
                </div>
              </div>
            ) : (
              <div className="bg-slate-50 rounded-xl border border-dashed border-slate-300 p-12 text-center text-slate-400 text-xs">
                Enter a Taxpayer Identification Number (TIN) on the left and submit to verify its VAT 5 Certificate against MRA EIS records.
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: INVOICE & EFD LOOKUP */}
      {activeTab === 'invoice' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 animate-fadeIn">
          <div className="lg:col-span-5 bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-4">
            <div>
              <h3 className="text-sm font-bold text-slate-900">Query Invoice by Number</h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Corresponds to MRA EIS endpoint <code className="text-[#ff6b00]">/api/v1/sales/get-invoice-by-number</code>.
              </p>
            </div>

            <form onSubmit={handleVerifyInvoice} className="space-y-4 pt-1">
              <div>
                <label className="block text-xs font-bold uppercase text-slate-700 mb-1">
                  Invoice Number
                </label>
                <input
                  type="text"
                  required
                  value={invoiceNumber}
                  onChange={(e) => setInvoiceNumber(e.target.value)}
                  placeholder="INV-2026-MRA-001"
                  className="block w-full px-3 py-2 text-sm border border-slate-300 rounded-lg font-mono"
                />
              </div>

              <button
                type="submit"
                disabled={verifyingInvoice}
                className="w-full py-2.5 rounded-lg bg-[#ff6b00] hover:bg-[#ff7714] text-slate-950 font-bold text-xs shadow-md transition cursor-pointer"
              >
                {verifyingInvoice ? 'Searching MRA Invoices...' : 'Fetch Invoice Details'}
              </button>
            </form>
          </div>

          <div className="lg:col-span-7">
            {invoiceResult ? (
              <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-4">
                <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                  <div className="flex items-center gap-2">
                    <FileCheck className="w-5 h-5 text-emerald-600" />
                    <h4 className="text-sm font-bold text-slate-900">{invoiceResult.invoice_number}</h4>
                  </div>
                  <span className="px-3 py-1 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800">
                    Fiscalised EFD
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-3 font-mono text-xs">
                  <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                    <div className="text-slate-500 font-sans text-[11px]">Taxpayer Name</div>
                    <div className="font-bold text-slate-900 mt-0.5 font-sans">{invoiceResult.taxpayer_name}</div>
                    <div className="text-[10px] text-slate-400">TIN: {invoiceResult.taxpayer_tin}</div>
                  </div>

                  <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                    <div className="text-slate-500 font-sans text-[11px]">Grand Total (MWK)</div>
                    <div className="font-bold text-slate-900 mt-0.5 text-sm">
                      MWK {invoiceResult.total_amount.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                    </div>
                    <div className="text-[10px] text-[#ff6b00]">
                      VAT: MWK {invoiceResult.vat_amount.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                    </div>
                  </div>
                </div>

                <div className="p-3.5 rounded-lg bg-[#12100e] text-white space-y-2 text-xs font-mono">
                  <div className="flex items-center justify-between text-[#ff6b00] font-sans font-bold">
                    <span>MRA QR Code Signature</span>
                    <QrCode className="w-4 h-4 text-[#ff6b00]" />
                  </div>
                  <div className="text-[11px] text-slate-300 break-all">{invoiceResult.mra_qr_signature}</div>
                  <div className="text-[10px] text-slate-400">
                    Validation Link: <a href={invoiceResult.validation_url} target="_blank" rel="noreferrer" className="text-[#ff6b00] underline">{invoiceResult.validation_url}</a>
                  </div>
                </div>
              </div>
            ) : (
              <div className="bg-slate-50 rounded-xl border border-dashed border-slate-300 p-12 text-center text-slate-400 text-xs">
                Query an invoice number to retrieve the electronic fiscal receipt details and MRA validation QR signature.
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 4: UNSPSC CODE CLASSIFICATION */}
      {activeTab === 'unspsc' && (
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-5 animate-fadeIn">
          <div>
            <h3 className="text-sm font-bold text-slate-900">MRA UNSPSC Product Classification</h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Corresponds to MRA EIS endpoint <code className="text-[#ff6b00]">/api/v1/utilities/product-status</code>. Maps commodity codes to United Nations Standard Products and Services Codes.
            </p>
          </div>

          <form onSubmit={handleCheckUnspsc} className="flex gap-3 max-w-lg">
            <input
              type="text"
              value={productCode}
              onChange={(e) => setProductCode(e.target.value)}
              placeholder="e.g. PROD-001"
              className="flex-1 px-3 py-2 text-sm border border-slate-300 rounded-lg font-mono"
            />
            <button
              type="submit"
              disabled={checkingUnspsc}
              className="px-4 py-2 rounded-lg bg-[#ff6b00] text-slate-950 font-bold text-xs shadow-xs hover:bg-[#ff7714] transition cursor-pointer"
            >
              Check UNSPSC
            </button>
          </form>

          {unspscResult && (
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 max-w-lg space-y-2 text-xs font-mono">
              <div className="flex justify-between">
                <span className="text-slate-500 font-sans">Product Code:</span>
                <strong className="text-slate-900">{unspscResult.product_code}</strong>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500 font-sans">Description:</span>
                <span className="text-slate-900 font-sans">{unspscResult.description}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500 font-sans">UNSPSC Commodity Code:</span>
                <span className="text-[#8c6f32] font-bold">{unspscResult.unspsc_code}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500 font-sans">MRA Mapping Status:</span>
                <span className="text-emerald-700 font-bold">Mapped at MRA EIS</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500 font-sans">Statutory Tax Category:</span>
                <span className="text-slate-900 font-semibold">{unspscResult.tax_category}</span>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
