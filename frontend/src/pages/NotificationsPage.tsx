import React, { useEffect, useState } from 'react';
import { Bell, CheckCircle2 } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../features/auth/AuthContext';
import { useToast } from '../components/ToastContext';

export const NotificationsPage: React.FC = () => {
  const { user } = useAuth();
  const { showToast } = useToast();
  const isAuditor = user?.role === 'Auditor';
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    api.getFinguardNotifications()
      .then((r) => setItems(r.notifications || []))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    const onLive = () => load();
    window.addEventListener('fiscalguard:live-transaction', onLive);
    return () => window.removeEventListener('fiscalguard:live-transaction', onLive);
  }, []);

  const handleAck = async (id: string) => {
    try {
      await api.acknowledgeFinguardNotification(id);
      showToast('Alert notification acknowledged (audit-logged).', 'success');
      load();
    } catch (err: any) {
      showToast(err.message || 'Acknowledgement failed', 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-2xs overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Bell className="w-4 h-4 text-orange-500" />
              Alert Delivery &amp; Acknowledgement Log
            </h2>
            <p className="text-xs text-slate-500">Role-targeted high-priority alert delivery via SSE with human acknowledgement tracking</p>
          </div>
          <span className="text-xs font-mono font-bold text-slate-500">{items.length} notifications</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-slate-50 text-slate-500 uppercase text-[10px] border-b border-slate-200">
                <th className="py-3 px-4">Target Role</th>
                <th className="py-3 px-4">Channel</th>
                <th className="py-3 px-4">Alert Summary</th>
                <th className="py-3 px-4">Risk Band</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr><td colSpan={6} className="py-8 text-center text-slate-400">Loading notifications...</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={6} className="py-8 text-center text-slate-400">No alert deliveries logged yet.</td></tr>
              ) : (
                items.map((n) => (
                  <tr key={n.id} className="hover:bg-slate-50/70">
                    <td className="py-3 px-4 font-semibold">{n.target_role}</td>
                    <td className="py-3 px-4 font-mono text-slate-500">{n.channel}</td>
                    <td className="py-3 px-4">
                      <div className="font-bold text-slate-900">{n.title}</div>
                      <div className="text-[11px] text-slate-500">{n.message}</div>
                    </td>
                    <td className="py-3 px-4">
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-orange-100 text-orange-700">{n.risk_band}</span>
                    </td>
                    <td className="py-3 px-4">
                      {n.delivery_status === 'Acknowledged' ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-700">
                          <CheckCircle2 className="w-3 h-3" /> Acknowledged ({n.acknowledged_by})
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-700">Delivered</span>
                      )}
                    </td>
                    <td className="py-3 px-4 text-right">
                      {!isAuditor && n.delivery_status !== 'Acknowledged' && (
                        <button
                          onClick={() => handleAck(n.id)}
                          className="px-3 py-1 rounded-lg bg-orange-500 hover:bg-orange-600 text-white font-bold text-[11px] cursor-pointer"
                        >
                          Acknowledge
                        </button>
                      )}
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
