import React, { useEffect, useState } from 'react';
import {
  Calendar,
  Filter,
  Loader2,
  Lock,
  MapPin,
  PackageSearch,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  Unlock,
  X,
} from 'lucide-react';
import { api, resolveImageUrl } from '../api';
import { StatusBadge, TypeBadge } from './StatusBadge';

export default function BrowseReportsView({
  categories,
  user,
  selectedReportId,
  onClearSelectedReport,
  onNavigateMatches,
}) {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({
    q: '',
    type: 'All',
    category: 'All',
    status: 'All',
    mine: false,
  });
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [actionMsg, setActionMsg] = useState('');
  const [actionBusy, setActionBusy] = useState(false);

  const loadReports = async () => {
    setLoading(true);
    try {
      const res = await api.listReports({
        q: filters.q,
        type: filters.type === 'All' ? undefined : filters.type,
        category: filters.category,
        status: filters.status,
        mine: filters.mine ? 'true' : undefined,
      });
      setReports(res.reports || []);
    } catch {
      setReports([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReports();
  }, [filters.type, filters.category, filters.status, filters.mine]);

  useEffect(() => {
    if (selectedReportId) {
      openDetail(selectedReportId);
    }
  }, [selectedReportId]);

  const openDetail = async (id) => {
    setDetailLoading(true);
    setActionMsg('');
    try {
      const res = await api.getReport(id);
      setDetail(res);
    } catch (err) {
      setActionMsg(err.message || 'Unable to load report.');
    } finally {
      setDetailLoading(false);
    }
  };

  const closeDetail = () => {
    setDetail(null);
    setActionMsg('');
    if (onClearSelectedReport) onClearSelectedReport();
  };

  const handleRescan = async (id) => {
    setActionBusy(true);
    setActionMsg('');
    try {
      const res = await api.rescanReport(id);
      setActionMsg(
        res.count > 0
          ? `Found ${res.count} new match(es)! Check Smart Matches to proceed.`
          : 'Scan complete — no new matches above threshold.'
      );
      await loadReports();
    } catch (err) {
      setActionMsg(err.message || 'Rescan failed.');
    } finally {
      setActionBusy(false);
    }
  };

  const handleClaim = async (foundId) => {
    setActionBusy(true);
    setActionMsg('');
    try {
      await api.claimFoundItem({ found_report_id: foundId });
      setActionMsg('Ownership verification challenge created! Redirecting to Smart Matches...');
      setTimeout(() => {
        closeDetail();
        onNavigateMatches();
      }, 800);
    } catch (err) {
      setActionMsg(err.message || 'Could not initiate claim.');
    } finally {
      setActionBusy(false);
    }
  };

  const rep = detail?.report;

  return (
    <div className="space-y-5">
      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-xs space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold text-slate-900">Browse Campus Reports</h1>
            <p className="text-xs text-slate-500 mt-0.5">
              Confidential identifying details on found items remain protected until ownership is verified.
            </p>
          </div>
          <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={filters.mine}
              onChange={(e) => setFilters((p) => ({ ...p, mine: e.target.checked }))}
              className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
            />
            My Reports Only
          </label>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            loadReports();
          }}
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3"
        >
          <div className="lg:col-span-2 relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
            <input
              type="text"
              value={filters.q}
              onChange={(e) => setFilters((p) => ({ ...p, q: e.target.value }))}
              placeholder="Search item name, description, color, building..."
              className="w-full pl-9 pr-3 py-2 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600"
            />
          </div>

          <select
            value={filters.type}
            onChange={(e) => setFilters((p) => ({ ...p, type: e.target.value }))}
            className="px-3 py-2 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
          >
            <option value="All">All Types (Lost &amp; Found)</option>
            <option value="lost">Lost Only</option>
            <option value="found">Found Only</option>
          </select>

          <select
            value={filters.category}
            onChange={(e) => setFilters((p) => ({ ...p, category: e.target.value }))}
            className="px-3 py-2 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
          >
            <option value="All">All Categories</option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>

          <div className="flex gap-2">
            <select
              value={filters.status}
              onChange={(e) => setFilters((p) => ({ ...p, status: e.target.value }))}
              className="flex-1 px-3 py-2 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
            >
              <option value="All">All Statuses</option>
              <option value="open">Open</option>
              <option value="potential_match">Potential Match</option>
              <option value="verification_pending">Verification Pending</option>
              <option value="verified">Verified</option>
              <option value="returned">Returned</option>
              <option value="disputed">Disputed</option>
            </select>
            <button
              type="submit"
              className="px-3.5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold cursor-pointer"
            >
              <Filter className="w-4 h-4" />
            </button>
          </div>
        </form>
      </div>

      {loading ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 flex items-center justify-center">
          <Loader2 className="w-6 h-6 text-blue-600 animate-spin" />
        </div>
      ) : reports.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center">
          <PackageSearch className="w-10 h-10 text-slate-300 mx-auto mb-2" />
          <p className="text-sm font-semibold text-slate-700">No reports match your criteria</p>
          <p className="text-xs text-slate-500 mt-1">Try clearing filters or searching with broader keywords.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {reports.map((r) => (
            <div
              key={r.id}
              onClick={() => openDetail(r.id)}
              className="bg-white rounded-2xl border border-slate-200 hover:border-blue-300 p-5 shadow-xs transition cursor-pointer flex flex-col justify-between"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <TypeBadge type={r.type} />
                  <StatusBadge status={r.status} />
                </div>

                {r.image_url && (
                  <img
                    src={resolveImageUrl(r.image_url)}
                    alt={r.item_name}
                    className="mt-3 w-full h-40 object-cover rounded-xl border border-slate-200"
                  />
                )}

                <h3 className="mt-3 font-bold text-base text-slate-900">{r.item_name}</h3>
                <p className="text-xs text-blue-600 font-medium mt-0.5">
                  {r.category} &bull; {r.color}
                </p>
                <p className="text-xs text-slate-600 mt-2 line-clamp-3 leading-relaxed">{r.description}</p>
              </div>

              <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
                <span className="inline-flex items-center gap-1 truncate">
                  <MapPin className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                  {r.location}
                </span>
                <span className="inline-flex items-center gap-1.5 shrink-0">
                  {r.has_confidential_details && r.confidential_details === null && (
                    <span className="inline-flex items-center gap-0.5 text-blue-600 font-medium">
                      <Lock className="w-3 h-3" />
                      Protected
                    </span>
                  )}
                  <span>{r.date}</span>
                </span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Report Detail Modal */}
      {(detail || detailLoading) && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-slate-200 max-w-2xl w-full max-h-[90vh] overflow-y-auto p-6 shadow-xl">
            {detailLoading ? (
              <div className="py-12 flex justify-center">
                <Loader2 className="w-6 h-6 text-blue-600 animate-spin" />
              </div>
            ) : rep ? (
              <div className="space-y-5">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <TypeBadge type={rep.type} />
                      <StatusBadge status={rep.status} />
                    </div>
                    <h2 className="text-xl font-bold text-slate-900 mt-2">{rep.item_name}</h2>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Reported by {rep.reporter_name}
                      {rep.reporter_email ? ` (${rep.reporter_email})` : ''}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={closeDetail}
                    className="p-2 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 cursor-pointer"
                  >
                    <X className="w-5 h-5" />
                  </button>
                </div>

                {rep.image_url && (
                  <img
                    src={resolveImageUrl(rep.image_url)}
                    alt={rep.item_name}
                    className="w-full max-h-64 object-contain bg-slate-50 rounded-xl border border-slate-200"
                  />
                )}

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs bg-slate-50 p-3.5 rounded-xl border border-slate-200">
                  <div>
                    <span className="text-slate-400 block">Category</span>
                    <span className="font-semibold text-slate-800">{rep.category}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Color</span>
                    <span className="font-semibold text-slate-800">{rep.color}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Date &amp; Time</span>
                    <span className="font-semibold text-slate-800 inline-flex items-center gap-1">
                      <Calendar className="w-3.5 h-3.5 text-slate-400" />
                      {rep.date} {rep.time}
                    </span>
                  </div>
                  <div className="col-span-2 sm:col-span-3">
                    <span className="text-slate-400 block">Campus Location</span>
                    <span className="font-semibold text-slate-800">{rep.location}</span>
                  </div>
                </div>

                <div>
                  <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-1">
                    Public Description
                  </h4>
                  <p className="text-sm text-slate-700 leading-relaxed">{rep.description}</p>
                </div>

                {/* Confidential Protection Banner */}
                {rep.confidential_details === null && rep.has_confidential_details ? (
                  <div className="rounded-xl border border-blue-200 bg-blue-50/60 p-3.5 flex items-start gap-2.5 text-xs text-blue-800">
                    <Lock className="w-4 h-4 shrink-0 mt-0.5 text-blue-600" />
                    <div>
                      <p className="font-semibold">Confidential Identifying Details Protected</p>
                      <p className="text-blue-700 mt-0.5">
                        Private markings and hidden clues are withheld until you pass the Ownership Verification Agent challenge.
                      </p>
                    </div>
                  </div>
                ) : rep.confidential_details ? (
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-3.5 flex items-start gap-2.5 text-xs text-emerald-900">
                    <Unlock className="w-4 h-4 shrink-0 mt-0.5 text-emerald-600" />
                    <div>
                      <p className="font-semibold">Confidential Identifying Details (Authorized View)</p>
                      <p className="mt-0.5">{rep.confidential_details}</p>
                    </div>
                  </div>
                ) : null}

                {/* AI Image Intelligence Summary */}
                {rep.ai_analysis && Object.keys(rep.ai_analysis).length > 0 && (
                  <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-800">
                        <Sparkles className="w-4 h-4 text-blue-600" />
                        AI Image Intelligence
                      </span>
                      {rep.ai_analysis.description_consistency_score !== undefined && (
                        <span className="text-[11px] font-semibold text-blue-700 bg-blue-50 border border-blue-200 px-2 py-0.5 rounded-full">
                          Consistency: {rep.ai_analysis.description_consistency_score}%
                        </span>
                      )}
                    </div>
                    {rep.ai_analysis.shape_and_form && (
                      <p className="text-xs text-slate-600">
                        <span className="font-semibold text-slate-700">Visual Form:</span> {rep.ai_analysis.shape_and_form}
                      </p>
                    )}
                    {rep.ai_analysis.distinguishing_features?.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {rep.ai_analysis.distinguishing_features.map((f, idx) => (
                          <span key={idx} className="px-2 py-0.5 rounded-md bg-white border border-slate-200 text-[11px] text-slate-700">
                            {f}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {actionMsg && (
                  <div className="p-3 rounded-xl bg-blue-50 border border-blue-200 text-xs text-blue-800 font-medium">
                    {actionMsg}
                  </div>
                )}

                <div className="flex flex-wrap items-center justify-end gap-2.5 pt-2 border-t border-slate-100">
                  {(user?.role === 'admin' || rep.reporter_uid === user?.uid) && (
                    <button
                      type="button"
                      disabled={actionBusy}
                      onClick={() => handleRescan(rep.id)}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 hover:bg-slate-50 text-xs font-semibold text-slate-700 cursor-pointer"
                    >
                      <RefreshCw className={`w-3.5 h-3.5 ${actionBusy ? 'animate-spin' : ''}`} />
                      Re-run Smart Match Scan
                    </button>
                  )}

                  {rep.type === 'found' && rep.reporter_uid !== user?.uid && rep.status !== 'returned' && (
                    <button
                      type="button"
                      disabled={actionBusy}
                      onClick={() => handleClaim(rep.id)}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold cursor-pointer"
                    >
                      <ShieldCheck className="w-4 h-4" />
                      Claim &amp; Verify Ownership
                    </button>
                  )}
                </div>
              </div>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}
