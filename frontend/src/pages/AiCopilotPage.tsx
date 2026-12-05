import React, { useState, useEffect } from 'react';
import {
  Sparkles, Bot, AlertTriangle, ShieldCheck, Send, RefreshCw, Cpu,
  CheckCircle2, FileText, CornerDownLeft, ArrowRight, User, Brain
} from 'lucide-react';
import { api } from '../services/api';
import { Transaction } from '../types';

export const AiCopilotPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'analyzer' | 'copilot'>('analyzer');
  const [aiEngineStatus, setAiEngineStatus] = useState<any>(null);
  const [loadingStatus, setLoadingStatus] = useState(false);
  const [selectedModel, setSelectedModel] = useState<string>('llama3.2:1b');
  const [pullingModel, setPullingModel] = useState(false);
  const [pullMessage, setPullMessage] = useState<string | null>(null);

  // Transaction Analysis State
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [selectedTxId, setSelectedTxId] = useState<string>('');
  const [analyzingTx, setAnalyzingTx] = useState(false);
  const [analysisResult, setAnalysisResult] = useState<any>(null);
  const [customNotes, setCustomNotes] = useState('');

  // Interactive Copilot Chat State
  const [messages, setMessages] = useState<Array<{ role: 'user' | 'assistant'; text: string; model?: string }>>([
    {
      role: 'assistant',
      text: 'Hello, I am FiscalGuard AI Copilot, running on your sovereign on-premise neural engine. I am specialized in the Malawi Taxation Act, statutory 16.5% standard VAT, Electronic Invoicing System (MRA EIS) compliance, and forensic fraud detection. How may I assist your investigation today?',
    },
  ]);
  const [chatInput, setChatInput] = useState('');
  const [chatting, setChatting] = useState(false);
  const [followups, setFollowups] = useState<string[]>([
    'How does statutory 16.5% VAT apply to standard vs zero-rated supplies in Malawi?',
    'Explain how invoice splitting is used to evade EFD monitoring',
    'Draft an audit inquiry letter regarding an arithmetic invoice mismatch',
  ]);

  const fetchAiEngineStatus = async () => {
    setLoadingStatus(true);
    try {
      const res = await api.getOllamaStatus();
      setAiEngineStatus(res);
      if (res.active_model) {
        setSelectedModel(res.active_model);
      } else if (res.models && res.models.length > 0) {
        setSelectedModel(res.models[0]);
      } else {
        setSelectedModel(res.default_model);
      }
    } catch (e: any) {
      setAiEngineStatus({
        status: 'Disconnected',
        message: e.message || 'Could not communicate with local AI service',
        models: [],
        is_ready: false,
      });
    } finally {
      setLoadingStatus(false);
    }
  };

  const fetchRecentTransactions = async () => {
    try {
      const res = await api.getTransactions({ limit: 15 });
      const txList = Array.isArray(res) ? res : (res as any)?.items || [];
      setTransactions(txList);
      if (txList.length > 0) {
        setSelectedTxId(txList[0].id);
      }
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    fetchAiEngineStatus();
    fetchRecentTransactions();
  }, []);

  const handlePullModel = async (modelName: string) => {
    setPullingModel(true);
    setPullMessage(`Initiating pull for model '${modelName}'...`);
    try {
      const res = await api.pullOllamaModel(modelName);
      setPullMessage(res.message);
      setTimeout(() => {
        fetchAiEngineStatus();
      }, 3000);
    } catch (e: any) {
      setPullMessage(`Error: ${e.message}`);
    } finally {
      setPullingModel(false);
    }
  };

  const handleRunAnalysis = async () => {
    setAnalyzingTx(true);
    try {
      const res = await api.analyzeTransactionWithOllama(
        selectedTxId || undefined,
        selectedModel || undefined,
        customNotes || undefined
      );
      setAnalysisResult(res);
    } catch (e: any) {
      console.error(e);
    } finally {
      setAnalyzingTx(false);
    }
  };

  const handleSendMessage = async (msgText?: string) => {
    const textToSend = msgText || chatInput;
    if (!textToSend.trim() || chatting) return;

    const newMessages = [...messages, { role: 'user' as const, text: textToSend }];
    setMessages(newMessages);
    setChatInput('');
    setChatting(true);

    try {
      const res = await api.copilotChat(
        textToSend,
        selectedTxId || undefined,
        selectedModel || undefined
      );
      setMessages([
        ...newMessages,
        {
          role: 'assistant' as const,
          text: res.reply,
          model: res.model_used,
        },
      ]);
      if (res.suggested_followups && res.suggested_followups.length > 0) {
        setFollowups(res.suggested_followups);
      }
    } catch (e: any) {
      setMessages([
        ...newMessages,
        {
          role: 'assistant' as const,
          text: `Error connecting to local AI engine: ${e.message || 'Inference timeout'}. Please verify that the neural inference service is running.`,
        },
      ]);
    } finally {
      setChatting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* 1. Header & Sovereign AI Runtime Status Banner */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-slate-200 pb-5">
        <div>
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-[#ff6b00] to-[#e05e00] flex items-center justify-center text-black shadow-xs">
              <Sparkles className="w-4 h-4" />
            </div>
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
              Fiscal Intelligence &amp; Forensic AI Copilot
            </h1>
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[#24160c] text-[#ff6b00] border border-[#ff6b00]/40">
              Sovereign Local Inference
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Harnessing on-premise local neural networks for semantic fraud reasoning, statutory 16.5% VAT compliance, and investigative case generation.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            onClick={fetchAiEngineStatus}
            disabled={loadingStatus}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50 shadow-xs transition cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loadingStatus ? 'animate-spin text-[#ff6b00]' : 'text-slate-500'}`} />
            <span>Check Engine Status</span>
          </button>
        </div>
      </div>

      {/* AI Infrastructure Status Card */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 items-center">
          <div>
            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">Service Status</div>
            <div className="flex items-center gap-2 mt-1">
              <span
                className={`w-2.5 h-2.5 rounded-full ${
                  aiEngineStatus?.status === 'Connected' ? 'bg-emerald-500 animate-pulse' : 'bg-rose-500'
                }`}
              ></span>
              <span className="font-bold text-slate-900 text-sm">
                {aiEngineStatus?.status === 'Connected' ? 'Neural Engine Online' : 'Neural Engine Offline'}
              </span>
            </div>
            <div className="text-[10px] text-slate-400 font-mono mt-0.5">
              Air-Gapped Local Inference (Port 11434)
            </div>
          </div>

          <div>
            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">Active ML / Neural Model</div>
            <div className="font-bold text-slate-900 text-sm mt-1 font-mono flex items-center gap-1.5">
              <Cpu className="w-3.5 h-3.5 text-[#ff6b00]" />
              <span>{selectedModel || 'None Selected'}</span>
            </div>
            <div className="text-[10px] text-slate-400 mt-0.5">
              {aiEngineStatus?.models?.length || 0} model(s) installed on device
            </div>
          </div>

          <div>
            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">Model Selector</div>
            <select
              value={selectedModel}
              onChange={(e) => setSelectedModel(e.target.value)}
              className="mt-1 block w-full px-2.5 py-1.5 text-xs font-mono border border-slate-300 rounded-lg focus:ring-2 focus:ring-[#ff6b00] bg-white"
            >
              {aiEngineStatus?.models?.length ? (
                aiEngineStatus.models.map((m: string) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))
              ) : (
                <option value="llama3.2:1b">llama3.2:1b (Recommended)</option>
              )}
            </select>
            <div className="text-[10px] text-slate-400 mt-0.5">Select active inference model</div>
          </div>

          <div>
            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">Quick Pull Models</div>
            <div className="flex flex-wrap gap-1.5 mt-1">
              {[
                { name: 'llama3.2:1b', label: 'Llama 3.2 1B (1.3GB)' },
                { name: 'qwen2.5:0.5b', label: 'Qwen 0.5B (398MB)' },
              ].map((m) => (
                <button
                  key={m.name}
                  type="button"
                  onClick={() => handlePullModel(m.name)}
                  disabled={pullingModel}
                  className="px-2 py-1 rounded-md text-[10px] font-semibold bg-slate-100 hover:bg-slate-200 text-slate-700 transition border border-slate-200"
                >
                  {m.label}
                </button>
              ))}
            </div>
            {pullMessage && (
              <div className="text-[10px] text-[#ff6b00] font-semibold mt-1 truncate">
                {pullMessage}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* 2. Primary Navigation Tabs */}
      <div className="border-b border-slate-200">
        <nav className="flex space-x-6 text-xs font-bold" aria-label="Tabs">
          <button
            onClick={() => setActiveTab('analyzer')}
            className={`pb-3 border-b-2 flex items-center gap-2 cursor-pointer transition ${
              activeTab === 'analyzer'
                ? 'border-[#ff6b00] text-[#ff6b00]'
                : 'border-transparent text-slate-500 hover:text-slate-700 hover:border-slate-300'
            }`}
          >
            <ShieldCheck className="w-4 h-4" />
            <span>Transaction Forensic Analyzer</span>
          </button>
          <button
            onClick={() => setActiveTab('copilot')}
            className={`pb-3 border-b-2 flex items-center gap-2 cursor-pointer transition ${
              activeTab === 'copilot'
                ? 'border-[#ff6b00] text-[#ff6b00]'
                : 'border-transparent text-slate-500 hover:text-slate-700 hover:border-slate-300'
            }`}
          >
            <Bot className="w-4 h-4" />
            <span>Interactive Fiscal Copilot</span>
          </button>
        </nav>
      </div>

      {/* WORKBENCH 1: AI ANOMALY & RISK ANALYZER */}
      {activeTab === 'analyzer' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 animate-fadeIn">
          {/* Left Column: Transaction Selection & Parameters */}
          <div className="lg:col-span-5 bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-4">
            <div>
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <Brain className="w-4 h-4 text-[#ff6b00]" />
                <span>Select Transaction for Forensic AI Analysis</span>
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Evaluates statutory 16.5% standard VAT, payment voucher settlement, arithmetic consistency, and supplier integrity.
              </p>
            </div>

            <div>
              <label className="block text-xs font-bold uppercase text-slate-700 mb-1">
                Database Transactions
              </label>
              <select
                value={selectedTxId}
                onChange={(e) => setSelectedTxId(e.target.value)}
                className="block w-full px-3 py-2 text-xs border border-slate-300 rounded-lg focus:ring-2 focus:ring-[#ff6b00] bg-white"
              >
                {transactions.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.invoice_number || 'No Inv'} &bull; {t.business_name || 'Vendor'} &bull; MWK{' '}
                    {(Number(t.total_amount) || 0).toLocaleString()}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold uppercase text-slate-700 mb-1">
                Investigator Case Notes / Context (Optional)
              </label>
              <textarea
                rows={3}
                value={customNotes}
                onChange={(e) => setCustomNotes(e.target.value)}
                placeholder="e.g. Supplier claimed urgent mobile money payment on holiday weekend; physical delivery note missing."
                className="block w-full px-3 py-2 text-xs border border-slate-300 rounded-lg focus:ring-2 focus:ring-[#ff6b00]"
              />
            </div>

            <button
              type="button"
              onClick={handleRunAnalysis}
              disabled={analyzingTx}
              className="w-full flex items-center justify-center gap-2 py-3 rounded-lg bg-[#ff6b00] hover:bg-[#ff7714] text-black font-bold font-bold text-xs shadow-md transition cursor-pointer disabled:opacity-50"
            >
              <Sparkles className={`w-4 h-4 ${analyzingTx ? 'animate-spin' : ''}`} />
              <span>{analyzingTx ? 'Executing Forensic Machine Learning...' : 'Run Forensic AI Analysis'}</span>
            </button>
          </div>

          {/* Right Column: AI Forensic Assessment Results */}
          <div className="lg:col-span-7">
            {analysisResult ? (
              <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-5 animate-fadeIn">
                <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="w-5 h-5 text-[#ff6b00]" />
                    <h4 className="text-sm font-bold text-slate-900">Forensic AI Assessment</h4>
                  </div>
                  <div className="flex items-center gap-2">
                    <span
                      className={`px-3 py-1 rounded-full text-xs font-extrabold ${
                        analysisResult.risk_level === 'CRITICAL'
                          ? 'bg-rose-100 text-rose-800'
                          : analysisResult.risk_level === 'HIGH'
                          ? 'bg-orange-100 text-orange-800'
                          : analysisResult.risk_level === 'MEDIUM'
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-emerald-100 text-emerald-800'
                      }`}
                    >
                      {analysisResult.risk_level} RISK &bull; {analysisResult.risk_score}/100
                    </span>
                  </div>
                </div>

                {/* Primary Concern Banner */}
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                  <div className="text-[11px] font-bold text-slate-500 uppercase">Primary Forensic Finding</div>
                  <div className="text-sm font-semibold text-slate-900">{analysisResult.primary_concern}</div>
                </div>

                {/* Evasion Indicators */}
                <div>
                  <div className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
                    Detected Evasion & Non-Compliance Indicators
                  </div>
                  <ul className="space-y-1.5 text-xs text-slate-700">
                    {analysisResult.evasion_indicators.map((ind: string, idx: number) => (
                      <li key={idx} className="flex items-start gap-2">
                        <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0 mt-0.5" />
                        <span>{ind}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                {/* Metric Summary Grid */}
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 font-mono">
                    <div className="text-slate-500 font-sans text-[11px]">Estimated Tax at Risk (MWK)</div>
                    <div className="text-base font-bold text-rose-600 mt-0.5">
                      MWK {analysisResult.tax_exposure_mwk.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                    </div>
                  </div>

                  <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200">
                    <div className="text-slate-500 text-[11px]">Statutory Legal Reference</div>
                    <div className="text-xs font-semibold text-slate-900 mt-0.5 truncate">
                      {analysisResult.statutory_reference}
                    </div>
                  </div>
                </div>

                {/* Recommended Investigator Action */}
                <div className="p-4 rounded-xl bg-[#24160c] border border-[#ff6b00]/40 space-y-1">
                  <div className="text-[11px] font-bold text-[#ff8c38] uppercase">Recommended Audit Action</div>
                  <div className="text-xs text-[#ff8c38] font-medium">{analysisResult.recommended_action}</div>
                </div>

                {/* Model Metadata Footer */}
                <div className="flex items-center justify-between pt-2 border-t border-slate-100 text-[11px] text-slate-400 font-mono">
                  <span>Inference Engine: {analysisResult.model_used}</span>
                  <span>Latency: {analysisResult.inference_time_ms} ms</span>
                </div>
              </div>
            ) : (
              <div className="bg-slate-50 rounded-xl border border-dashed border-slate-300 p-12 text-center text-slate-400 text-xs space-y-2">
                <Brain className="w-8 h-8 mx-auto text-slate-300" />
                <p>Select a transaction on the left and click &quot;Run Forensic AI Analysis&quot; to inspect it with local machine learning.</p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* WORKBENCH 2: INTERACTIVE FISCAL COPILOT CHAT */}
      {activeTab === 'copilot' && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-xs flex flex-col h-[650px] animate-fadeIn">
          {/* Chat Messages Scrollable Container */}
          <div className="flex-1 overflow-y-auto p-6 space-y-4">
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`flex gap-3 max-w-3xl ${m.role === 'user' ? 'ml-auto flex-row-reverse' : ''}`}
              >
                <div
                  className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 ${
                    m.role === 'user'
                      ? 'bg-slate-900 text-white'
                      : 'bg-gradient-to-br from-[#ff6b00] to-[#e05e00] text-black font-bold shadow-xs'
                  }`}
                >
                  {m.role === 'user' ? <User className="w-4 h-4" /> : <Sparkles className="w-4 h-4" />}
                </div>

                <div
                  className={`p-4 rounded-2xl text-xs sm:text-sm leading-relaxed shadow-xs ${
                    m.role === 'user'
                      ? 'bg-slate-900 text-white rounded-tr-none'
                      : 'bg-slate-50 text-slate-800 border border-slate-200 rounded-tl-none whitespace-pre-wrap'
                  }`}
                >
                  {m.text}
                  {m.model && (
                    <div className="text-[10px] text-slate-400 font-mono mt-2 pt-2 border-t border-slate-200/50">
                      Generated by {m.model}
                    </div>
                  )}
                </div>
              </div>
            ))}

            {chatting && (
              <div className="flex gap-3 max-w-3xl">
                <div className="w-8 h-8 rounded-full bg-[#ff6b00] text-black flex items-center justify-center shrink-0 animate-pulse">
                  <Sparkles className="w-4 h-4" />
                </div>
                <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200 text-xs text-slate-500 flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-[#ff6b00] animate-ping"></span>
                  <span>AI Copilot is reasoning...</span>
                </div>
              </div>
            )}
          </div>

          {/* Quick Followup Buttons */}
          <div className="px-6 py-2 border-t border-slate-100 flex flex-wrap gap-2">
            {followups.map((q, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => handleSendMessage(q)}
                disabled={chatting}
                className="px-2.5 py-1 rounded-full bg-slate-100 hover:bg-violet-50 hover:text-[#ff6b00] border border-slate-200 text-[11px] text-slate-600 transition cursor-pointer"
              >
                {q}
              </button>
            ))}
          </div>

          {/* Chat Input Bar */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSendMessage();
            }}
            className="p-4 border-t border-slate-200 flex items-center gap-3"
          >
            <input
              type="text"
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              placeholder="Ask FiscalGuard AI about Malawi tax statutes, fraud patterns, or invoice reconciliation..."
              className="flex-1 px-4 py-2.5 text-xs sm:text-sm border border-slate-300 rounded-xl focus:ring-2 focus:ring-[#ff6b00] outline-hidden"
            />
            <button
              type="submit"
              disabled={chatting || !chatInput.trim()}
              className="px-5 py-2.5 rounded-xl bg-[#ff6b00] hover:bg-[#ff7714] text-black font-bold text-xs font-bold transition shadow-sm cursor-pointer disabled:opacity-50 flex items-center gap-1.5"
            >
              <span>Send</span>
              <Send className="w-3.5 h-3.5" />
            </button>
          </form>
        </div>
      )}
    </div>
  );
};
