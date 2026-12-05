import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  FolderGit2, CheckCircle2, AlertCircle, Clock, Send,
  UserCheck, Shield, ChevronRight, FileText, ArrowUpRight, Download
} from 'lucide-react';
import { api } from '../services/api';
import { Investigation } from '../types';
import { useToast } from '../components/ToastContext';

export const InvestigationsPage: React.FC = () => {
  const { showToast } = useToast();
  const [searchParams] = useSearchParams();
  const caseIdParam = searchParams.get('id');

  const [cases, setCases] = useState<Investigation[]>([]);
  const [selectedCase, setSelectedCase] = useState<Investigation | null>(null);
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [newNote, setNewNote] = useState('');
  const [submittingNote, setSubmittingNote] = useState(false);
  const [findingsInput, setFindingsInput] = useState('');
  const [resolutionInput, setResolutionInput] = useState('');

  useEffect(() => {
    loadCases();
  }, [statusFilter]);

  const loadCases = async () => {
    setLoading(true);
    try {
      const data = await api.getInvestigations(statusFilter || undefined);
      setCases(data);
      if (caseIdParam) {
        const found = data.find((c) => c.id === caseIdParam);
        if (found) selectCase(found);
        else if (data.length > 0) selectCase(data[0]);
      } else if (data.length > 0 && !selectedCase) {
        selectCase(data[0]);
      }
    } catch (err) {
      console.error('Failed to load cases:', err);
    } finally {
      setLoading(false);
    }
  };

  const selectCase = (c: Investigation) => {
    setSelectedCase(c);
    setFindingsInput(c.findings || '');
    setResolutionInput(c.resolution || '');
  };

  const handleStatusChange = async (newStatus: string) => {
    if (!selectedCase) return;
    try {
      const updated = await api.updateInvestigation(selectedCase.id, {
        status: newStatus as any,
        findings: findingsInput,
        resolution: resolutionInput
      });
      setSelectedCase(updated);
      await loadCases();
      showToast(`Case ${updated.case_reference} transitioned to ${newStatus}.`, 'success');
    } catch (err: any) {
      showToast(err.message || 'Status transition failed.', 'error');
    }
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCase || !newNote.trim()) return;
    setSubmittingNote(true);
    try {
      await api.addInvestigationNote(selectedCase.id, newNote.trim());
      const refreshed = await api.getInvestigation(selectedCase.id);
      setSelectedCase(refreshed);
      setNewNote('');
      showToast('Investigation timeline note recorded.', 'success');
    } catch (err: any) {
      showToast(err.message || 'Failed to record investigation note.', 'error');
    } finally {
      setSubmittingNote(false);
    }
  };

  const handleSaveFindings = async () => {
    if (!selectedCase) return;
    try {
      const updated = await api.updateInvestigation(selectedCase.id, {
        findings: findingsInput,
        resolution: resolutionInput
      });
      setSelectedCase(updated);
      showToast('Case findings and resolution directives saved.', 'success');
    } catch (err: any) {
      showToast(err.message || 'Failed to save findings.', 'error');
    }
  };

  const handleExportDossier = () => {
    if (!selectedCase) return;
    const payload = {
      dossier_classification: 'MALAWI FISCALGUARD FORENSIC INVESTIGATION DOSSIER',
      exported_at: new Date().toISOString(),
      statutory_framework: 'Malawi Taxation Act (Cap 41:01) - 16.5% Standard VAT',
      case_details: selectedCase,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${selectedCase.case_reference}-forensic-dossier.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
    showToast(`Exported forensic dossier ${selectedCase.case_reference}.`, 'info');
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-900 tracking-tight">Investigation Case Management</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Institutional case dossiers, investigator assignments, evidence review, and audit documentation.
          </p>
        </div>

        {/* Status Filter */}
        <div className="flex items-center gap-2">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="py-1.5 px-3 text-xs border border-slate-300 rounded-lg text-slate-700 focus:ring-1 focus:ring-[#ff6b00] outline-hidden"
          >
            <option value="">All Case Statuses</option>
            <option value="New">New</option>
            <option value="Under Review">Under Review</option>
            <option value="Escalated">Escalated</option>
            <option value="Resolved">Resolved</option>
            <option value="Dismissed">Dismissed</option>
          </select>
        </div>
      </div>

      {/* Case Management Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Case List */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-3">
          <h3 className="text-sm font-bold text-slate-900">Active Cases ({cases.length})</h3>
          
          <div className="space-y-2 max-h-[600px] overflow-y-auto">
            {loading ? (
              <div className="py-12 text-center text-xs text-slate-400">Loading cases...</div>
            ) : cases.length === 0 ? (
              <div className="py-12 text-center text-xs text-slate-400">No cases match the selected status.</div>
            ) : (
              cases.map((c) => (
                <div
                  key={c.id}
                  onClick={() => selectCase(c)}
                  className={`p-3.5 rounded-xl border text-xs cursor-pointer transition ${
                    selectedCase?.id === c.id
                      ? 'border-[#ff6b00] bg-[#24160c]'
                      : 'border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-bold text-slate-900">{c.case_reference}</span>
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                        c.status === 'Resolved'
                          ? 'bg-emerald-100 text-emerald-800'
                          : c.status === 'Escalated'
                          ? 'bg-rose-100 text-rose-800'
                          : c.status === 'Under Review'
                          ? 'bg-blue-100 text-blue-800'
                          : 'bg-amber-100 text-amber-800'
                      }`}
                    >
                      {c.status}
                    </span>
                  </div>
                  <div className="font-semibold text-slate-800 mt-1">{c.business_name || 'Taxpayer'}</div>
                  <div className="text-[11px] text-slate-500 mt-0.5 truncate">{c.anomaly_type}</div>
                  <div className="mt-2 flex items-center justify-between text-[10px] text-slate-400">
                    <span>Priority: <strong className="text-slate-600">{c.priority}</strong></span>
                    <span>{new Date(c.updated_at).toLocaleDateString()}</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Right Column: Case Dossier Details */}
        <div className="lg:col-span-2 bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-6">
          {selectedCase ? (
            <>
              {/* Case Header */}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-200">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-lg font-bold text-slate-900 font-mono">
                      {selectedCase.case_reference}
                    </h3>
                    <span
                      className={`px-2.5 py-0.5 rounded-full text-xs font-bold ${
                        selectedCase.status === 'Resolved'
                          ? 'bg-emerald-100 text-emerald-800'
                          : selectedCase.status === 'Escalated'
                          ? 'bg-rose-100 text-rose-800'
                          : selectedCase.status === 'Under Review'
                          ? 'bg-blue-100 text-blue-800'
                          : 'bg-amber-100 text-amber-800'
                      }`}
                    >
                      {selectedCase.status}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    Taxpayer: <strong className="text-slate-800">{selectedCase.business_name}</strong> ({selectedCase.business_reference})
                  </div>
                </div>

                {/* Workflow Status Transition Action Buttons */}
                <div className="flex flex-wrap items-center gap-2">
                  {selectedCase.status !== 'Under Review' && (
                    <button
                      onClick={() => handleStatusChange('Under Review')}
                      className="px-3 py-1.5 bg-blue-50 text-blue-700 hover:bg-blue-100 border border-blue-200 rounded-lg text-xs font-bold cursor-pointer"
                    >
                      Set Under Review
                    </button>
                  )}
                  {selectedCase.status !== 'Escalated' && (
                    <button
                      onClick={() => handleStatusChange('Escalated')}
                      className="px-3 py-1.5 bg-rose-50 text-rose-700 hover:bg-rose-100 border border-rose-200 rounded-lg text-xs font-bold cursor-pointer"
                    >
                      Escalate Case
                    </button>
                  )}
                  {selectedCase.status !== 'Resolved' && (
                    <button
                      onClick={() => handleStatusChange('Resolved')}
                      className="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-xs font-bold cursor-pointer"
                    >
                      Resolve Case
                    </button>
                  )}
                  {selectedCase.status !== 'Dismissed' && (
                    <button
                      onClick={() => handleStatusChange('Dismissed')}
                      className="px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-bold cursor-pointer"
                    >
                      Dismiss
                    </button>
                  )}
                </div>
              </div>

              {/* Underlying Violation Profile */}
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 bg-slate-50 p-4 rounded-xl border border-slate-200 text-xs">
                <div>
                  <span className="text-slate-500">Invoice Number:</span>
                  <div className="font-mono font-bold text-slate-900">{selectedCase.invoice_number}</div>
                </div>
                <div>
                  <span className="text-slate-500">Invoice Total:</span>
                  <div className="font-mono font-bold text-slate-900">
                    MWK {selectedCase.total_amount?.toLocaleString(undefined, { minimumFractionDigits: 2 }) ?? '—'}
                  </div>
                </div>
                <div>
                  <span className="text-slate-500">Anomaly Classification:</span>
                  <div className="font-semibold text-rose-700">{selectedCase.anomaly_type}</div>
                </div>
                <div>
                  <span className="text-slate-500">Assigned Reviewer:</span>
                  <div className="font-semibold text-slate-900">{selectedCase.assignee_name || 'Kondwani Mwale'}</div>
                </div>
              </div>

              {/* Investigator Findings & Resolution Notes */}
              <div className="space-y-4">
                <div>
                  <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
                    Documented Findings
                  </label>
                  <textarea
                    rows={3}
                    value={findingsInput}
                    onChange={(e) => setFindingsInput(e.target.value)}
                    placeholder="Enter formal findings, statutory reference, and observed taxpayer behavior..."
                    className="w-full p-3 text-xs border border-slate-300 rounded-lg focus:ring-1 focus:ring-[#ff6b00] outline-hidden text-slate-900"
                  />
                </div>

                <div>
                  <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
                    Resolution Reason & Corrective Directives
                  </label>
                  <textarea
                    rows={2}
                    value={resolutionInput}
                    onChange={(e) => setResolutionInput(e.target.value)}
                    placeholder="Document resolution outcome (e.g. penalty assessed, assessment amended, false positive)..."
                    className="w-full p-3 text-xs border border-slate-300 rounded-lg focus:ring-1 focus:ring-[#ff6b00] outline-hidden text-slate-900"
                  />
                </div>

                <div className="flex justify-between items-center">
                  <button
                    type="button"
                    onClick={handleExportDossier}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-bold cursor-pointer"
                  >
                    <Download className="w-3.5 h-3.5 text-[#ff6b00]" />
                    <span>Export Forensic Dossier (JSON)</span>
                  </button>
                  <button
                    onClick={handleSaveFindings}
                    className="px-4 py-2 bg-[#ff6b00] hover:bg-[#ff7714] text-black rounded-lg text-xs font-bold cursor-pointer shadow-sm"
                  >
                    Save Findings &amp; Resolution
                  </button>
                </div>
              </div>

              {/* Case Notes & Audit Timeline */}
              <div className="pt-4 border-t border-slate-200 space-y-4">
                <h4 className="text-sm font-bold text-slate-900">
                  Case Notes & Evidence Timeline ({selectedCase.notes.length})
                </h4>

                {/* Add Note Form */}
                <form onSubmit={handleAddNote} className="flex gap-2">
                  <input
                    type="text"
                    value={newNote}
                    onChange={(e) => setNewNote(e.target.value)}
                    placeholder="Add an investigation note, bank trace update, or interview record..."
                    className="flex-1 p-2.5 text-xs border border-slate-300 rounded-lg focus:ring-1 focus:ring-[#ff6b00] outline-hidden"
                  />
                  <button
                    type="submit"
                    disabled={submittingNote || !newNote.trim()}
                    className="px-4 py-2.5 bg-[#ff6b00] hover:bg-[#ff7714] text-slate-950 font-bold rounded-lg text-xs flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                  >
                    <Send className="w-3.5 h-3.5" />
                    <span>Post Note</span>
                  </button>
                </form>

                {/* Notes List */}
                <div className="space-y-2.5">
                  {selectedCase.notes.length === 0 ? (
                    <div className="text-xs text-slate-400 py-4 text-center">
                      No notes recorded on this case yet.
                    </div>
                  ) : (
                    selectedCase.notes.map((n) => (
                      <div key={n.id} className="p-3 bg-slate-50 rounded-lg border border-slate-200 text-xs">
                        <div className="flex items-center justify-between text-slate-500 mb-1">
                          <span className="font-bold text-slate-800">{n.author_name}</span>
                          <span className="text-[10px]">{new Date(n.created_at).toLocaleString()}</span>
                        </div>
                        <p className="text-slate-700">{n.note}</p>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </>
          ) : (
            <div className="py-24 text-center text-slate-400 text-xs">
              Select an investigation case from the left to inspect dossier details.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
