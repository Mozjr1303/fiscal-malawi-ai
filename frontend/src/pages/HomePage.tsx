import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Shield, Activity, Users, BarChart3, Brain, Bell,
  ArrowRight, CheckCircle2, Layers, Search, Lock,
  Cpu, Eye, FileCheck, ShieldCheck, Zap
} from 'lucide-react';
import { useAuth } from '../features/auth/AuthContext';

export const HomePage: React.FC = () => {
  const navigate = useNavigate();
  const { isAuthenticated, logout } = useAuth();

  const handleLaunchPortal = () => {
    if (isAuthenticated) {
      navigate('/dashboard');
    } else {
      navigate('/login');
    }
  };

  const coreModules = [
    { icon: Activity,   title: 'Real-Time Dashboard',       desc: 'Live KPIs, activity trends, and work queue at a glance' },
    { icon: Search,     title: 'Transaction Monitor',        desc: 'Browse, filter, and inspect every transaction in detail' },
    { icon: Shield,     title: 'Anomaly Detection',          desc: 'Isolation Forest unsupervised scoring with explanations' },
    { icon: Eye,        title: 'Behaviour Analytics',        desc: 'Customer spending profiles and deviation tracking' },
    { icon: BarChart3,  title: 'Risk Analytics',             desc: 'Risk breakdown by channel, type, and false-positive trends' },
    { icon: Brain,      title: 'AI Predictions',             desc: 'On-demand hybrid scoring: Rules + RF + IsoForest + Behaviour' },
    { icon: Users,      title: 'Customer & Account View',    desc: 'Pseudonymous customer profiles and masked account monitoring' },
    { icon: FileCheck,  title: 'Case Management',            desc: 'Investigation dossiers with full audit trail' },
    { icon: Cpu,        title: 'AI Model Governance',        desc: 'Model versions, held-out metrics, approval workflow' },
    { icon: Layers,     title: 'Configurable Rules',         desc: '12+ deterministic rules with admin toggle and governance log' },
    { icon: Bell,       title: 'Alert & Notifications',      desc: 'Delivery log with acknowledgement and escalation tracking' },
    { icon: Lock,       title: 'Audit & Compliance',         desc: 'Full audit logs, user management, and regulatory reports' },
  ];

  const pipelineSteps = [
    { step: '1', label: 'Receive',  detail: 'Ingest transaction from any channel' },
    { step: '2', label: 'Validate', detail: 'Check data integrity and format' },
    { step: '3', label: 'Enrich',   detail: 'Past-only customer feature engineering' },
    { step: '4', label: 'Score',    detail: 'Rules + Random Forest + Isolation Forest + Behaviour' },
    { step: '5', label: 'Combine',  detail: 'Calibrated weighted risk aggregation' },
    { step: '6', label: 'Explain',  detail: 'Generate human-readable risk factors' },
    { step: '7', label: 'Alert',    detail: 'Notify analysts and create case' },
  ];

  return (
    <div className="min-h-screen bg-[#f0f4f7] text-gray-800 font-sans">
      {/* ─── TOP NAVIGATION ─── */}
      <header className="sticky top-0 z-50 bg-white/95 backdrop-blur border-b border-gray-200 px-6 lg:px-16 h-16 flex items-center justify-between shadow-sm">
        <div
          onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
          className="flex items-center gap-2.5 cursor-pointer"
        >
          <div className="w-9 h-9 rounded-lg bg-[#0f766e] flex items-center justify-center shadow">
            <Shield className="w-5 h-5 text-white" />
          </div>
          <span className="text-xl font-bold tracking-tight text-gray-900">
            Fiscal<span className="text-[#0f766e]">Malawi</span>
          </span>
        </div>

        <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-gray-600">
          <a href="#features" className="hover:text-[#0f766e] transition-colors">Features</a>
          <a href="#pipeline" className="hover:text-[#0f766e] transition-colors">How It Works</a>
          <a href="#modules" className="hover:text-[#0f766e] transition-colors">Modules</a>

          <div className="flex items-center gap-2 ml-4">
            {isAuthenticated ? (
              <>
                <button
                  onClick={() => navigate('/dashboard')}
                  className="px-4 py-2 rounded-lg bg-[#0f766e] text-white text-sm font-semibold hover:bg-[#0d6b63] transition cursor-pointer"
                >
                  Dashboard
                </button>
                <button
                  onClick={logout}
                  className="px-3 py-2 rounded-lg bg-gray-100 hover:bg-gray-200 text-gray-700 text-sm font-medium transition cursor-pointer"
                >
                  Sign Out
                </button>
              </>
            ) : (
              <>
                <button
                  onClick={() => navigate('/login')}
                  className="px-4 py-2 rounded-lg bg-gray-100 hover:bg-gray-200 text-gray-700 text-sm font-semibold transition cursor-pointer"
                >
                  Sign In
                </button>
                <button
                  onClick={() => navigate('/login?mode=signup')}
                  className="px-4 py-2 rounded-lg bg-[#0f766e] text-white text-sm font-semibold hover:bg-[#0d6b63] transition cursor-pointer"
                >
                  Get Started
                </button>
              </>
            )}
          </div>
        </nav>
      </header>

      {/* ─── HERO SECTION ─── */}
      <section className="relative px-6 lg:px-20 py-20 lg:py-28 bg-gradient-to-br from-[#0f766e] via-[#115e59] to-[#134e4a] text-white overflow-hidden">
        <div className="absolute inset-0 opacity-10">
          <div className="absolute top-10 right-10 w-72 h-72 bg-white rounded-full blur-3xl" />
          <div className="absolute bottom-10 left-20 w-96 h-96 bg-teal-300 rounded-full blur-3xl" />
        </div>

        <div className="max-w-6xl mx-auto relative z-10">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-white/15 text-sm font-medium mb-6 backdrop-blur">
              <ShieldCheck className="w-4 h-4" />
              <span>AI-Powered Hybrid Banking Fraud Detection</span>
            </div>

            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight leading-[1.1] mb-6">
              Protect every
              <br />
              transaction with
              <br />
              <span className="text-teal-200">intelligent precision</span>
            </h1>

            <p className="text-lg sm:text-xl text-teal-100 max-w-2xl leading-relaxed mb-8">
              FISCAL MALAWI combines deterministic rules, Random Forest classification,
              Isolation Forest anomaly detection, and behavioural profiling into a single
              7-step hybrid detection pipeline — built for Malawian banking.
            </p>

            <div className="flex flex-wrap items-center gap-4">
              <button
                onClick={handleLaunchPortal}
                className="px-7 py-4 rounded-xl bg-white text-[#0f766e] font-bold text-base hover:bg-teal-50 transition shadow-lg flex items-center gap-2 cursor-pointer"
              >
                {isAuthenticated ? 'Open Dashboard' : 'Launch Portal'}
                <ArrowRight className="w-5 h-5" />
              </button>
              <a
                href="#pipeline"
                className="px-6 py-4 rounded-xl border-2 border-white/40 text-white font-semibold text-base hover:bg-white/10 transition flex items-center gap-2"
              >
                See How It Works
                <ArrowRight className="w-4 h-4" />
              </a>
            </div>
          </div>

          {/* Stats Row */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-6 mt-16 max-w-4xl">
            {[
              { value: '7-Step',    label: 'Hybrid Pipeline' },
              { value: '12+',      label: 'Detection Rules' },
              { value: '3 ML',     label: 'Model Ensemble' },
              { value: 'Real-Time', label: 'Alert Delivery' },
            ].map((stat, i) => (
              <div key={i} className="text-center bg-white/10 backdrop-blur rounded-xl p-5">
                <div className="text-2xl font-bold text-white">{stat.value}</div>
                <div className="text-sm text-teal-200 mt-1">{stat.label}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ─── KEY FEATURES ─── */}
      <section id="features" className="px-6 lg:px-20 py-20 bg-white">
        <div className="max-w-6xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-3xl sm:text-4xl font-bold text-gray-900 mb-3">
              Built for Fraud Detection Excellence
            </h2>
            <p className="text-gray-500 text-lg max-w-2xl mx-auto">
              Every component is designed to catch fraud while minimizing false positives
              through honest, chronological ML evaluation.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
            {[
              {
                icon: Brain,
                title: 'Hybrid AI Engine',
                desc: 'Combines rule-based detection with Random Forest, Isolation Forest, and behavioural profiling for comprehensive coverage.',
                color: 'bg-teal-50 text-[#0f766e]'
              },
              {
                icon: Zap,
                title: 'Chronological ML Pipeline',
                desc: '60/20/20 temporal train/validation/test split prevents data leakage. Honest held-out metrics you can defend.',
                color: 'bg-blue-50 text-blue-600'
              },
              {
                icon: ShieldCheck,
                title: 'Academic Integrity',
                desc: 'Synthetic data clearly labeled. Confusion matrix from held-out test set. Live rule precision from real analyst dispositions.',
                color: 'bg-amber-50 text-amber-600'
              },
            ].map((feature, i) => (
              <div key={i} className="bg-gray-50 rounded-2xl p-8 hover:shadow-lg transition-shadow border border-gray-100">
                <div className={`w-12 h-12 rounded-xl ${feature.color} flex items-center justify-center mb-5`}>
                  <feature.icon className="w-6 h-6" />
                </div>
                <h3 className="text-lg font-bold text-gray-900 mb-2">{feature.title}</h3>
                <p className="text-gray-500 text-sm leading-relaxed">{feature.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ─── 7-STEP PIPELINE ─── */}
      <section id="pipeline" className="px-6 lg:px-20 py-20 bg-[#f0f4f7]">
        <div className="max-w-6xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-3xl sm:text-4xl font-bold text-gray-900 mb-3">
              7-Step Hybrid Detection Pipeline
            </h2>
            <p className="text-gray-500 text-lg max-w-2xl mx-auto">
              Every transaction flows through a rigorous multi-stage pipeline combining
              deterministic rules with calibrated machine learning models.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-7 gap-4">
            {pipelineSteps.map((step, i) => (
              <div
                key={i}
                className="bg-white rounded-xl p-5 text-center border border-gray-200 hover:border-[#0f766e] hover:shadow-md transition-all relative"
              >
                <div className="w-10 h-10 rounded-full bg-[#0f766e] text-white font-bold text-lg flex items-center justify-center mx-auto mb-3">
                  {step.step}
                </div>
                <div className="font-bold text-gray-900 text-sm mb-1">{step.label}</div>
                <div className="text-xs text-gray-500 leading-snug">{step.detail}</div>
                {i < pipelineSteps.length - 1 && (
                  <div className="hidden lg:block absolute -right-3 top-1/2 -translate-y-1/2 text-gray-300 z-10">
                    <ArrowRight className="w-5 h-5" />
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ─── ALL MODULES ─── */}
      <section id="modules" className="px-6 lg:px-20 py-20 bg-white">
        <div className="max-w-6xl mx-auto">
          <div className="text-center mb-14">
            <h2 className="text-3xl sm:text-4xl font-bold text-gray-900 mb-3">
              15 Integrated Modules
            </h2>
            <p className="text-gray-500 text-lg max-w-2xl mx-auto">
              A complete fraud detection platform — from real-time dashboards to AI model governance,
              all accessible from a clean sidebar navigation.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {coreModules.map((mod, i) => (
              <div
                key={i}
                className="flex items-start gap-4 bg-gray-50 rounded-xl p-5 border border-gray-100 hover:border-[#0f766e]/30 hover:shadow-sm transition-all"
              >
                <div className="w-10 h-10 rounded-lg bg-[#0f766e]/10 text-[#0f766e] flex items-center justify-center shrink-0 mt-0.5">
                  <mod.icon className="w-5 h-5" />
                </div>
                <div>
                  <div className="font-semibold text-gray-900 text-sm">{mod.title}</div>
                  <div className="text-xs text-gray-500 mt-0.5 leading-snug">{mod.desc}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ─── CTA SECTION ─── */}
      <section className="px-6 lg:px-20 py-20 bg-gradient-to-br from-[#0f766e] to-[#134e4a] text-white">
        <div className="max-w-4xl mx-auto text-center">
          <h2 className="text-3xl sm:text-4xl font-bold mb-4">
            Ready to detect fraud with confidence?
          </h2>
          <p className="text-teal-100 text-lg mb-8 max-w-xl mx-auto">
            Sign in to explore the full platform — run simulated scenarios,
            inspect hybrid scoring, and review model metrics.
          </p>
          <div className="flex flex-wrap justify-center gap-4">
            <button
              onClick={handleLaunchPortal}
              className="px-8 py-4 rounded-xl bg-white text-[#0f766e] font-bold text-base hover:bg-teal-50 transition shadow-lg flex items-center gap-2 cursor-pointer"
            >
              {isAuthenticated ? 'Open Dashboard' : 'Get Started Free'}
              <ArrowRight className="w-5 h-5" />
            </button>
          </div>

          <div className="flex flex-wrap justify-center gap-6 mt-10 text-sm text-teal-200">
            {['Chronological ML Evaluation', 'Academic-Grade Metrics', 'MWK Currency Native', 'Open Source'].map((tag, i) => (
              <div key={i} className="flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-teal-300" />
                <span>{tag}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ─── FOOTER ─── */}
      <footer className="px-6 lg:px-20 py-10 bg-[#1e293b] text-gray-400 text-sm">
        <div className="max-w-6xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Shield className="w-5 h-5 text-[#0f766e]" />
            <span className="font-semibold text-white">FISCAL MALAWI</span>
            <span className="text-gray-500 ml-2">v2.0.0</span>
          </div>
          <div className="text-center text-xs text-gray-500">
            BSc Final Year Project — DMI-St. John the Baptist University, Lilongwe, Malawi
            <br />
            Benson Jabulani Mayenda · Reg No: 23311351004 · Guide: Mr. Stainslaus Phillimon
          </div>
          <div className="text-xs text-gray-500">
            © 2026 FISCAL MALAWI
          </div>
        </div>
      </footer>
    </div>
  );
};
