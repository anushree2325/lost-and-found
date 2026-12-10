import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Clock,
  GitBranch,
  History,
  Loader2,
  MapPin,
  PackageSearch,
  Search,
  Sparkles,
} from 'lucide-react';
import { api, resolveImageUrl } from '../api';
import { ConfidencePill, StatusBadge, TypeBadge } from './StatusBadge';

export default function HistoryView({ onSelectReport }) {
  const [data, setData] = useState({
    returned_reports: [],
    all_reports: [],
    match_history: [],
    workflows: [],
  });
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState('returned');
  const [query, setQuery] = useState('');

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const res = await api.history();
        setData(res);
      } catch {
        // ignore
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  const filterList = (list) => {
    if (!query.trim()) return list;
    const q = query.toLowerCase();
    return list.filter((r) =>
      `${r.item_name} ${r.category} ${r.color} ${r.location} ${r.status}`.toLowerCase().includes(q)
    );
  };

  const returnedList = filterList(data.returned_reports || []);
  const allList = filterList(data.all_reports || []);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">History &amp; Activity Log</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Returned items, archived reports, match records, and AI coordinator traces.
          </p>
        </div>

        <div className="relative w-full sm:w-64">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter history..."
            className="w-full pl-9 pr-3.5 py-2 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600"
          />
        </div>
      </div>

      {/* Segmented Tabs */}
      <div className="inline-flex flex-wrap rounded-2xl bg-slate-100 p-1 gap-1">
        {[
          { key: 'returned', label: `Returned & Verified (${returnedList.length})` },
          { key: 'all', label: `All Reports (${allList.length})` },
          { key: 'matches', label: `Match History (${(data.match_history || []).length})` },
          { key: 'workflows', label: `AI Pipeline Logs (${(data.workflows || []).length})` },
        ].map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setTab(t.key)}
            className={`px-4 py-2 rounded-xl text-xs font-semibold transition cursor-pointer ${
              tab === t.key ? 'bg-white text-blue-600 shadow-xs' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 flex justify-center">
          <Loader2 className="w-6 h-6 text-blue-600 animate-spin" />
        </div>
      ) : tab === 'returned' || tab === 'all' ? (
        (() => {
          const items = tab === 'returned' ? returnedList : allList;
          if (items.length === 0) {
            return (
              <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center">
                <History className="w-9 h-9 text-slate-300 mx-auto mb-2" />
                <p className="text-sm font-medium text-slate-600">No records in this history view.</p>
              </div>
            );
          }
          return (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {items.map((rep) => (
                <div
                  key={rep.id}
                  onClick={() => onSelectReport && onSelectReport(rep)}
                  className="bg-white rounded-2xl border border-slate-200 hover:border-blue-300 p-4 transition cursor-pointer flex flex-col justify-between"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <TypeBadge type={rep.type} />
                      <StatusBadge status={rep.status} />
                    </div>
                    <div className="mt-3 flex gap-3">
                      {rep.image_url ? (
                        <img
                          src={resolveImageUrl(rep.image_url)}
                          alt={rep.item_name}
                          className="w-14 h-14 rounded-xl object-cover border border-slate-200 shrink-0"
                        />
                      ) : (
                        <div className="w-14 h-14 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-center text-slate-400 shrink-0">
                          <PackageSearch className="w-5 h-5" />
                        </div>
                      )}
                      <div className="min-w-0">
                        <h3 className="font-semibold text-sm text-slate-900 truncate">{rep.item_name}</h3>
                        <p className="text-xs text-slate-500 mt-0.5">
                          {rep.category} &bull; {rep.color}
                        </p>
                      </div>
                    </div>
                  </div>
                  <div className="mt-3 pt-2.5 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-500">
                    <span className="inline-flex items-center gap-1 truncate">
                      <MapPin className="w-3 h-3" />
                      {rep.location}
                    </span>
                    <span className="inline-flex items-center gap-1 shrink-0">
                      <Clock className="w-3 h-3" />
                      {rep.date}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          );
        })()
      ) : tab === 'matches' ? (
        <div className="space-y-3">
          {(data.match_history || []).length === 0 ? (
            <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center text-sm text-slate-500">
              No match history recorded yet.
            </div>
          ) : (
            data.match_history.map((m) => (
              <div
                key={m.id}
                className="bg-white rounded-2xl border border-slate-200 p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <ConfidencePill score={m.confidence_score} />
                    <StatusBadge status={m.status} />
                  </div>
                  <p className="text-sm font-semibold text-slate-900 mt-1">
                    {m.lost_report?.item_name || m.lost_report_id} ↔{' '}
                    {m.found_report?.item_name || m.found_report_id}
                  </p>
                  <p className="text-xs text-slate-500">{m.rationale}</p>
                </div>
                <span className="text-xs font-mono text-slate-400 shrink-0">{m.id}</span>
              </div>
            ))
          )}
        </div>
      ) : (
        <div className="space-y-4">
          {(data.workflows || []).length === 0 ? (
            <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center text-sm text-slate-500">
              No coordinator pipeline logs recorded yet.
            </div>
          ) : (
            data.workflows.map((wf) => (
              <div key={wf.id} className="bg-white rounded-2xl border border-slate-200 p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-2 text-xs font-bold text-slate-800">
                    <GitBranch className="w-4 h-4 text-blue-600" />
                    Report {wf.report_id}
                  </span>
                  <span className="text-[11px] text-slate-400">
                    {wf.created_at ? new Date(wf.created_at).toLocaleString() : ''}
                  </span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
                  {(wf.steps || []).map((s) => (
                    <div key={s.step_number} className="rounded-xl bg-slate-50 border border-slate-200 p-2.5 text-xs">
                      <div className="flex items-center gap-1.5 font-semibold text-slate-800">
                        <CheckCircle2
                          className={`w-3.5 h-3.5 ${
                            s.status === 'completed' ? 'text-emerald-600' : 'text-slate-400'
                          }`}
                        />
                        <span>
                          {s.step_number}. {s.name}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-500 mt-1 leading-snug">{s.detail}</p>
                    </div>
                  ))}
                </div>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
