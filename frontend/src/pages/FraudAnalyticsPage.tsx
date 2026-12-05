import React, { useState, useEffect } from 'react';
import {
  TrendingUp, AlertTriangle, ShieldCheck, MapPin, Calendar, CreditCard,
  Layers, ExternalLink, RefreshCw, BarChart2, Filter, CheckCircle2,
  FileSpreadsheet, ArrowUpRight, Sparkles, Building2, AlertCircle,
  Search, Shield, Info, Check, Calculator
} from 'lucide-react';
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, Legend, Cell
} from 'recharts';
import { api } from '../services/api';

export const FraudAnalyticsPage: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'overview' | 'inspector'>('overview');

  // Inspector State (Dhanyaa24 Supervised Model)
  const [vendorName, setVendorName] = useState('Apex Supplies Ltd');
  const [invoiceNumber, setInvoiceNumber] = useState('INV-2026-8801');
  const [invoiceDate, setInvoiceDate] = useState('2026-05-15');
  const [totalAmount, setTotalAmount] = useState('5000000.00');
  const [taxableAmount, setTaxableAmount] = useState('4291845.50');
  const [vatAmount, setVatAmount] = useState('708154.50');
  const [inspectLoading, setInspectLoading] = useState(false);
  const [inspectResult, setInspectResult] = useState<any>(null);

  const loadData = async () => {
    setLoading(true);
    try {
      const res = await api.getFraudAnalytics();
      setData(res);
    } catch (e) {
      console.error('Failed to load fraud analytics:', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleInspect = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setInspectLoading(true);
    try {
      const res = await api.inspectInvoice({
        amount: parseFloat(totalAmount) || 0,
        vendor_name: vendorName,
        invoice_number: invoiceNumber,
        date: invoiceDate,
        taxable_amount: parseFloat(taxableAmount) || undefined,
        vat_amount: parseFloat(vatAmount) || undefined,
      });
      setInspectResult(res);
    } catch (err: any) {
      alert(err.message || 'Inspection failed.');
    } finally {
      setInspectLoading(false);
    }
  };

  const applyPreset = (presetType: 'high' | 'zscore' | 'genuine') => {
    if (presetType === 'high') {
      setVendorName('Delta Traders Ltd');
      setInvoiceNumber('INV-FAB-5000');
      setTotalAmount('5000000.00'); // Exact round multiple
      setTaxableAmount('4500000.00');
      setVatAmount('500000.00'); // Arithmetic and rate mismatch
    } else if (presetType === 'zscore') {
      setVendorName('Nyika Logistics');
      setInvoiceNumber('INV-ZSC-9912');
      setTotalAmount('8500000.00'); // Far exceeds normal vendor baseline
      setTaxableAmount('7296137.34');
      setVatAmount('1203862.66');
    } else {
      setVendorName('Blantyre Commercial Wholesalers');
      setInvoiceNumber('INV-GEN-1044');
      setTotalAmount('116500.00');
      setTaxableAmount('100000.00');
      setVatAmount('16500.00'); // Exact 16.5% standard VAT
    }
    setInspectResult(null);
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 border-4 border-[#ff6b00] border-t-transparent rounded-full animate-spin"></div>
          <p className="text-sm text-slate-500 font-medium">Loading executive fraud analytics...</p>
        </div>
      </div>
    );
  }

  const regional = data?.regional_breakdown || [];
  const seasonality = data?.monthly_seasonality || [];
  const channels = data?.payment_channels || [];
  const rules = data?.rule_performance_matrix || [];

  return (
    <div className="space-y-6">
      {/* 1. Header & Dual Benchmark Attribution */}
      <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 flex-wrap">
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
              Executive Invoice Fraud & Risk Analytics
            </h1>
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[#ff6b00]/20 text-[#8c6f32] border border-[#ff6b00]/40">
              Opoku &amp; Dhanyaa ML Architecture
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1 max-w-4xl">
            Synthesized fraud analysis combining{' '}
            <a
              href="https://github.com/Elvis-Opoku/Invoice-Fraud-Detection.git"
              target="_blank"
              rel="noreferrer"
              className="text-[#ff6b00] hover:underline font-semibold inline-flex items-center gap-0.5"
            >
              Elvis Opoku&apos;s Composite Ledger Architecture <ExternalLink className="w-3 h-3" />
            </a>{' '}
            with{' '}
            <a
              href="https://github.com/Dhanyaa24/Invoice_fraud_detection"
              target="_blank"
              rel="noreferrer"
              className="text-[#ff6b00] hover:underline font-semibold inline-flex items-center gap-0.5"
            >
              Dhanyaa&apos;s Supervised Random Forest Classifier <ExternalLink className="w-3 h-3" />
            </a>
            , adapted for Malawi Kwacha (MWK), 16.5% standard VAT, and MRA EISAPI standards.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {/* Tab Switcher */}
          <div className="flex p-1 bg-slate-100 rounded-lg border border-slate-200 text-xs">
            <button
              onClick={() => setActiveTab('overview')}
              className={`px-3 py-1.5 rounded-md font-semibold transition ${
                activeTab === 'overview'
                  ? 'bg-white text-slate-900 shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Regional Overview
            </button>
            <button
              onClick={() => setActiveTab('inspector')}
              className={`px-3 py-1.5 rounded-md font-semibold transition flex items-center gap-1.5 ${
                activeTab === 'inspector'
                  ? 'bg-[#1c1917] text-[#ff6b00] shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Search className="w-3.5 h-3.5" />
              <span>Single Invoice Inspector</span>
            </button>
          </div>

          <button
            onClick={loadData}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50 shadow-xs transition cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5 text-slate-500" />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {activeTab === 'inspector' ? (
        /* SINGLE INVOICE FORENSIC INSPECTOR (DHANYAA24 ARCHITECTURE) */
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Input Form & Presets */}
            <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-5">
              <div>
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <Calculator className="w-4 h-4 text-[#ff6b00]" />
                  <span>Single Invoice Forensic Inspector</span>
                </h3>
                <p className="text-xs text-slate-500 mt-1">
                  Extracts Dhanyaa ML features (`is_round_amount`, `vendor_freq`, `amount_zscore`) and computes calibrated Random Forest fraud probability.
                </p>
              </div>

              {/* Benchmark Presets */}
              <div className="space-y-1.5">
                <span className="text-[11px] font-bold text-slate-700">Quick Test Scenarios:</span>
                <div className="grid grid-cols-1 gap-1.5">
                  <button
                    type="button"
                    onClick={() => applyPreset('high')}
                    className="text-left text-xs p-2 rounded-lg border border-rose-200 bg-rose-50 hover:bg-rose-100 text-rose-800 transition cursor-pointer font-medium"
                  >
                    🚨 High-Risk: MWK 5,000,000 Round Figure
                  </button>
                  <button
                    type="button"
                    onClick={() => applyPreset('zscore')}
                    className="text-left text-xs p-2 rounded-lg border border-amber-200 bg-amber-50 hover:bg-amber-100 text-amber-800 transition cursor-pointer font-medium"
                  >
                    ⚠️ Medium-Risk: Baseline Z-Score Spike
                  </button>
                  <button
                    type="button"
                    onClick={() => applyPreset('genuine')}
                    className="text-left text-xs p-2 rounded-lg border border-emerald-200 bg-emerald-50 hover:bg-emerald-100 text-emerald-800 transition cursor-pointer font-medium"
                  >
                    ✅ Genuine: Exact 16.5% Standard VAT
                  </button>
                </div>
              </div>

              {/* Form */}
              <form onSubmit={handleInspect} className="space-y-3.5 text-xs">
                <div>
                  <label className="block text-slate-700 font-semibold mb-1">Vendor / Taxpayer</label>
                  <input
                    type="text"
                    value={vendorName}
                    onChange={(e) => setVendorName(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 focus:outline-hidden focus:ring-2 focus:ring-[#ff6b00]/50"
                    required
                  />
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-slate-700 font-semibold mb-1">Invoice Number</label>
                    <input
                      type="text"
                      value={invoiceNumber}
                      onChange={(e) => setInvoiceNumber(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 focus:outline-hidden focus:ring-2 focus:ring-[#ff6b00]/50"
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-slate-700 font-semibold mb-1">Invoice Date</label>
                    <input
                      type="date"
                      value={invoiceDate}
                      onChange={(e) => setInvoiceDate(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 focus:outline-hidden focus:ring-2 focus:ring-[#ff6b00]/50"
                      required
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-slate-700 font-semibold mb-1">Invoice Total Amount (MWK)</label>
                  <input
                    type="number"
                    step="0.01"
                    value={totalAmount}
                    onChange={(e) => {
                      setTotalAmount(e.target.value);
                      setTaxableAmount(e.target.value);
                      setVatAmount('0');
                    }}
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 font-mono font-bold text-slate-900 focus:outline-hidden focus:ring-2 focus:ring-[#ff6b00]/50"
                    required
                  />
                </div>

                <button
                  type="submit"
                  disabled={inspectLoading}
                  className="w-full py-2.5 rounded-lg bg-[#1c1917] hover:bg-[#262320] text-[#ff6b00] font-bold shadow-xs transition cursor-pointer flex items-center justify-center gap-2 disabled:opacity-50"
                >
                  <Sparkles className="w-4 h-4" />
                  <span>{inspectLoading ? 'Evaluating Model...' : 'Execute Forensic Inspection'}</span>
                </button>
              </form>
            </div>

            {/* Results Panel */}
            <div className="lg:col-span-2 space-y-5">
              {inspectResult ? (
                <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-6">
                  {/* Probability Header */}
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-5 border-b border-slate-200">
                    <div>
                      <div className="text-xs text-slate-500 font-semibold uppercase tracking-wider">
                        Supervised Random Forest Assessment
                      </div>
                      <div className="text-xl font-bold text-slate-900 mt-0.5">
                        {inspectResult.vendor} • {inspectResult.invoice_number}
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-xs text-slate-500 font-medium">Fraud Probability</div>
                      <div className="text-3xl font-extrabold text-slate-900 font-mono">
                        {inspectResult.fraud_score}%
                      </div>
                    </div>
                  </div>

                  {/* Visual Risk Bar & Indicator */}
                  <div>
                    <div className="w-full h-3 bg-slate-100 rounded-full overflow-hidden flex">
                      <div
                        className={`h-full transition-all duration-500 ${
                          inspectResult.risk_level === 'Critical'
                            ? 'bg-rose-500'
                            : inspectResult.risk_level === 'High'
                            ? 'bg-orange-500'
                            : inspectResult.risk_level === 'Medium'
                            ? 'bg-amber-400'
                            : 'bg-emerald-500'
                        }`}
                        style={{ width: `${Math.min(100, Math.max(5, inspectResult.fraud_score))}%` }}
                      ></div>
                    </div>
                    <div className={`mt-3 p-3 rounded-lg border text-xs font-semibold flex items-center gap-2 ${
                      inspectResult.risk_color === 'red'
                        ? 'bg-rose-50 border-rose-200 text-rose-900'
                        : inspectResult.risk_color === 'orange'
                        ? 'bg-orange-50 border-orange-200 text-orange-900'
                        : inspectResult.risk_color === 'yellow'
                        ? 'bg-amber-50 border-amber-200 text-amber-900'
                        : 'bg-emerald-50 border-emerald-200 text-emerald-900'
                    }`}>
                      <Shield className="w-4 h-4 shrink-0" />
                      <span>{inspectResult.risk_label}</span>
                    </div>
                  </div>

                  {/* Dhanyaa Extracted Features Grid */}
                  <div>
                    <h4 className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-2.5">
                      Extracted Dhanyaa Feature Vector (5 Dimensions)
                    </h4>
                    <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 font-mono text-center">
                      <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                        <div className="text-[10px] text-slate-500 uppercase">Amount (MWK)</div>
                        <div className="text-xs font-bold text-slate-900 mt-0.5 truncate">
                          {inspectResult.features_extracted.amount.toLocaleString()}
                        </div>
                      </div>
                      <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                        <div className="text-[10px] text-slate-500 uppercase">Round Amount</div>
                        <div className={`text-xs font-bold mt-0.5 ${inspectResult.features_extracted.is_round_amount ? 'text-rose-600' : 'text-emerald-600'}`}>
                          {inspectResult.features_extracted.is_round_amount ? 'YES (Flagged)' : 'NO (Itemized)'}
                        </div>
                      </div>
                      <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                        <div className="text-[10px] text-slate-500 uppercase">Num Digits</div>
                        <div className="text-xs font-bold text-slate-900 mt-0.5">
                          {inspectResult.features_extracted.num_digits}
                        </div>
                      </div>
                      <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                        <div className="text-[10px] text-slate-500 uppercase">Vendor Freq</div>
                        <div className="text-xs font-bold text-slate-900 mt-0.5">
                          {inspectResult.features_extracted.vendor_frequency}
                        </div>
                      </div>
                      <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                        <div className="text-[10px] text-slate-500 uppercase">Amount Z-Score</div>
                        <div className={`text-xs font-bold mt-0.5 ${Math.abs(inspectResult.features_extracted.amount_zscore) >= 2.0 ? 'text-amber-600' : 'text-slate-900'}`}>
                          {inspectResult.features_extracted.amount_zscore.toFixed(2)}σ
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Detected Key Risk Factors */}
                  <div>
                    <h4 className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
                      Key Risk Factors &amp; Empirical Anomalies
                    </h4>
                    {inspectResult.key_risk_factors.length > 0 ? (
                      <ul className="space-y-1.5 text-xs">
                        {inspectResult.key_risk_factors.map((factor: string, idx: number) => (
                          <li key={idx} className="p-2.5 rounded-lg bg-amber-50/80 border border-amber-200 text-amber-900 flex items-start gap-2">
                            <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                            <span>{factor}</span>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2">
                        <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                        <span>No empirical or statistical risk factors detected in this invoice.</span>
                      </div>
                    )}
                  </div>

                  {/* Recommendation Box */}
                  <div className="p-4 rounded-lg bg-slate-50 border border-slate-200 text-xs flex items-start gap-3">
                    <Info className="w-4 h-4 text-[#332b24] shrink-0 mt-0.5" />
                    <div>
                      <div className="font-bold text-slate-900">Audit Recommendation</div>
                      <div className="text-slate-600 mt-0.5">{inspectResult.recommendation}</div>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="bg-white p-12 rounded-xl border border-slate-200 shadow-xs text-center flex flex-col items-center justify-center min-h-[350px]">
                  <div className="w-14 h-14 rounded-full bg-slate-100 flex items-center justify-center text-slate-400 mb-3">
                    <Search className="w-7 h-7 text-[#332b24]" />
                  </div>
                  <h4 className="text-sm font-bold text-slate-900">Ready for Forensic Inspection</h4>
                  <p className="text-xs text-slate-500 max-w-md mt-1">
                    Select a quick test scenario on the left or enter specific invoice details to extract Dhanyaa ML features and calculate Random Forest probability.
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>
      ) : (
        /* EXECUTIVE OVERVIEW (ELVIS OPOKU POWER BI ARCHITECTURE) */
        <div className="space-y-6">
          {/* Top KPI Metric Cards */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
              <div className="flex items-center justify-between text-slate-500 text-xs font-medium">
                <span>Invoices Analyzed</span>
                <Layers className="w-4 h-4 text-[#332b24]" />
              </div>
              <div className="text-2xl font-extrabold text-slate-900 mt-2 font-mono">
                {data?.kpis?.total_invoices_analyzed?.toLocaleString() || 0}
              </div>
              <div className="text-[11px] text-emerald-600 font-semibold mt-1 flex items-center gap-1">
                <ShieldCheck className="w-3.5 h-3.5" /> Full Ledger Coverage
              </div>
            </div>

            <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
              <div className="flex items-center justify-between text-slate-500 text-xs font-medium">
                <span>Flagged Fraud Invoices</span>
                <AlertTriangle className="w-4 h-4 text-rose-600" />
              </div>
              <div className="text-2xl font-extrabold text-rose-600 mt-2 font-mono">
                {data?.kpis?.flagged_fraud_invoices?.toLocaleString() || 0}
              </div>
              <div className="text-[11px] text-rose-600 font-semibold mt-1">
                {data?.kpis?.fraud_rate_pct || 0}% Portfolio Risk Rate
              </div>
            </div>

            <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
              <div className="flex items-center justify-between text-slate-500 text-xs font-medium">
                <span>Total Tax at Risk (MWK)</span>
                <Building2 className="w-4 h-4 text-[#ff6b00]" />
              </div>
              <div className="text-2xl font-extrabold text-slate-900 mt-2 font-mono">
                MWK {(data?.kpis?.total_tax_at_risk_mwk / 1e6).toFixed(1)}M
              </div>
              <div className="text-[11px] text-slate-500 mt-1">
                MWK {data?.kpis?.total_tax_at_risk_mwk?.toLocaleString()}
              </div>
            </div>

            <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs">
              <div className="flex items-center justify-between text-slate-500 text-xs font-medium">
                <span>Highest Risk Channel</span>
                <CreditCard className="w-4 h-4 text-indigo-600" />
              </div>
              <div className="text-xl font-extrabold text-slate-900 mt-2 truncate">
                {data?.kpis?.highest_risk_channel || 'N/A'}
              </div>
              <div className="text-[11px] text-amber-600 font-semibold mt-1">
                Mobile &amp; Unverified Electronic Transfers
              </div>
            </div>
          </div>

          {/* Regional Heatmap Breakdown */}
          <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <MapPin className="w-4 h-4 text-[#ff6b00]" />
                  <span>Malawi Regional Fraud Exposure Heatmap</span>
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Regional concentration of tax-at-risk across key economic hubs.
                </p>
              </div>
              <span className="text-xs font-bold text-slate-400">3 Economic Zones</span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {regional.map((reg: any, idx: number) => (
                <div
                  key={idx}
                  className="p-4 rounded-xl border border-slate-200 bg-slate-50/70 hover:bg-slate-50 transition space-y-3"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-sm text-slate-900">{reg.region}</span>
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                        reg.risk_percentage > 20
                          ? 'bg-rose-100 text-rose-800'
                          : reg.risk_percentage > 15
                          ? 'bg-orange-100 text-orange-800'
                          : 'bg-amber-100 text-amber-800'
                      }`}
                    >
                      {reg.risk_percentage}% Risk Rate
                    </span>
                  </div>

                  <div className="space-y-1 font-mono text-xs">
                    <div className="flex justify-between text-slate-600">
                      <span>Total Volume:</span>
                      <span className="font-bold text-slate-900">{reg.invoices_count.toLocaleString()}</span>
                    </div>
                    <div className="flex justify-between text-slate-600">
                      <span>Flagged Invoices:</span>
                      <span className="font-bold text-rose-600">{reg.flagged_count.toLocaleString()}</span>
                    </div>
                    <div className="flex justify-between text-slate-600">
                      <span>Tax Exposure:</span>
                      <span className="font-bold text-slate-900">MWK {(reg.tax_at_risk_mwk / 1e6).toFixed(2)}M</span>
                    </div>
                  </div>

                  <div className="pt-2 border-t border-slate-200/60 text-[11px] text-slate-500">
                    <span className="font-semibold text-slate-700">Primary Pattern:</span>{' '}
                    <span>{reg.primary_fraud_pattern}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Seasonality Chart & Channel Breakdown */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Seasonality Chart */}
            <div className="lg:col-span-2 bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-4">
              <div>
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <Calendar className="w-4 h-4 text-[#332b24]" />
                  <span>Invoice Ingestion &amp; Fraud Trend Seasonality</span>
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Notice recurring spikes in March (Quarterly closing) and June (Malawi Fiscal Year-End closing).
                </p>
              </div>

              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={seasonality} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                    <XAxis dataKey="month" tick={{ fontSize: 11, fill: '#64748b' }} />
                    <YAxis tick={{ fontSize: 11, fill: '#64748b' }} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#1c1917', borderColor: '#332b24', borderRadius: '8px', color: '#fff' }}
                      formatter={(val: any) => [val, 'Invoices']}
                    />
                    <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '10px' }} />
                    <Bar dataKey="total_invoices" name="Total Invoices" fill="#cbd5e1" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="fraud_invoices" name="Flagged Fraud" fill="#dc2626" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Payment Channel Vulnerability */}
            <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-4">
              <div>
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <CreditCard className="w-4 h-4 text-[#ff6b00]" />
                  <span>Payment Channel Exposure</span>
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Settlement vulnerability by payment modality.
                </p>
              </div>

              <div className="space-y-3">
                {channels.map((ch: any, idx: number) => (
                  <div key={idx} className="p-3 rounded-lg border border-slate-200 text-xs space-y-1.5">
                    <div className="flex justify-between items-center font-bold text-slate-900">
                      <span>{ch.channel}</span>
                      <span className="font-mono text-rose-600">{ch.risk_rate}% Risk</span>
                    </div>
                    <div className="flex justify-between text-slate-500 text-[11px]">
                      <span>{ch.invoices.toLocaleString()} invoices</span>
                      <span>MWK {(ch.tax_exposure_mwk / 1e6).toFixed(1)}M at risk</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Composite Rule Performance Matrix */}
          <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-4">
            <div>
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <BarChart2 className="w-4 h-4 text-[#ff6b00]" />
                <span>Composite Rule Engine Performance Matrix (Opoku &amp; Dhanyaa Models)</span>
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Evaluates statutory rules, composite multi-signal combinations, and machine learning models.
              </p>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border border-slate-200 rounded-lg overflow-hidden">
                <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                  <tr>
                    <th className="py-2.5 px-4">Rule Identifier</th>
                    <th className="py-2.5 px-4">Fraud Test Name</th>
                    <th className="py-2.5 px-4">Methodology Origin</th>
                    <th className="py-2.5 px-4 text-center">Severity</th>
                    <th className="py-2.5 px-4 text-right">Triggers in Ledger</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 font-mono">
                  {rules.map((r: any, idx: number) => (
                    <tr key={idx} className="hover:bg-slate-50/70 transition">
                      <td className="py-3 px-4 font-bold text-slate-900">{r.rule_id}</td>
                      <td className="py-3 px-4 font-sans font-semibold text-slate-800">{r.name}</td>
                      <td className="py-3 px-4 font-sans text-xs text-slate-500">{r.origin}</td>
                      <td className="py-3 px-4 text-center font-sans">
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                            r.severity === 'Critical'
                              ? 'bg-rose-100 text-rose-800'
                              : r.severity === 'High'
                              ? 'bg-orange-100 text-orange-800'
                              : 'bg-amber-100 text-amber-800'
                          }`}
                        >
                          {r.severity}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-right font-bold text-slate-900">{r.count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
