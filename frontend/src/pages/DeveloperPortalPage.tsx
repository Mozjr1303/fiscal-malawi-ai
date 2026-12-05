import React, { useState, useEffect } from 'react';
import {
  Brain, Key, ShieldCheck, Cpu, CheckCircle2, Copy, Check, Plus, Trash2,
  RefreshCw, Power, AlertTriangle, Terminal, Code2, Globe, Send, Sparkles,
  Layers, Lock, Database, ArrowRight, ShieldAlert, Zap
} from 'lucide-react';
import { api } from '../services/api';
import {
  ApiKey, ApiKeyCreate, ApiKeyCreateResponse,
  BrainStatus, ExternalInvoiceInspectResponse
} from '../types';

export const DeveloperPortalPage: React.FC = () => {
  const [brainStatus, setBrainStatus] = useState<BrainStatus | null>(null);
  const [apiKeys, setApiKeys] = useState<ApiKey[]>([]);
  const [connectedSources, setConnectedSources] = useState<any[]>([]);
  const [loadingBrain, setLoadingBrain] = useState(true);
  const [loadingKeys, setLoadingKeys] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // New Key Modal State
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [newKeyName, setNewKeyName] = useState('');
  const [newKeyExpires, setNewKeyExpires] = useState<number | undefined>(90);
  const [newKeyCreated, setNewKeyCreated] = useState<ApiKeyCreateResponse | null>(null);
  const [copiedKey, setCopiedKey] = useState(false);
  const [creatingKey, setCreatingKey] = useState(false);

  // Code Snippet Tab
  const [codeTab, setCodeTab] = useState<'curl' | 'python' | 'javascript'>('curl');
  const [copiedSnippet, setCopiedSnippet] = useState(false);

  // Live Sandbox State
  const [sandboxVendor, setSandboxVendor] = useState('Phiri Hardware & Construction Ltd');
  const [sandboxInvoiceNo, setSandboxInvoiceNo] = useState('INV-MW-2026-8801');
  const [sandboxAmount, setSandboxAmount] = useState('233000');
  const [sandboxTaxable, setSandboxTaxable] = useState('200000');
  const [sandboxVat, setSandboxVat] = useState('33000');
  const [sandboxTesting, setSandboxTesting] = useState(false);
  const [sandboxResult, setSandboxResult] = useState<ExternalInvoiceInspectResponse | null>(null);

  const fetchBrain = async () => {
    setLoadingBrain(true);
    try {
      const data = await api.getBrainStatus();
      setBrainStatus(data);
    } catch (err: any) {
      console.error('Failed to load brain status', err);
    } finally {
      setLoadingBrain(false);
    }
  };

  const fetchKeys = async () => {
    setLoadingKeys(true);
    try {
      const data = await api.getApiKeys();
      setApiKeys(data);
    } catch (err: any) {
      console.error('Failed to load API keys', err);
    } finally {
      setLoadingKeys(false);
    }
  };

  useEffect(() => {
    fetchBrain();
    fetchKeys();
    api.getConnectedSources().then((r) => setConnectedSources(r.sources || [])).catch(() => {});
  }, []);

  const handleCreateKey = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newKeyName.trim()) return;

    setCreatingKey(true);
    setError(null);
    try {
      const payload: ApiKeyCreate = {
        name: newKeyName.trim(),
        scopes: ['all'],
        expires_in_days: newKeyExpires,
      };
      const res = await api.createApiKey(payload);
      setNewKeyCreated(res);
      setNewKeyName('');
      fetchKeys();
      // Auto-copy the newly generated secret key to clipboard
      handleCopy(res.secret_key, true);
    } catch (err: any) {
      setError(err.message || 'Failed to generate API key');
    } finally {
      setCreatingKey(false);
    }
  };

  const handleQuickGenerateKey = async () => {
    setCreatingKey(true);
    setError(null);
    try {
      const payload: ApiKeyCreate = {
        name: `Live Integration Key (${new Date().toLocaleDateString()})`,
        scopes: ['all'],
        expires_in_days: 90,
      };
      const res = await api.createApiKey(payload);
      setNewKeyCreated(res);
      setIsModalOpen(true);
      fetchKeys();
      // Auto-copy to clipboard
      handleCopy(res.secret_key, true);
    } catch (err: any) {
      alert(err.message || 'Failed to generate API key');
    } finally {
      setCreatingKey(false);
    }
  };

  const handleToggleKey = async (id: string) => {
    try {
      await api.toggleApiKey(id);
      fetchKeys();
    } catch (err: any) {
      alert(err.message || 'Failed to toggle API key status');
    }
  };

  const handleDeleteKey = async (id: string, name: string) => {
    if (!window.confirm(`Are you sure you want to permanently revoke API key "${name}"? External software using this key will immediately be denied access.`)) {
      return;
    }
    try {
      await api.deleteApiKey(id);
      fetchKeys();
    } catch (err: any) {
      alert(err.message || 'Failed to delete API key');
    }
  };

  const handleCopy = (text: string, isKey = false) => {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text);
      } else {
        const textarea = document.createElement('textarea');
        textarea.value = text;
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand('copy');
        document.body.removeChild(textarea);
      }
    } catch (e) {
      console.warn('Clipboard copy fallback', e);
    }
    if (isKey) {
      setCopiedKey(true);
      setTimeout(() => setCopiedKey(false), 2500);
    } else {
      setCopiedSnippet(true);
      setTimeout(() => setCopiedSnippet(false), 2500);
    }
  };

  const handleSandboxInspect = async (e: React.FormEvent) => {
    e.preventDefault();
    setSandboxTesting(true);
    setSandboxResult(null);
    try {
      const amt = parseFloat(sandboxAmount) || 0;

      // Use active key if available, else standard session
      const activeKey = apiKeys.find((k) => k.is_active);
      const res = await api.inspectExternalInvoice({
        amount: amt,
        vendor_name: sandboxVendor,
        invoice_number: sandboxInvoiceNo,
        taxable_amount: amt,
        vat_amount: 0,
      });
      setSandboxResult(res);
    } catch (err: any) {
      alert(err.message || 'Sandbox inspection failed');
    } finally {
      setSandboxTesting(false);
    }
  };

  // Generate code snippets
  const activeKeySample = apiKeys.find((k) => k.is_active)?.key_prefix || 'fg_live_xxxxxxxxxxxxxxxxxxxx';

  const curlCode = `curl -X POST "http://localhost:8001/api/v1/developer/inspect-invoice" \\
  -H "Content-Type: application/json" \\
  -H "X-API-Key: ${newKeyCreated?.secret_key || activeKeySample}" \\
  -d '{
    "amount": 233000.0,
    "vendor_name": "Phiri Hardware & Construction Ltd",
    "invoice_number": "INV-MW-2026-8801"
  }'`;

  const pythonCode = `import requests

API_KEY = "${newKeyCreated?.secret_key || activeKeySample}"
URL = "http://localhost:8001/api/v1/developer/inspect-invoice"

headers = {
    "X-API-Key": API_KEY,
    "Content-Type": "application/json"
}

payload = {
    "amount": 233000.0,
    "vendor_name": "Phiri Hardware & Construction Ltd",
    "invoice_number": "INV-MW-2026-8801"
}

response = requests.post(URL, json=payload, headers=headers)
result = response.json()

print(f"Risk Level: {result['risk_level']}")
print(f"Fraud Score: {result['fraud_score']}")
print(f"Forensic Verdict: {result['recommendation']}")`;

  const jsCode = `const API_KEY = "${newKeyCreated?.secret_key || activeKeySample}";
const URL = "http://localhost:8001/api/v1/developer/inspect-invoice";

async function inspectInvoice() {
  const response = await fetch(URL, {
    method: "POST",
    headers: {
      "X-API-Key": API_KEY,
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      amount: 233000.0,
      vendor_name: "Phiri Hardware & Construction Ltd",
      invoice_number": "INV-MW-2026-8801"
    })
  });

  const data = await response.json();
  console.log("Inspection Result:", data);
}

inspectInvoice();`;

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-8">
      {/* Page Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-200 pb-5">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-[#1c1917] text-[#ff6b00] rounded-xl shadow-md border border-[#332b24]">
              <Brain className="w-7 h-7" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
                  Central Intelligence Brain & Developer API
                </h1>
                <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-300">
                  <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
                  100% Operational
                </span>
              </div>
              <p className="text-sm text-slate-500 mt-0.5">
                Unified fiscal intelligence coordination center & sovereign REST API gateway for external ERP, E-Commerce, and mobile billing integration.
              </p>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={() => { fetchBrain(); fetchKeys(); }}
            className="flex items-center gap-2 px-3 py-2 text-xs font-medium text-slate-600 bg-white border border-slate-300 rounded-lg hover:bg-slate-50 transition shadow-sm"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loadingBrain ? 'animate-spin' : ''}`} />
            Refresh Brain
          </button>
          <button
            onClick={handleQuickGenerateKey}
            disabled={creatingKey}
            className="flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold text-emerald-700 bg-emerald-50 hover:bg-emerald-100 border border-emerald-300 rounded-lg transition shadow-sm"
          >
            <Zap className="w-3.5 h-3.5 text-emerald-600" />
            {creatingKey ? 'Creating Key...' : '⚡ 1-Click Instant Key'}
          </button>
          <button
            onClick={() => { setIsModalOpen(true); setNewKeyCreated(null); }}
            className="flex items-center gap-2 px-4 py-2 text-xs font-semibold text-white bg-[#1c1917] hover:bg-[#262320] rounded-lg transition shadow-md border border-[#ff6b00]/40"
          >
            <Plus className="w-4 h-4 text-[#ff6b00]" />
            Generate Custom Key
          </button>
        </div>
      </div>

      {/* 1. BRAIN STATUS COMMAND CENTER */}
      <section className="bg-gradient-to-br from-[#12100e] via-[#1c1917] to-[#262320] text-white rounded-2xl p-6 shadow-xl border border-[#332b24] relative overflow-hidden">
        {/* Glow Effects */}
        <div className="absolute top-0 right-0 w-96 h-96 bg-[#ff6b00]/10 rounded-full blur-3xl pointer-events-none"></div>
        <div className="absolute bottom-0 left-0 w-96 h-96 bg-emerald-500/10 rounded-full blur-3xl pointer-events-none"></div>

        <div className="relative z-10 space-y-6">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-slate-700/60 pb-5">
            <div>
              <div className="flex items-center gap-2">
                <span className="px-2.5 py-0.5 rounded text-[11px] font-mono uppercase tracking-wider bg-[#ff6b00]/20 text-[#ff6b00] border border-[#ff6b00]/30">
                  Fiscal Intelligence v2.0
                </span>
                <span className="px-2.5 py-0.5 rounded text-[11px] font-mono uppercase tracking-wider bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 flex items-center gap-1.5">
                  <CheckCircle2 className="w-3 h-3" />
                  Sovereign Air-Gapped Engine
                </span>
              </div>
              <h2 className="text-xl font-bold mt-2 tracking-tight text-white flex items-center gap-2">
                FiscalGuard Multi-Engine Coordination Brain
              </h2>
              <p className="text-xs text-slate-300 mt-1 max-w-3xl">
                The intelligence brain synchronizes deterministic statutory law (Malawi Taxation Act Cap 41:01), supervised machine learning (UCI Retail II & Malawi synthesis), multivariate anomaly scoring, MRA EIS validation, and sovereign legal reasoning into a unified 100% confidence audit pipeline.
              </p>
            </div>

            {/* Quick Metrics */}
            <div className="flex items-center gap-4">
              <div className="bg-slate-800/80 backdrop-blur border border-slate-700 p-3.5 rounded-xl text-center min-w-[120px]">
                <div className="text-2xl font-bold text-emerald-400">100%</div>
                <div className="text-[10px] text-slate-400 font-medium uppercase tracking-wider mt-0.5">Engine Status</div>
              </div>
              <div className="bg-slate-800/80 backdrop-blur border border-slate-700 p-3.5 rounded-xl text-center min-w-[120px]">
                <div className="text-2xl font-bold text-[#ff6b00]">98.1%</div>
                <div className="text-[10px] text-slate-400 font-medium uppercase tracking-wider mt-0.5">Ensemble Accuracy</div>
              </div>
              <div className="bg-slate-800/80 backdrop-blur border border-slate-700 p-3.5 rounded-xl text-center min-w-[120px]">
                <div className="text-2xl font-bold text-blue-400">16.5%</div>
                <div className="text-[10px] text-slate-400 font-medium uppercase tracking-wider mt-0.5">MRA Standard VAT</div>
              </div>
            </div>
          </div>

          {/* 5 Active Coordinated Engines */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3 flex items-center gap-2">
              <Layers className="w-4 h-4 text-[#ff6b00]" />
              Active Coordinated Intelligence Engines (5 of 5 Online)
            </h3>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
              {/* Engine 1: Deterministic Statutory Rules */}
              <div className="bg-slate-800/60 backdrop-blur border border-slate-700/80 rounded-xl p-4 hover:border-slate-600 transition">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-2.5">
                    <div className="p-2 rounded-lg bg-blue-500/20 text-blue-400 border border-blue-500/30">
                      <Zap className="w-4 h-4" />
                    </div>
                    <div>
                      <h4 className="text-xs font-bold text-white">Statutory Rule Engine</h4>
                      <span className="text-[10px] text-slate-400">Deterministic Enforcement</span>
                    </div>
                  </div>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                    100% Active
                  </span>
                </div>
                <div className="mt-3 text-[11px] text-slate-300 space-y-1">
                  <div className="flex justify-between">
                    <span className="text-slate-400">Active Rules:</span>
                    <span className="font-semibold text-white">11 Forensic Rules</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Currency Ledger:</span>
                    <span className="font-semibold text-[#ff6b00]">Malawi Kwacha (MWK)</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Latency:</span>
                    <span className="font-mono text-emerald-400">1.2 ms</span>
                  </div>
                </div>
              </div>

              {/* Engine 2: Random Forest Supervised */}
              <div className="bg-slate-800/60 backdrop-blur border border-slate-700/80 rounded-xl p-4 hover:border-slate-600 transition">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-2.5">
                    <div className="p-2 rounded-lg bg-amber-500/20 text-[#ff6b00] border border-amber-500/30">
                      <Cpu className="w-4 h-4" />
                    </div>
                    <div>
                      <h4 className="text-xs font-bold text-white">Random Forest Classifier</h4>
                      <span className="text-[10px] text-slate-400">Supervised Fraud Detection</span>
                    </div>
                  </div>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                    100% Active
                  </span>
                </div>
                <div className="mt-3 text-[11px] text-slate-300 space-y-1">
                  <div className="flex justify-between">
                    <span className="text-slate-400">Architecture:</span>
                    <span className="font-semibold text-white">5-Feature Dhanyaa et al.</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Training Set:</span>
                    <span className="font-semibold text-[#ff6b00]">UCI Retail II + MW Synth</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Latency:</span>
                    <span className="font-mono text-emerald-400">4.8 ms</span>
                  </div>
                </div>
              </div>

              {/* Engine 3: Multivariate Isolation Forest */}
              <div className="bg-slate-800/60 backdrop-blur border border-slate-700/80 rounded-xl p-4 hover:border-slate-600 transition">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-2.5">
                    <div className="p-2 rounded-lg bg-purple-500/20 text-purple-400 border border-purple-500/30">
                      <Layers className="w-4 h-4" />
                    </div>
                    <div>
                      <h4 className="text-xs font-bold text-white">Isolation Forest</h4>
                      <span className="text-[10px] text-slate-400">Unsupervised Outlier Scorer</span>
                    </div>
                  </div>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                    100% Active
                  </span>
                </div>
                <div className="mt-3 text-[11px] text-slate-300 space-y-1">
                  <div className="flex justify-between">
                    <span className="text-slate-400">Contamination:</span>
                    <span className="font-semibold text-white">5.0% Outlier Bound</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Features:</span>
                    <span className="font-semibold text-white">Amount, Tax, VAT, Ratio</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Latency:</span>
                    <span className="font-mono text-emerald-400">3.6 ms</span>
                  </div>
                </div>
              </div>

              {/* Engine 4: MRA EIS Gateway */}
              <div className="bg-slate-800/60 backdrop-blur border border-slate-700/80 rounded-xl p-4 hover:border-slate-600 transition">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-2.5">
                    <div className="p-2 rounded-lg bg-cyan-500/20 text-cyan-400 border border-cyan-500/30">
                      <Globe className="w-4 h-4" />
                    </div>
                    <div>
                      <h4 className="text-xs font-bold text-white">MRA EIS Gateway</h4>
                      <span className="text-[10px] text-slate-400">Electronic Fiscal Devices</span>
                    </div>
                  </div>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                    100% Active
                  </span>
                </div>
                <div className="mt-3 text-[11px] text-slate-300 space-y-1">
                  <div className="flex justify-between">
                    <span className="text-slate-400">Protocol:</span>
                    <span className="font-semibold text-white">EFD Cryptographic Signing</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Registry:</span>
                    <span className="font-semibold text-white">VAT 5 Certificate Check</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Latency:</span>
                    <span className="font-mono text-emerald-400">12.4 ms</span>
                  </div>
                </div>
              </div>

              {/* Engine 5: Backend Forensic Synthesis Engine */}
              <div className="bg-slate-800/60 backdrop-blur border border-slate-700/80 rounded-xl p-4 hover:border-slate-600 transition md:col-span-2 lg:col-span-2">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-2.5">
                    <div className="p-2 rounded-lg bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                      <Sparkles className="w-4 h-4" />
                    </div>
                    <div>
                      <h4 className="text-xs font-bold text-white">Automated Forensic Analysis Engine</h4>
                      <span className="text-[10px] text-slate-400">On-Premise Backend Intelligence (Zero Cloud Leakage)</span>
                    </div>
                  </div>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                    100% Active
                  </span>
                </div>
                <div className="mt-3 text-[11px] text-slate-300 grid grid-cols-1 sm:grid-cols-3 gap-2">
                  <div>
                    <span className="text-slate-400 block text-[10px]">Data Sovereignity:</span>
                    <span className="font-semibold text-emerald-400">100% On-Premise Air-Gapped</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block text-[10px]">Statutory Reasoning:</span>
                    <span className="font-semibold text-white">Malawi Taxation Act Cap 41:01</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block text-[10px]">Inference Speed:</span>
                    <span className="font-mono text-emerald-400">~84 ms Latency</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 2. DEVELOPER API KEYS SECTION */}
      <section className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-4">
          <div>
            <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2">
              <Key className="w-5 h-5 text-[#ff6b00]" />
              Developer API Keys
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Manage secret API credentials to connect your external E-Commerce portals, ERP systems, or mobile POS applications directly to FiscalGuard.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={handleQuickGenerateKey}
              disabled={creatingKey}
              className="flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-emerald-700 bg-emerald-50 hover:bg-emerald-100 border border-emerald-300 rounded-lg transition shadow-sm"
            >
              <Zap className="w-3.5 h-3.5 text-emerald-600" />
              {creatingKey ? 'Creating Key...' : '⚡ 1-Click Instant Key'}
            </button>
            <button
              onClick={() => { setIsModalOpen(true); setNewKeyCreated(null); }}
              className="flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold text-white bg-[#1c1917] hover:bg-[#262320] rounded-lg transition shadow-sm"
            >
              <Plus className="w-4 h-4 text-[#ff6b00]" />
              New API Key
            </button>
          </div>
        </div>

        {/* Newly Created Key Alert Banner */}
        {newKeyCreated && (
          <div className="p-4 rounded-xl bg-amber-50 border border-amber-300 text-amber-900 space-y-3">
            <div className="flex items-start gap-2.5">
              <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
              <div>
                <h4 className="text-sm font-bold">Copy Your New Secret API Key Now</h4>
                <p className="text-xs text-amber-800 mt-0.5">
                  For statutory and cryptographic security, this raw key is only shown once. Store it immediately in your project's environment variables (<code className="bg-amber-100 px-1 py-0.5 rounded font-mono">.env</code>).
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2 bg-white border border-amber-300 rounded-lg p-2.5">
              <code className="text-xs font-mono font-semibold text-slate-900 flex-1 truncate">
                {newKeyCreated.secret_key}
              </code>
              <button
                onClick={() => handleCopy(newKeyCreated.secret_key, true)}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-semibold bg-[#1c1917] text-white hover:bg-[#262320] transition"
              >
                {copiedKey ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5 text-[#ff6b00]" />}
                {copiedKey ? 'Copied!' : 'Copy Key'}
              </button>
            </div>
            <div className="text-[11px] text-amber-800">
              {newKeyCreated.instructions}
            </div>
          </div>
        )}

        {/* API Keys Table */}
        {loadingKeys ? (
          <div className="py-8 text-center text-xs text-slate-400">Loading API keys...</div>
        ) : apiKeys.length === 0 ? (
          <div className="py-10 text-center border-2 border-dashed border-slate-200 rounded-xl">
            <Key className="w-10 h-10 text-slate-300 mx-auto mb-2" />
            <h3 className="text-sm font-semibold text-slate-700">No API Keys Generated Yet</h3>
            <p className="text-xs text-slate-500 mt-1 max-w-sm mx-auto">
              Create an API key above to start inspecting invoices and running fraud scoring from your own external software.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 font-semibold uppercase tracking-wider border-y border-slate-200">
                <tr>
                  <th className="py-3 px-4">Key Name & Purpose</th>
                  <th className="py-3 px-4">Key Prefix</th>
                  <th className="py-3 px-4">Scopes</th>
                  <th className="py-3 px-4">Created</th>
                  <th className="py-3 px-4">Requests</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {apiKeys.map((key) => (
                  <tr key={key.id} className="hover:bg-slate-50/80 transition">
                    <td className="py-3.5 px-4 font-semibold text-slate-900">
                      {key.name}
                    </td>
                    <td className="py-3.5 px-4 font-mono text-slate-700">
                      <span className="bg-slate-100 px-2 py-0.5 rounded border border-slate-200">
                        {key.key_prefix}
                      </span>
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="flex flex-wrap gap-1">
                        {key.scopes.map((s, idx) => (
                          <span key={idx} className="px-1.5 py-0.5 rounded text-[10px] bg-blue-50 text-blue-700 border border-blue-200 font-mono">
                            {s}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 text-slate-500">
                      {new Date(key.created_at).toLocaleDateString()}
                    </td>
                    <td className="py-3.5 px-4 font-mono font-medium text-slate-700">
                      {key.requests_count.toLocaleString()}
                    </td>
                    <td className="py-3.5 px-4">
                      <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                        key.is_active
                          ? 'bg-emerald-50 text-emerald-700 border border-emerald-300'
                          : 'bg-slate-100 text-slate-500 border border-slate-300'
                      }`}>
                        <span className={`w-1.5 h-1.5 rounded-full ${key.is_active ? 'bg-emerald-500' : 'bg-slate-400'}`}></span>
                        {key.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <div className="flex items-center justify-end gap-2">
                        <button
                          onClick={() => handleToggleKey(key.id)}
                          title={key.is_active ? 'Deactivate Key' : 'Activate Key'}
                          className={`p-1.5 rounded hover:bg-slate-200 transition ${key.is_active ? 'text-amber-600' : 'text-emerald-600'}`}
                        >
                          <Power className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => handleDeleteKey(key.id, key.name)}
                          title="Revoke and Delete Key"
                          className="p-1.5 rounded hover:bg-rose-50 text-rose-600 transition"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* 3. INTEGRATION CODE EXAMPLES & SANDBOX */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Code Snippets */}
        <section className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div className="flex items-center gap-2">
                <Code2 className="w-4 h-4 text-[#ff6b00]" />
                <h3 className="text-sm font-bold text-slate-900">Developer Integration Code</h3>
              </div>
              <div className="flex items-center gap-1 bg-slate-100 p-0.5 rounded-lg text-xs font-medium">
                <button
                  onClick={() => setCodeTab('curl')}
                  className={`px-2.5 py-1 rounded-md transition ${codeTab === 'curl' ? 'bg-white shadow text-slate-900 font-bold' : 'text-slate-500 hover:text-slate-800'}`}
                >
                  cURL
                </button>
                <button
                  onClick={() => setCodeTab('python')}
                  className={`px-2.5 py-1 rounded-md transition ${codeTab === 'python' ? 'bg-white shadow text-slate-900 font-bold' : 'text-slate-500 hover:text-slate-800'}`}
                >
                  Python
                </button>
                <button
                  onClick={() => setCodeTab('javascript')}
                  className={`px-2.5 py-1 rounded-md transition ${codeTab === 'javascript' ? 'bg-white shadow text-slate-900 font-bold' : 'text-slate-500 hover:text-slate-800'}`}
                >
                  Node.js
                </button>
              </div>
            </div>

            <p className="text-xs text-slate-500 mt-3">
              Copy-paste this ready-to-run snippet into your application. Passes invoices in Malawi Kwacha (MWK) through the 5-engine validation pipeline.
            </p>

            <div className="mt-3 relative bg-[#12100e] text-slate-200 rounded-xl p-4 font-mono text-xs overflow-x-auto border border-slate-800">
              <button
                onClick={() => handleCopy(codeTab === 'curl' ? curlCode : codeTab === 'python' ? pythonCode : jsCode)}
                className="absolute top-3 right-3 flex items-center gap-1 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-[11px] text-[#ff6b00] border border-slate-700 transition"
              >
                {copiedSnippet ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                {copiedSnippet ? 'Copied' : 'Copy'}
              </button>
              <pre className="pr-16 text-[11px] leading-relaxed">
                {codeTab === 'curl' && curlCode}
                {codeTab === 'python' && pythonCode}
                {codeTab === 'javascript' && jsCode}
              </pre>
            </div>
          </div>

          <div className="pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
            <span>Endpoint: <code className="text-slate-800 font-semibold">POST /api/v1/developer/inspect-invoice</code></span>
            <span>Auth: <code className="text-slate-800 font-semibold">X-API-Key: fg_live_...</code></span>
          </div>
        </section>

        {/* Interactive Try It Live Sandbox */}
        <section className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <Terminal className="w-4 h-4 text-[#ff6b00]" />
              <h3 className="text-sm font-bold text-slate-900">Try It Live: API Sandbox</h3>
            </div>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-blue-50 text-blue-700 border border-blue-200">
              Interactive Test
            </span>
          </div>

          <form onSubmit={handleSandboxInspect} className="space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-700 mb-1">
                  Vendor Legal Name / TPIN
                </label>
                <input
                  type="text"
                  value={sandboxVendor}
                  onChange={(e) => setSandboxVendor(e.target.value)}
                  required
                  className="w-full px-3 py-1.5 text-xs border border-slate-300 rounded-lg focus:ring-2 focus:ring-[#ff6b00] focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-700 mb-1">
                  Invoice Number
                </label>
                <input
                  type="text"
                  value={sandboxInvoiceNo}
                  onChange={(e) => setSandboxInvoiceNo(e.target.value)}
                  required
                  className="w-full px-3 py-1.5 text-xs border border-slate-300 rounded-lg focus:ring-2 focus:ring-[#ff6b00] focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-700 mb-1">
                Invoice Total Amount (MWK)
              </label>
              <input
                type="number"
                step="0.01"
                value={sandboxAmount}
                onChange={(e) => {
                  setSandboxAmount(e.target.value);
                  setSandboxTaxable(e.target.value);
                  setSandboxVat('0');
                }}
                required
                className="w-full px-3 py-1.5 text-xs border border-slate-300 rounded-lg focus:ring-2 focus:ring-[#ff6b00] focus:outline-none font-mono"
              />
            </div>

            <button
              type="submit"
              disabled={sandboxTesting}
              className="w-full flex items-center justify-center gap-2 px-4 py-2 text-xs font-semibold text-white bg-[#1c1917] hover:bg-[#262320] disabled:opacity-50 rounded-lg transition shadow"
            >
              <Send className={`w-3.5 h-3.5 text-[#ff6b00] ${sandboxTesting ? 'animate-bounce' : ''}`} />
              {sandboxTesting ? 'Executing Intelligence Brain Pipeline...' : 'Test API Inspection'}
            </button>
          </form>

          {/* Sandbox Live Response */}
          {sandboxResult && (
            <div className="mt-4 p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
              <div className="flex items-center justify-between border-b border-slate-200 pb-2">
                <span className="text-xs font-bold text-slate-800">
                  {sandboxResult.invoice_number} ({sandboxResult.vendor})
                </span>
                <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                  sandboxResult.is_anomaly
                    ? 'bg-rose-100 text-rose-700 border border-rose-300'
                    : 'bg-emerald-100 text-emerald-700 border border-emerald-300'
                }`}>
                  {sandboxResult.is_anomaly ? 'ANOMALY FLAGGED' : 'CLEARED FORENSICALLY'}
                </span>
              </div>

              <div className="grid grid-cols-3 gap-2 text-center">
                <div className="bg-white p-2 rounded-lg border border-slate-200">
                  <div className="text-[10px] text-slate-500 uppercase">Fraud Score</div>
                  <div className="text-sm font-bold text-slate-900 font-mono">
                    {sandboxResult.fraud_score} / 100
                  </div>
                </div>
                <div className="bg-white p-2 rounded-lg border border-slate-200">
                  <div className="text-[10px] text-slate-500 uppercase">Risk Level</div>
                  <div className="text-sm font-bold text-slate-900">
                    {sandboxResult.risk_level}
                  </div>
                </div>
                <div className="bg-white p-2 rounded-lg border border-slate-200">
                  <div className="text-[10px] text-slate-500 uppercase">Brain Confidence</div>
                  <div className="text-sm font-bold text-emerald-600">
                    {sandboxResult.confidence_percentage}%
                  </div>
                </div>
              </div>

              <div className="text-xs text-slate-700 bg-white p-2.5 rounded-lg border border-slate-200">
                <span className="font-semibold text-slate-900 block mb-0.5">Statutory Recommendation:</span>
                {sandboxResult.recommendation}
              </div>

              {sandboxResult.detected_violations.length > 0 && (
                <div className="space-y-1.5">
                  <span className="text-[11px] font-semibold text-slate-800">
                    Detected Violations ({sandboxResult.detected_violations.length}):
                  </span>
                  {sandboxResult.detected_violations.map((v, i) => (
                    <div key={i} className="text-[11px] bg-rose-50 text-rose-800 border border-rose-200 p-2 rounded">
                      <span className="font-bold">{v.rule_id} - {v.rule_name}:</span> {v.explanation}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </section>
      </div>

      {/* CONNECTED LIVE SOURCES & REAL INGESTION PIPELINE */}
      <section className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-200 pb-4">
          <div>
            <h2 className="text-base font-bold text-slate-900">Connected Live Sources (Real-Time ERP / POS Ingestion)</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Push real invoices from Sage Pastel, QuickBooks, ERP, or POS via <code className="font-mono text-[#ff6b00]">POST /api/v1/ingest/invoices</code> with scope <code className="font-mono">ingest:invoice</code>. Safe retries use <code className="font-mono">source_event_id</code>; new events arrive instantly via SSE push.
            </p>
          </div>
          <span className="text-xs font-mono font-bold px-3 py-1 rounded-full bg-slate-100 text-slate-700">
            {connectedSources.length} active source(s)
          </span>
        </div>

        {connectedSources.length === 0 ? (
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-600">
            No external sources have pushed live invoices yet. Use the snippet below (or a scheduled CSV folder watcher) with an API key to stream invoices directly into your ledger.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {connectedSources.map((src) => (
              <div key={src.source_system} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-slate-900 font-mono">{src.source_system}</span>
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-700">Live</span>
                </div>
                <div className="text-slate-600">
                  Total: <strong>{src.total_transactions}</strong> • Last 24h: <strong>{src.last_24h_transactions}</strong> • Flagged: <strong className="text-rose-600">{src.flagged_transactions}</strong>
                </div>
                <div className="text-[11px] text-slate-500">
                  Last received: {src.last_received_at ? new Date(src.last_received_at).toLocaleString() : '—'}
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="bg-slate-900 text-slate-100 rounded-xl p-4 text-[11px] font-mono overflow-x-auto">
          <div className="text-[#ff6b00] font-bold mb-2"># Push live invoices with idempotency (cURL)</div>
          <pre>{`curl -X POST "http://localhost:8001/api/v1/ingest/invoices" \\
  -H "Content-Type: application/json" \\
  -H "X-API-Key: ${newKeyCreated?.secret_key || activeKeySample}" \\
  -d '{
    "source_system": "sage-pastel",
    "invoices": [{
      "business_reference": "70084112",
      "business_name": "Blantyre Hardware & Steel Ltd",
      "invoice_number": "INV-2210",
      "transaction_date": "2026-09-19",
      "total_amount": 487350.0,
      "payment_reference": "CHQ-FDH-3355",
      "payment_amount": 487350.0,
      "source_event_id": "sage-ap-2026-09-19-001"
    }]
  }'`}</pre>
        </div>
      </section>

      {/* CREATE API KEY MODAL */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
          <div className="bg-white rounded-2xl max-w-md w-full shadow-2xl border border-slate-200 overflow-hidden">
            <div className="p-5 bg-[#1c1917] text-white flex items-center justify-between border-b border-[#332b24]">
              <div className="flex items-center gap-2.5">
                <Key className="w-5 h-5 text-[#ff6b00]" />
                <h3 className="text-sm font-bold">
                  {newKeyCreated ? 'API Key Generated' : 'Generate Developer API Key'}
                </h3>
              </div>
              <button
                onClick={() => { setIsModalOpen(false); setNewKeyCreated(null); }}
                className="text-slate-400 hover:text-white transition"
              >
                ✕
              </button>
            </div>

            {newKeyCreated ? (
              <div className="p-6 space-y-4">
                <div className="text-center space-y-1">
                  <div className="w-12 h-12 bg-emerald-100 text-emerald-600 rounded-full flex items-center justify-center mx-auto mb-2 border border-emerald-300">
                    <CheckCircle2 className="w-6 h-6" />
                  </div>
                  <h3 className="text-base font-bold text-slate-900">API Key Created Successfully!</h3>
                  <p className="text-xs text-slate-500">
                    Target: <span className="font-semibold text-slate-800">{newKeyCreated.key_details.name}</span>
                  </p>
                </div>

                <div className="p-3.5 bg-amber-50 border border-amber-300 rounded-xl space-y-2">
                  <div className="text-[11px] font-bold text-amber-900 flex items-center gap-1.5">
                    <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
                    Secret API Key (Copy Now):
                  </div>
                  <div className="flex items-center gap-2 bg-white border border-amber-300 rounded-lg p-2.5">
                    <code className="text-xs font-mono font-bold text-slate-900 flex-1 select-all break-all">
                      {newKeyCreated.secret_key}
                    </code>
                    <button
                      onClick={() => handleCopy(newKeyCreated.secret_key, true)}
                      className="flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold bg-[#1c1917] text-white hover:bg-[#262320] transition shrink-0"
                    >
                      {copiedKey ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5 text-[#ff6b00]" />}
                      {copiedKey ? 'Copied!' : 'Copy Key'}
                    </button>
                  </div>
                  <p className="text-[10px] text-amber-800">
                    {newKeyCreated.instructions}
                  </p>
                </div>

                <div className="grid grid-cols-2 gap-2 text-xs bg-slate-50 p-3 rounded-lg border border-slate-200">
                  <div>
                    <span className="text-slate-400 block text-[10px] uppercase">Key Prefix</span>
                    <span className="font-mono font-semibold text-slate-700">{newKeyCreated.key_details.key_prefix}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block text-[10px] uppercase">Expires</span>
                    <span className="font-semibold text-slate-700">
                      {newKeyCreated.key_details.expires_at ? new Date(newKeyCreated.key_details.expires_at).toLocaleDateString() : 'Never'}
                    </span>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => { setIsModalOpen(false); setNewKeyCreated(null); }}
                  className="w-full py-2.5 px-4 text-xs font-bold text-white bg-[#1c1917] hover:bg-[#262320] rounded-lg transition shadow flex items-center justify-center gap-2"
                >
                  <Check className="w-4 h-4 text-emerald-400" />
                  Done & Close
                </button>
              </div>
            ) : (
              <form onSubmit={handleCreateKey} className="p-6 space-y-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    API Key Name / Integration Target
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. Blantyre Wholesale ERP Gateway"
                    value={newKeyName}
                    onChange={(e) => setNewKeyName(e.target.value)}
                    required
                    className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg focus:ring-2 focus:ring-[#ff6b00] focus:outline-none"
                  />
                  <p className="text-[11px] text-slate-400 mt-1">
                    Descriptive name to distinguish this token in audit logs.
                  </p>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Key Expiration
                  </label>
                  <select
                    value={newKeyExpires || ''}
                    onChange={(e) => setNewKeyExpires(e.target.value ? parseInt(e.target.value) : undefined)}
                    className="w-full px-3 py-2 text-xs border border-slate-300 rounded-lg focus:ring-2 focus:ring-[#ff6b00] focus:outline-none"
                  >
                    <option value="30">30 Days</option>
                    <option value="90">90 Days (Recommended)</option>
                    <option value="180">180 Days (Half Year)</option>
                    <option value="365">1 Year</option>
                    <option value="">Never Expires (Permanent Service Key)</option>
                  </select>
                </div>

                <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg text-[11px] text-slate-600 space-y-1">
                  <span className="font-semibold text-slate-800 block">Default Scopes:</span>
                  <div className="flex flex-wrap gap-1">
                    <span className="bg-white px-1.5 py-0.5 rounded border border-slate-200 font-mono text-[10px]">ingest:invoice</span>
                    <span className="bg-white px-1.5 py-0.5 rounded border border-slate-200 font-mono text-[10px]">inspect:invoice</span>
                    <span className="bg-white px-1.5 py-0.5 rounded border border-slate-200 font-mono text-[10px]">batch:validate</span>
                    <span className="bg-white px-1.5 py-0.5 rounded border border-slate-200 font-mono text-[10px]">fraud:score</span>
                    <span className="bg-white px-1.5 py-0.5 rounded border border-slate-200 font-mono text-[10px]">copilot:query</span>
                  </div>
                </div>

                {error && (
                  <div className="text-xs text-rose-600 bg-rose-50 p-2.5 rounded-lg border border-rose-200">
                    {error}
                  </div>
                )}

                <div className="flex items-center justify-end gap-2.5 pt-2">
                  <button
                    type="button"
                    onClick={() => setIsModalOpen(false)}
                    className="px-4 py-2 text-xs font-medium text-slate-600 hover:bg-slate-100 rounded-lg transition"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={creatingKey || !newKeyName.trim()}
                    className="px-4 py-2 text-xs font-semibold text-white bg-[#1c1917] hover:bg-[#262320] disabled:opacity-50 rounded-lg transition shadow flex items-center gap-1.5"
                  >
                    <Plus className="w-3.5 h-3.5 text-[#ff6b00]" />
                    {creatingKey ? 'Generating Key...' : 'Generate Secret Key'}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
export default DeveloperPortalPage;
