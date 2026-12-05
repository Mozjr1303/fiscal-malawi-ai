import React, { useEffect, useState } from 'react';
import { Users, CreditCard } from 'lucide-react';
import { api } from '../services/api';

export const CustomersPage: React.FC = () => {
  const [customers, setCustomers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.getFinguardCustomers()
      .then((r) => setCustomers(r.customers || []))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-2xs overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Users className="w-4 h-4 text-orange-500" />
              Pseudonymous Customer Profiles
            </h2>
            <p className="text-xs text-slate-500">Uses pseudonymous references (no real national IDs or full account numbers)</p>
          </div>
          <span className="text-xs font-mono font-bold text-slate-500">{customers.length} customers</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-slate-50 text-slate-500 uppercase text-[10px] border-b border-slate-200">
                <th className="py-3 px-4">Customer Ref</th>
                <th className="py-3 px-4">Profile Label</th>
                <th className="py-3 px-4">Linked Accounts</th>
                <th className="py-3 px-4">Channels</th>
                <th className="py-3 px-4">Privacy / Consent</th>
                <th className="py-3 px-4 text-right">Flagged / Total</th>
                <th className="py-3 px-4 text-right">Volume (MK)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr><td colSpan={7} className="py-8 text-center text-slate-400">Loading customers...</td></tr>
              ) : customers.length === 0 ? (
                <tr><td colSpan={7} className="py-8 text-center text-slate-400">No customers recorded yet.</td></tr>
              ) : (
                customers.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/70">
                    <td className="py-3 px-4 font-mono font-bold text-slate-800">{c.customer_ref}</td>
                    <td className="py-3 px-4 font-semibold">{c.display_label}</td>
                    <td className="py-3 px-4 font-mono text-slate-500">{(c.linked_accounts || []).join(', ')}</td>
                    <td className="py-3 px-4 uppercase text-[11px]">{(c.known_channels || []).join(', ')}</td>
                    <td className="py-3 px-4"><span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-100 text-emerald-700">{c.privacy_consent_status}</span></td>
                    <td className="py-3 px-4 text-right font-mono"><span className="text-rose-600 font-bold">{c.flagged_count}</span> / {c.transaction_count}</td>
                    <td className="py-3 px-4 text-right font-mono font-bold">MK {Number(c.total_volume_mwk).toLocaleString()}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export const AccountsPage: React.FC = () => {
  const [accounts, setAccounts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.getFinguardAccounts()
      .then((r) => setAccounts(r.accounts || []))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-2xs overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <CreditCard className="w-4 h-4 text-orange-500" />
              Account-Level Monitoring (Masked References)
            </h2>
            <p className="text-xs text-slate-500">Velocity checks, linked beneficiaries, and account risk history without exposing full account numbers</p>
          </div>
          <span className="text-xs font-mono font-bold text-slate-500">{accounts.length} accounts</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-slate-50 text-slate-500 uppercase text-[10px] border-b border-slate-200">
                <th className="py-3 px-4">Masked Account</th>
                <th className="py-3 px-4">Customer</th>
                <th className="py-3 px-4 text-right">24h Velocity</th>
                <th className="py-3 px-4 text-right">24h Volume (MK)</th>
                <th className="py-3 px-4">Linked Beneficiaries</th>
                <th className="py-3 px-4">Risk Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr><td colSpan={6} className="py-8 text-center text-slate-400">Loading accounts...</td></tr>
              ) : accounts.length === 0 ? (
                <tr><td colSpan={6} className="py-8 text-center text-slate-400">No monitored accounts yet.</td></tr>
              ) : (
                accounts.map((a) => (
                  <tr key={a.account_id} className="hover:bg-slate-50/70">
                    <td className="py-3 px-4 font-mono font-bold text-slate-900">{a.account_id}</td>
                    <td className="py-3 px-4">{a.customer_name}</td>
                    <td className="py-3 px-4 text-right font-mono">{a.velocity_24h_count} tx</td>
                    <td className="py-3 px-4 text-right font-mono">MK {Number(a.volume_24h_mwk).toLocaleString()}</td>
                    <td className="py-3 px-4 font-mono text-[11px] text-slate-500">{(a.linked_beneficiaries || []).join(', ') || '—'}</td>
                    <td className="py-3 px-4">
                      <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold ${
                        a.risk_status === 'Elevated' ? 'bg-rose-100 text-rose-700' : 'bg-emerald-100 text-emerald-700'
                      }`}>{a.risk_status} ({a.flagged_count})</span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
