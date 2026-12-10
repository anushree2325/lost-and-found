import React, { useEffect, useState } from 'react';
import { Bell, CheckCheck, Loader2, Sparkles } from 'lucide-react';
import { api } from '../api';
import { StatusBadge } from './StatusBadge';

export default function NotificationsView({ onNavigateMatches, onUnreadChange }) {
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadNotifications = async () => {
    setLoading(true);
    try {
      const res = await api.listNotifications();
      setNotifications(res.notifications || []);
      if (onUnreadChange) onUnreadChange(res.unread_count || 0);
    } catch {
      setNotifications([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadNotifications();
  }, []);

  const markOne = async (id) => {
    await api.markNotificationRead(id);
    await loadNotifications();
  };

  const markAll = async () => {
    await api.markAllNotificationsRead();
    await loadNotifications();
  };

  return (
    <div className="max-w-4xl mx-auto space-y-5">
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">In-App Notifications</h1>
          <p className="text-xs text-slate-500 mt-1">
            Real-time alerts from the Notification Agent for potential matches, verification status, and recoveries.
          </p>
        </div>
        <button
          type="button"
          onClick={markAll}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-blue-50 hover:bg-blue-100 text-blue-700 text-xs font-semibold cursor-pointer self-start sm:self-auto"
        >
          <CheckCheck className="w-4 h-4" />
          Mark All Read
        </button>
      </div>

      {loading ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 flex justify-center">
          <Loader2 className="w-6 h-6 text-blue-600 animate-spin" />
        </div>
      ) : notifications.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center">
          <Bell className="w-10 h-10 text-slate-300 mx-auto mb-2" />
          <p className="text-sm font-semibold text-slate-700">You&apos;re all caught up</p>
        </div>
      ) : (
        <div className="space-y-3">
          {notifications.map((n) => (
            <div
              key={n.id}
              className={`rounded-2xl border p-4 sm:p-5 transition ${
                n.read ? 'bg-white border-slate-200' : 'bg-blue-50/60 border-blue-200 shadow-xs'
              }`}
            >
              <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-2">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    {!n.read && <span className="w-2 h-2 rounded-full bg-blue-600" />}
                    <h3 className="text-sm font-bold text-slate-900">{n.title}</h3>
                    {n.verification_status && <StatusBadge status={n.verification_status} />}
                  </div>
                  <p className="text-xs text-slate-600 leading-relaxed">{n.message}</p>
                  <p className="text-[11px] text-slate-400">
                    {n.created_at ? new Date(n.created_at).toLocaleString() : ''}
                  </p>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {n.match_id && (
                    <button
                      type="button"
                      onClick={() => {
                        if (!n.read) markOne(n.id);
                        onNavigateMatches();
                      }}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold cursor-pointer"
                    >
                      <Sparkles className="w-3.5 h-3.5" />
                      Open Match
                    </button>
                  )}
                  {!n.read && (
                    <button
                      type="button"
                      onClick={() => markOne(n.id)}
                      className="px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-white text-xs font-semibold text-slate-600 cursor-pointer"
                    >
                      Mark Read
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
