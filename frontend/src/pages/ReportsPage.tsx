import React, { useState, useEffect } from 'react';
import { Download, FileBarChart, Shield, Calendar, Building, AlertTriangle } from 'lucide-react';
import { api } from '../services/api';

export const ReportsPage: React.FC = () => {
  const [summary, setSummary] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');

  useEffect(() => {
    loadReports();
  }, [startDate, endDate]);

  const loadReports = async () => {
    setLoading(true);
    try {
      const data = await api.getReportsSummary(startDate || undefined, endDate || undefined);
      setSummary(data);
    } catch (err) {
      console.error('Failed to load reports summary:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadCsv = () => {
    window.open(api.exportAlertsCsvUrl(), '_blank');
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">Institutional Fiscal Intelligence Reports</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Statistical exposure reports, revenue leak analysis, and formula-injection-safe CSV exports.
          </p>
        </div>

        <button
          onClick={handleDownloadCsv}
          className="flex items-center gap-2 px-4 py-2 bg-[#1c1917] hover:bg-[#262320] text-white rounded-lg text-xs font-bold transition shadow-xs cursor-pointer self-start md:self-auto"
        >
          <Download className="w-3.5 h-3.5 text-[#ff6b00]" />
          <span>Export Anomaly Ledger (CSV)</span>
        </button>
      </div>

      {/* Demonstration Notice */}
      <div className="p-4 bg-amber-50 rounded-xl border border-amber-200 text-xs text-amber-800 flex items-start gap-3">
        <Shield className="w-5 h-5 text-[#ff6b00] shrink-0 mt-0.5" />
        <div>
          <div className="font-bold text-slate-900">Prototype Demonstration Data Classification</div>
          <div className="mt-0.5 text-slate-600">
            This report is generated from synthetic demonstration data modeled on Malawi tax laws (Standard VAT 16.5%). 
            In compliance with the Malawi Data Protection Act, no real taxpayer records are present.
          </div>
        </div>
      </div>

      {/* Date Filters */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs flex flex-wrap items-center gap-4 text-xs">
        <div className="flex items-center gap-2">
          <Calendar className="w-4 h-4 text-slate-400" />
          <span className="font-semibold text-slate-700">Filter By Date Range:</span>
        </div>
        <div className="flex items-center gap-2">
          <label className="text-slate-500">From:</label>
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="p-1.5 border border-slate-300 rounded text-slate-800"
          />
        </div>
        <div className="flex items-center gap-2">
          <label className="text-slate-500">To:</label>
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="p-1.5 border border-slate-300 rounded text-slate-800"
          />
        </div>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Exposure by Risk Category */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-4">
          <div>
            <h3 className="text-sm font-bold text-slate-900">Fiscal Exposure by Severity Level</h3>
            <p className="text-xs text-slate-500">Cumulative value of flagged transactions</p>
          </div>

          <div className="space-y-3">
            {summary?.exposure_by_risk_level?.map((exp: any, idx: number) => (
              <div key={idx} className="p-3 bg-slate-50 rounded-lg border border-slate-200 flex items-center justify-between text-xs">
                <div>
                  <div className="font-bold text-slate-900">{exp.risk_level} Risk</div>
                  <div className="text-[11px] text-slate-500">{exp.count} flagged records</div>
                </div>
                <div className="text-right">
                  <div className="font-mono font-bold text-slate-900 text-sm">
                    MWK {exp.exposure_amount_mwk.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Top Flagged Taxpayers */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-4">
          <div>
            <h3 className="text-sm font-bold text-slate-900">Highest Risk Taxpayers</h3>
            <p className="text-xs text-slate-500">Top entities by anomalous volume and amount</p>
          </div>

          <div className="space-y-3">
            {summary?.top_flagged_taxpayers?.map((t: any, idx: number) => (
              <div key={idx} className="p-3 bg-slate-50 rounded-lg border border-slate-200 flex items-center justify-between text-xs">
                <div>
                  <div className="font-bold text-slate-900">{t.business_name}</div>
                  <div className="text-[10px] text-slate-400 font-mono">{t.business_reference}</div>
                </div>
                <div className="text-right">
                  <div className="font-bold text-rose-700">{t.alert_count} Alerts</div>
                  <div className="font-mono text-[11px] text-slate-600">
                    MWK {t.total_flagged_mwk.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
