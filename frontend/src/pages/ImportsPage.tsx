import React, { useState, useEffect } from 'react';
import {
  UploadCloud, CheckCircle2, AlertTriangle, FileSpreadsheet, RefreshCw,
  XCircle, Download, Sparkles, ShieldAlert, FileSearch, CheckSquare, BarChart3
} from 'lucide-react';
import { api } from '../services/api';
import { ImportBatch, ImportRowError } from '../types';

interface FileAnalysisReport {
  batch_id: string;
  filename: string;
  schema_detected: string;
  total_rows: number;
  accepted_rows: number;
  rejected_rows: number;
  unique_entities: number;
  total_volume_mwk: number;
  avg_amount_mwk: number;
  max_amount_mwk: number;
  date_min: string;
  date_max: string;
  flagged_transactions: number;
  total_alerts: number;
  high_critical_alerts: number;
  avg_risk_score: number;
  max_risk_score: number;
  risk_bands: Record<string, number>;
  severity_breakdown: Record<string, number>;
  channel_breakdown: Record<string, number>;
  top_rules: Array<{ rule: string; count: number }>;
  top_flagged: Array<{
    transaction_id: string;
    reference: string;
    entity: string;
    date: string;
    amount_mwk: number;
    channel: string;
    risk_pct: number;
    risk_band: string;
    rules: string[];
    reason: string;
  }>;
  risk_verdict: string;
  executive_summary: string;
  key_findings: string[];
  recommended_actions: string[];
  analyzed_at: string;
}

const fmtMwk = (v: number) =>
  `MWK ${Number(v || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export const ImportsPage: React.FC = () => {
  const [batches, setBatches] = useState<ImportBatch[]>([]);
  const [selectedBatch, setSelectedBatch] = useState<ImportBatch | null>(null);
  const [batchErrors, setBatchErrors] = useState<ImportRowError[]>([]);
  const [analysis, setAnalysis] = useState<FileAnalysisReport | null>(null);
  const [analysisLoading, setAnalysisLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [benchmarkLoading, setBenchmarkLoading] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [uploadResult, setUploadResult] = useState<any>(null);

  useEffect(() => {
    loadBatches();
  }, []);

  const loadBatches = async () => {
    setLoading(true);
    try {
      const data = await api.getImports();
      setBatches(data);
      if (data.length > 0 && !selectedBatch) {
        await loadBatchDetails(data[0]);
      }
    } catch (err) {
      console.error('Failed to load imports:', err);
    } finally {
      setLoading(false);
    }
  };

  const loadBatchDetails = async (batch: ImportBatch, forceRefresh = false) => {
    setSelectedBatch(batch);
    setAnalysisLoading(true);
    try {
      const [errors, report] = await Promise.all([
        api.getImportErrors(batch.id),
        api.getImportAnalysis(batch.id, forceRefresh).catch(() => null),
      ]);
      setBatchErrors(errors);
      setAnalysis(report);
    } catch (err) {
      console.error('Failed to load batch details:', err);
    } finally {
      setAnalysisLoading(false);
    }
  };

  const handleFileUpload = async (file: File) => {
    if (!file.name.toLowerCase().endsWith('.csv')) {
      alert('Please select a valid CSV file.');
      return;
    }
    setUploading(true);
    setUploadResult(null);
    try {
      const result = await api.uploadCsv(file);
      setUploadResult(result);
      const list = await api.getImports();
      setBatches(list);
      setSelectedBatch(result.batch);
      setBatchErrors(result.recent_errors || []);
      if (result.analysis) {
        setAnalysis(result.analysis);
      } else {
        await loadBatchDetails(result.batch);
      }
    } catch (err: any) {
      alert(err.message || 'CSV upload failed.');
    } finally {
      setUploading(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFileUpload(e.dataTransfer.files[0]);
    }
  };

  const handleRunUciBenchmark = async () => {
    setBenchmarkLoading(true);
    try {
      const blob = await api.getUciBenchmarkBlob();
      const file = new File([blob], 'uci_online_retail_ii_sample.csv', { type: 'text/csv' });
      await handleFileUpload(file);
    } catch (err: any) {
      alert(err.message || 'Failed to execute UCI benchmark.');
    } finally {
      setBenchmarkLoading(false);
    }
  };

  const handleDownloadUciSample = async () => {
    try {
      const blob = await api.getUciBenchmarkBlob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'uci_online_retail_ii_benchmark.csv';
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err: any) {
      alert(err.message || 'Failed to download sample.');
    }
  };

  const verdictStyle = (verdict?: string) => {
    const v = (verdict || '').toLowerCase();
    if (v.includes('high') || v.includes('critical')) return 'bg-rose-100 text-rose-800 border-rose-200';
    if (v.includes('elevated')) return 'bg-amber-100 text-amber-800 border-amber-200';
    if (v.includes('moderate')) return 'bg-blue-100 text-blue-800 border-blue-200';
    return 'bg-emerald-100 text-emerald-800 border-emerald-200';
  };

  const bandStyle = (band: string) => {
    const b = (band || '').toLowerCase();
    if (b === 'critical' || b === 'high') return 'bg-rose-100 text-rose-700';
    if (b === 'medium') return 'bg-amber-100 text-amber-700';
    return 'bg-emerald-100 text-emerald-700';
  };

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-xl font-bold text-slate-900 tracking-tight">
              File Ingestion &amp; Automated Forensic Analysis
            </h2>
            <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-teal-50 text-teal-700 border border-teal-200">
              Multi-Schema Auto-Detect
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Upload banking statements, invoice ledgers, or CSV datasets to validate, score with the 7-step hybrid engine, and generate a full forensic risk report.
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <button
            onClick={handleDownloadUciSample}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-semibold cursor-pointer border border-slate-200"
          >
            <Download className="w-3.5 h-3.5 text-slate-600" />
            <span>Download Sample CSV</span>
          </button>
          <button
            onClick={handleRunUciBenchmark}
            disabled={benchmarkLoading || uploading}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-[#1e293b] hover:bg-slate-800 text-white rounded-lg text-xs font-semibold cursor-pointer shadow-xs disabled:opacity-50"
          >
            <Sparkles className="w-3.5 h-3.5 text-orange-400" />
            <span>{benchmarkLoading ? 'Analyzing Benchmark...' : '1-Click Sample Analysis'}</span>
          </button>
          <button
            onClick={loadBatches}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-semibold cursor-pointer border border-slate-200"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Upload Dropzone & Schema Support */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white p-6 rounded-xl border border-slate-200 shadow-xs">
          <h3 className="text-sm font-bold text-slate-900 mb-2">Upload File for Forensic Analysis</h3>
          <div
            onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
            onDragLeave={() => setDragOver(false)}
            onDrop={handleDrop}
            className={`border-2 border-dashed rounded-xl p-8 text-center transition flex flex-col items-center justify-center cursor-pointer ${
              dragOver ? 'border-teal-600 bg-teal-50/40' : 'border-slate-300 hover:border-slate-400 bg-slate-50'
            }`}
            onClick={() => document.getElementById('csv-upload-input')?.click()}
          >
            <input
              id="csv-upload-input"
              type="file"
              accept=".csv"
              className="hidden"
              onChange={(e) => {
                if (e.target.files && e.target.files.length > 0) {
                  handleFileUpload(e.target.files[0]);
                  e.target.value = '';
                }
              }}
            />
            <div className="w-12 h-12 rounded-full bg-teal-50 border border-teal-200 flex items-center justify-center text-teal-700 mb-3">
              <UploadCloud className="w-6 h-6" />
            </div>
            <div className="font-bold text-sm text-slate-900">
              {uploading ? 'Ingesting, Scoring & Generating Forensic Analysis...' : 'Click to select a CSV file or drag and drop here'}
            </div>
            <div className="text-xs text-slate-500 mt-1">
              Supports Bank Statement CSVs, Standard Fiscal CSVs, and Retail Transaction Benchmarks up to 50MB
            </div>
          </div>

          {uploadResult && (
            <div className="mt-4 p-4 rounded-lg bg-emerald-50 border border-emerald-200 flex items-start gap-3">
              <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
              <div className="text-xs">
                <div className="font-bold text-emerald-900">
                  File Ingested &amp; Analyzed — {uploadResult.batch.original_filename}
                </div>
                <div className="text-emerald-700 mt-0.5">
                  Accepted <span className="font-bold">{uploadResult.batch.accepted_rows}</span> records,
                  quarantined <span className="font-bold">{uploadResult.batch.rejected_rows}</span> malformed rows.
                  Full forensic breakdown is shown below.
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Supported Schemas */}
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs text-xs space-y-2.5">
          <div className="font-bold text-sm text-slate-900 flex items-center gap-2">
            <FileSpreadsheet className="w-4 h-4 text-teal-700" />
            <span>Supported File Schemas</span>
          </div>
          <div className="bg-slate-50 p-2.5 rounded-lg border border-slate-200">
            <span className="font-bold text-slate-800 text-[11px] block mb-0.5">1. Standard Fiscal CSV</span>
            <div className="font-mono text-[10px] text-slate-600">
              business_reference, invoice_number, transaction_date, total_amount
            </div>
          </div>
          <div className="bg-teal-50/60 p-2.5 rounded-lg border border-teal-200">
            <span className="font-bold text-teal-900 text-[11px] block mb-0.5">2. Bank Statement / Transaction CSV</span>
            <div className="font-mono text-[10px] text-teal-800">
              date, reference, description/account, amount (or debit / credit)
            </div>
          </div>
          <div className="bg-indigo-50/50 p-2.5 rounded-lg border border-indigo-200">
            <span className="font-bold text-indigo-900 text-[11px] block mb-0.5">3. UCI Retail Benchmark CSV</span>
            <div className="font-mono text-[10px] text-indigo-700">
              Invoice, InvoiceDate, Quantity, Price, Customer ID
            </div>
          </div>
        </div>
      </div>

      {/* AUTOMATED FORENSIC FILE ANALYSIS REPORT */}
      {selectedBatch && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
          <div className="p-5 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-slate-50/70">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-lg bg-teal-700 text-white flex items-center justify-center shrink-0">
                <FileSearch className="w-5 h-5" />
              </div>
              <div>
                <div className="flex items-center gap-2 flex-wrap">
                  <h3 className="text-base font-bold text-slate-900">
                    Forensic File Analysis — {selectedBatch.original_filename}
                  </h3>
                  {analysis?.risk_verdict && (
                    <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${verdictStyle(analysis.risk_verdict)}`}>
                      {analysis.risk_verdict}
                    </span>
                  )}
                </div>
                <p className="text-xs text-slate-500 mt-0.5">
                  Schema: <span className="font-semibold text-slate-700">{analysis?.schema_detected || 'Auto-Detected'}</span>
                  {analysis?.date_min && analysis.date_min !== 'N/A' && (
                    <> · Period: <span className="font-semibold text-slate-700">{analysis.date_min} to {analysis.date_max}</span></>
                  )}
                  {analysis?.unique_entities !== undefined && (
                    <> · Entities: <span className="font-semibold text-slate-700">{analysis.unique_entities}</span></>
                  )}
                </p>
              </div>
            </div>

            <button
              onClick={() => loadBatchDetails(selectedBatch, true)}
              disabled={analysisLoading}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 rounded-lg text-xs font-semibold cursor-pointer disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${analysisLoading ? 'animate-spin' : ''}`} />
              <span>{analysisLoading ? 'Analyzing...' : 'Re-Analyze File'}</span>
            </button>
          </div>

          {analysisLoading && !analysis ? (
            <div className="p-10 text-center text-xs text-slate-500">
              Running hybrid risk breakdown and synthesizing forensic file report...
            </div>
          ) : analysis ? (
            <div className="p-5 space-y-5">
              {/* 4 File KPI Cards */}
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">Total File Volume</div>
                  <div className="text-lg font-extrabold text-slate-900 mt-1">{fmtMwk(analysis.total_volume_mwk)}</div>
                  <div className="text-[11px] text-slate-500 mt-0.5">
                    Avg {fmtMwk(analysis.avg_amount_mwk)} · Max {fmtMwk(analysis.max_amount_mwk)}
                  </div>
                </div>
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">Records Validated</div>
                  <div className="text-lg font-extrabold text-teal-700 mt-1">
                    {analysis.accepted_rows.toLocaleString()} <span className="text-xs font-medium text-slate-500">/ {analysis.total_rows.toLocaleString()}</span>
                  </div>
                  <div className="text-[11px] text-slate-500 mt-0.5">
                    {analysis.rejected_rows > 0 ? `${analysis.rejected_rows} quarantined row(s)` : '100% passed validation'}
                  </div>
                </div>
                <div className="p-4 rounded-xl bg-rose-50/60 border border-rose-200">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-rose-700">Flagged / Alerts</div>
                  <div className="text-lg font-extrabold text-rose-700 mt-1">
                    {analysis.flagged_transactions.toLocaleString()} <span className="text-xs font-medium text-rose-600">({analysis.total_alerts} alerts)</span>
                  </div>
                  <div className="text-[11px] text-rose-600 mt-0.5">
                    {analysis.high_critical_alerts} High / Critical severity
                  </div>
                </div>
                <div className="p-4 rounded-xl bg-amber-50/60 border border-amber-200">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-amber-800">Calibrated Risk Score</div>
                  <div className="text-lg font-extrabold text-amber-900 mt-1">
                    {(analysis.max_risk_score * 100).toFixed(1)}% <span className="text-xs font-medium text-amber-700">peak</span>
                  </div>
                  <div className="text-[11px] text-amber-700 mt-0.5">
                    Batch average: {(analysis.avg_risk_score * 100).toFixed(1)}%
                  </div>
                </div>
              </div>

              {/* Executive Forensic Summary */}
              <div className="p-4 rounded-xl bg-teal-50/50 border border-teal-200">
                <div className="text-xs font-bold uppercase tracking-wider text-teal-800 mb-1.5">
                  Executive Summary
                </div>
                <p className="text-sm text-slate-800 leading-relaxed">
                  {analysis.executive_summary}
                </p>
              </div>

              {/* Key Findings + Recommended Actions */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-700 mb-2.5">
                    <ShieldAlert className="w-4 h-4 text-rose-600" />
                    <span>Key Forensic Findings</span>
                  </div>
                  <ul className="space-y-2 text-xs text-slate-700">
                    {analysis.key_findings.map((f, idx) => (
                      <li key={idx} className="flex items-start gap-2">
                        <span className="w-5 h-5 rounded-full bg-slate-200 text-slate-700 font-bold text-[10px] flex items-center justify-center shrink-0 mt-0.5">
                          {idx + 1}
                        </span>
                        <span className="leading-snug">{f}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-700 mb-2.5">
                    <CheckSquare className="w-4 h-4 text-teal-700" />
                    <span>Recommended Analyst Actions</span>
                  </div>
                  <ul className="space-y-2 text-xs text-slate-700">
                    {analysis.recommended_actions.map((act, idx) => (
                      <li key={idx} className="flex items-start gap-2">
                        <CheckCircle2 className="w-4 h-4 text-teal-600 shrink-0 mt-0.5" />
                        <span className="leading-snug">{act}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              {/* Triggered Rules Breakdown */}
              {analysis.top_rules && analysis.top_rules.length > 0 && (
                <div>
                  <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-700 mb-2">
                    <BarChart3 className="w-4 h-4 text-slate-600" />
                    <span>Triggered Detection Rules in This File</span>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {analysis.top_rules.map((r) => (
                      <span
                        key={r.rule}
                        className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-slate-100 border border-slate-200 text-xs font-semibold text-slate-800"
                      >
                        <span>{r.rule}</span>
                        <span className="px-1.5 py-0.2 rounded-full bg-rose-100 text-rose-700 text-[10px] font-bold">
                          {r.count}
                        </span>
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Top Flagged Transactions Table */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <div className="text-xs font-bold uppercase tracking-wider text-slate-700">
                    Top Flagged Transactions in This File
                  </div>
                  <span className="text-[11px] text-slate-500">
                    Showing up to 10 highest-risk records
                  </span>
                </div>
                {analysis.top_flagged && analysis.top_flagged.length > 0 ? (
                  <div className="overflow-x-auto border border-slate-200 rounded-lg">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 uppercase tracking-wider font-semibold">
                        <tr>
                          <th className="py-2 px-3">Reference</th>
                          <th className="py-2 px-3">Account / Entity</th>
                          <th className="py-2 px-3">Date</th>
                          <th className="py-2 px-3">Amount (MWK)</th>
                          <th className="py-2 px-3">Risk</th>
                          <th className="py-2 px-3">Explanation</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {analysis.top_flagged.map((row) => (
                          <tr key={row.transaction_id} className="hover:bg-slate-50">
                            <td className="py-2.5 px-3 font-mono font-bold text-slate-900">{row.reference}</td>
                            <td className="py-2.5 px-3 text-slate-700">{row.entity}</td>
                            <td className="py-2.5 px-3 text-slate-500 whitespace-nowrap">{row.date}</td>
                            <td className="py-2.5 px-3 font-mono font-semibold text-slate-900 whitespace-nowrap">
                              {fmtMwk(row.amount_mwk)}
                            </td>
                            <td className="py-2.5 px-3 whitespace-nowrap">
                              <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${bandStyle(row.risk_band)}`}>
                                {row.risk_pct}% ({row.risk_band})
                              </span>
                            </td>
                            <td className="py-2.5 px-3 text-slate-600 max-w-md">{row.reason}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <div className="p-6 text-center text-xs text-slate-500 bg-slate-50 rounded-lg border border-slate-200">
                    No suspicious or high-risk transactions were flagged in this file.
                  </div>
                )}
              </div>
            </div>
          ) : null}
        </div>
      )}

      {/* Batch History & Quarantined Row Errors */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs">
          <h3 className="text-sm font-bold text-slate-900 mb-3">Uploaded Files History</h3>
          {loading ? (
            <div className="py-8 text-center text-xs text-slate-400">Loading batches...</div>
          ) : batches.length === 0 ? (
            <div className="py-8 text-center text-xs text-slate-400">No files uploaded yet.</div>
          ) : (
            <div className="space-y-2 max-h-[380px] overflow-y-auto">
              {batches.map((b) => (
                <div
                  key={b.id}
                  onClick={() => loadBatchDetails(b)}
                  className={`p-3 rounded-lg border text-xs cursor-pointer transition ${
                    selectedBatch?.id === b.id
                      ? 'border-teal-600 bg-teal-50/50'
                      : 'border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  <div className="flex items-center justify-between font-bold text-slate-900">
                    <span className="truncate max-w-[170px]">{b.original_filename}</span>
                    <span className={`px-2 py-0.5 rounded text-[10px] ${
                      b.processing_status === 'Completed' ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'
                    }`}>
                      {b.processing_status}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-500 mt-1 flex justify-between">
                    <span>Accepted: {b.accepted_rows} rows</span>
                    {b.rejected_rows > 0 && (
                      <span className="text-rose-600 font-semibold">{b.rejected_rows} rejected</span>
                    )}
                  </div>
                  <div className="text-[10px] text-slate-400 mt-1 font-mono truncate">
                    SHA-256: {b.file_checksum.substring(0, 16)}...
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-2 bg-white p-5 rounded-xl border border-slate-200 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4 text-amber-600" />
                <span>Quarantined Records &amp; Validation Errors</span>
              </h3>
              <p className="text-xs text-slate-500">
                Row-level discrepancies isolated for batch:{' '}
                <span className="font-semibold">{selectedBatch?.original_filename || 'None'}</span>
              </p>
            </div>
            <span className="px-2.5 py-1 bg-rose-100 text-rose-800 rounded text-xs font-bold">
              {batchErrors.length} quarantined
            </span>
          </div>

          {batchErrors.length === 0 ? (
            <div className="py-10 text-center text-xs text-slate-400 flex flex-col items-center gap-2">
              <CheckCircle2 className="w-8 h-8 text-emerald-500" />
              <span>No row-level errors quarantined for this file. All rows passed validation.</span>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 uppercase tracking-wider font-semibold">
                  <tr>
                    <th className="py-2 px-3">Row #</th>
                    <th className="py-2 px-3">Reference</th>
                    <th className="py-2 px-3">Error Type</th>
                    <th className="py-2 px-3">Diagnostic Message</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {batchErrors.map((err) => (
                    <tr key={err.id} className="hover:bg-slate-50">
                      <td className="py-2.5 px-3 font-mono font-bold text-slate-700">{err.row_number}</td>
                      <td className="py-2.5 px-3 font-semibold text-slate-900">{err.invoice_number || 'N/A'}</td>
                      <td className="py-2.5 px-3">
                        <span className="inline-flex items-center gap-1 text-rose-700 font-semibold bg-rose-50 px-2 py-0.5 rounded text-[10px]">
                          <XCircle className="w-3 h-3" />
                          {err.error_type}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 text-slate-600 max-w-xs">{err.error_message}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
