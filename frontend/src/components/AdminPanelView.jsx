import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Loader2,
  ShieldAlert,
  Trash2,
  Users,
  XCircle,
} from 'lucide-react';
import { api } from '../api';
import { ConfidencePill, StatusBadge, TypeBadge } from './StatusBadge';

export default function AdminPanelView({ onRefreshDashboard }) {
  const [tab, setTab] = useState('matches');
  const [data, setData] = useState({ reports: [], matches: [], users: [] });
  const [loading, setLoading] = useState(true);
  const [notesByMatch, setNotesByMatch] = useState({});
  const [busyId, setBusyId] = useState('');
  const [banner, setBanner] = useState('');

  const loadAdmin = async () => {
    setLoading(true);
    try {
      const res = await api.adminOverview();
      setData(res);
    } catch (err) {
      setBanner(err.message || 'Unable to load admin overview.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAdmin();
  }, []);

  const resolveMatch = async (matchId, action) => {
    setBusyId(matchId);
    setBanner('');
    try {
      await api.adminResolveMatch(matchId, action, notesByMatch[matchId] || '');
      setBanner(`Match ${matchId} updated (${action.replace(/_/g, ' ')}).`);
      await loadAdmin();
      if (onRefreshDashboard) onRefreshDashboard();
    } catch (err) {
      setBanner(err.message || 'Action failed.');
    } finally {
      setBusyId('');
    }
  };

  const changeReportStatus = async (reportId, status) => {
    setBusyId(reportId);
    try {
      await api.adminUpdateReportStatus(reportId, status);
      await loadAdmin();
      if (onRefreshDashboard) onRefreshDashboard();
    } catch (err) {
      setBanner(err.message || 'Could not update report.');
    } finally {
      setBusyId('');
    }
  };

  const deleteReport = async (reportId) => {
    setBusyId(reportId);
    try {
      await api.adminDeleteReport(reportId);
      setBanner(`Deleted report ${reportId}.`);
      await loadAdmin();
      if (onRefreshDashboard) onRefreshDashboard();
    } catch (err) {
      setBanner(err.message || 'Delete failed.');
    } finally {
      setBusyId('');
    }
  };

  const toggleUserRole = async (u) => {
    setBusyId(u.uid);
    try {
      await api.adminUpdateUser(u.uid, { role: u.role === 'admin' ? 'student' : 'admin' });
      await loadAdmin();
    } catch (err) {
      setBanner(err.message || 'Role update failed.');
    } finally {
      setBusyId('');
    }
  };

  const toggleUserActive = async (u) => {
    setBusyId(u.uid);
    try {
      await api.adminUpdateUser(u.uid, { active: !u.active });
      await loadAdmin();
    } catch (err) {
      setBanner(err.message || 'Status update failed.');
    } finally {
      setBusyId('');
    }
  };

  const flaggedCount = data.matches.filter((m) => m.flagged_for_admin || m.status === 'disputed').length;

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-1.5 text-xs font-bold text-blue-700 bg-blue-50 px-2.5 py-1 rounded-full mb-2">
            <ShieldAlert className="w-3.5 h-3.5" />
            Campus Administrator Console
          </div>
          <h1 className="text-xl font-bold text-slate-900">Moderation, Disputes &amp; Recovery Control</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Inspect confidential clues, resolve uncertain verifications, manage campus users, and mark items returned.
          </p>
        </div>

        <div className="flex rounded-xl bg-slate-100 p-1 self-start">
          {[
            { key: 'matches', label: `Matches (${flaggedCount} Flagged)` },
            { key: 'reports', label: `Reports (${data.reports.length})` },
            { key: 'users', label: `Users (${data.users.length})` },
          ].map((t) => (
            <button
              key={t.key}
              type="button"
              onClick={() => setTab(t.key)}
              className={`px-3.5 py-2 rounded-lg text-xs font-semibold transition cursor-pointer ${
                tab === t.key ? 'bg-white text-blue-600 shadow-xs' : 'text-slate-600'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {banner && (
        <div className="px-4 py-3 rounded-xl bg-blue-50 border border-blue-200 text-xs font-semibold text-blue-800">
          {banner}
        </div>
      )}

      {loading ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 flex justify-center">
          <Loader2 className="w-6 h-6 text-blue-600 animate-spin" />
        </div>
      ) : tab === 'matches' ? (
        <div className="space-y-4">
          {data.matches.length === 0 ? (
            <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center text-sm text-slate-500">
              No matches recorded yet.
            </div>
          ) : (
            data.matches.map((m) => (
              <div
                key={m.id}
                className={`bg-white rounded-2xl border p-5 space-y-4 shadow-xs ${
                  m.flagged_for_admin || m.status === 'disputed' ? 'border-amber-300' : 'border-slate-200'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <ConfidencePill score={m.confidence_score} />
                    <StatusBadge status={m.status} />
                    {(m.flagged_for_admin || m.status === 'disputed') && (
                      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200">
                        <AlertTriangle className="w-3.5 h-3.5" />
                        Requires Admin Action
                      </span>
                    )}
                  </div>
                  <span className="text-xs font-mono text-slate-400">{m.id}</span>
                </div>

                {m.dispute_reason && (
                  <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800">
                    <strong>Dispute Reason:</strong> {m.dispute_reason}
                  </div>
                )}

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                  <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                    <p className="font-bold text-slate-900">Lost: {m.lost_report?.item_name}</p>
                    <p className="text-slate-600">Owner: {m.lost_report?.reporter_name} ({m.lost_report?.reporter_email})</p>
                    <p className="text-slate-600">Location: {m.lost_report?.location}</p>
                    <p className="text-slate-600">Owner Secret Notes: {m.lost_report?.confidential_details || 'None'}</p>
                  </div>
                  <div className="p-3.5 rounded-xl bg-blue-50/40 border border-blue-200 space-y-1">
                    <p className="font-bold text-slate-900">Found: {m.found_report?.item_name}</p>
                    <p className="text-slate-600">Finder: {m.found_report?.reporter_name} ({m.found_report?.reporter_email})</p>
                    <p className="text-slate-600">Location: {m.found_report?.location}</p>
                    <p className="text-blue-900 font-medium">
                      Confidential Truth: {m.found_report?.confidential_details || 'None'}
                    </p>
                  </div>
                </div>

                {/* Claimant Verification Q&A */}
                {m.verification && (
                  <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-2">
                    <div className="flex items-center justify-between font-bold text-slate-800">
                      <span>Claimant Verification Answers</span>
                      <span>
                        Verdict: {m.verification.verdict} {m.verification.score !== null ? `(${m.verification.score}/100)` : ''}
                      </span>
                    </div>
                    {(m.verification.questions || []).map((q) => {
                      const ans = (m.verification.answers || []).find((a) => a.question_id === q.id);
                      return (
                        <div key={q.id} className="border-t border-slate-200 pt-2">
                          <p className="text-slate-500">{q.question}</p>
                          <p className="font-medium text-slate-900 mt-0.5">
                            Answer: {ans?.answer || <span className="italic text-slate-400">Not submitted yet</span>}
                          </p>
                        </div>
                      );
                    })}
                  </div>
                )}

                <div className="flex flex-col sm:flex-row gap-2.5 pt-2">
                  <input
                    type="text"
                    value={notesByMatch[m.id] || ''}
                    onChange={(e) => setNotesByMatch((p) => ({ ...p, [m.id]: e.target.value }))}
                    placeholder="Admin resolution notes (optional)..."
                    className="flex-1 px-3.5 py-2 text-xs rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                  />
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      disabled={busyId === m.id}
                      onClick={() => resolveMatch(m.id, 'approve')}
                      className="inline-flex items-center gap-1 px-3 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold cursor-pointer"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Approve
                    </button>
                    <button
                      type="button"
                      disabled={busyId === m.id}
                      onClick={() => resolveMatch(m.id, 'mark_returned')}
                      className="inline-flex items-center gap-1 px-3 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold cursor-pointer"
                    >
                      Mark Returned
                    </button>
                    <button
                      type="button"
                      disabled={busyId === m.id}
                      onClick={() => resolveMatch(m.id, 'reject')}
                      className="inline-flex items-center gap-1 px-3 py-2 rounded-xl bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 text-xs font-semibold cursor-pointer"
                    >
                      <XCircle className="w-3.5 h-3.5" />
                      Reject
                    </button>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      ) : tab === 'reports' ? (
        <div className="bg-white rounded-2xl border border-slate-200 overflow-x-auto shadow-xs">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-slate-500 uppercase tracking-wider">
                <th className="py-3 px-4">Type</th>
                <th className="py-3 px-4">Item &amp; Confidential Clues</th>
                <th className="py-3 px-4">Location / Date</th>
                <th className="py-3 px-4">Reporter</th>
                <th className="py-3 px-4">Recovery Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.reports.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50/70">
                  <td className="py-3 px-4 align-top">
                    <TypeBadge type={r.type} />
                  </td>
                  <td className="py-3 px-4 align-top max-w-xs">
                    <p className="font-bold text-slate-900">{r.item_name}</p>
                    <p className="text-slate-500">{r.category} &bull; {r.color}</p>
                    {r.confidential_details && (
                      <p className="text-blue-700 mt-1">Secret: {r.confidential_details}</p>
                    )}
                  </td>
                  <td className="py-3 px-4 align-top text-slate-600">
                    <p>{r.location}</p>
                    <p className="text-slate-400">{r.date}</p>
                  </td>
                  <td className="py-3 px-4 align-top text-slate-600">
                    <p className="font-medium text-slate-800">{r.reporter_name}</p>
                    <p className="text-slate-400">{r.reporter_email}</p>
                  </td>
                  <td className="py-3 px-4 align-top">
                    <select
                      value={r.status}
                      disabled={busyId === r.id}
                      onChange={(e) => changeReportStatus(r.id, e.target.value)}
                      className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-medium"
                    >
                      <option value="open">open</option>
                      <option value="potential_match">potential_match</option>
                      <option value="verification_pending">verification_pending</option>
                      <option value="verified">verified</option>
                      <option value="returned">returned</option>
                      <option value="disputed">disputed</option>
                      <option value="archived">archived</option>
                    </select>
                  </td>
                  <td className="py-3 px-4 align-top text-right">
                    <button
                      type="button"
                      disabled={busyId === r.id}
                      onClick={() => deleteReport(r.id)}
                      className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50 cursor-pointer"
                      title="Delete report"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="bg-white rounded-2xl border border-slate-200 overflow-x-auto shadow-xs">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-slate-500 uppercase tracking-wider">
                <th className="py-3 px-4">Name</th>
                <th className="py-3 px-4">Email</th>
                <th className="py-3 px-4">Student ID / Dept</th>
                <th className="py-3 px-4">Role</th>
                <th className="py-3 px-4">Account</th>
                <th className="py-3 px-4 text-right">Controls</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.users.map((u) => (
                <tr key={u.uid} className="hover:bg-slate-50/70">
                  <td className="py-3 px-4 font-semibold text-slate-900 flex items-center gap-2">
                    <Users className="w-4 h-4 text-blue-600" />
                    {u.name}
                  </td>
                  <td className="py-3 px-4 text-slate-600">{u.email}</td>
                  <td className="py-3 px-4 text-slate-600">
                    {u.student_id || '—'} {u.campus_department ? `• ${u.campus_department}` : ''}
                  </td>
                  <td className="py-3 px-4">
                    <span
                      className={`px-2 py-0.5 rounded-full font-semibold uppercase text-[10px] ${
                        u.role === 'admin' ? 'bg-blue-100 text-blue-700' : 'bg-slate-100 text-slate-700'
                      }`}
                    >
                      {u.role}
                    </span>
                  </td>
                  <td className="py-3 px-4">
                    <StatusBadge status={u.active ? 'verified' : 'rejected'} />
                  </td>
                  <td className="py-3 px-4 text-right space-x-2">
                    <button
                      type="button"
                      disabled={busyId === u.uid}
                      onClick={() => toggleUserRole(u)}
                      className="px-2.5 py-1 rounded-lg border border-slate-200 hover:bg-slate-50 font-semibold cursor-pointer"
                    >
                      Make {u.role === 'admin' ? 'Student' : 'Admin'}
                    </button>
                    <button
                      type="button"
                      disabled={busyId === u.uid}
                      onClick={() => toggleUserActive(u)}
                      className="px-2.5 py-1 rounded-lg border border-slate-200 hover:bg-slate-50 font-semibold cursor-pointer"
                    >
                      {u.active ? 'Deactivate' : 'Activate'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
