import React, { useMemo, useState } from 'react';
import {
  ArrowRight,
  Clock,
  Lock,
  MapPin,
  PackageCheck,
  PackageSearch,
  Plus,
  Search,
  ShieldCheck,
} from 'lucide-react';
import { resolveImageUrl } from '../api';
import { StatusBadge } from './StatusBadge';

export default function DashboardView({
  dashboardData,
  onNavigate,
  onSelectReport,
}) {
  const [searchTerm, setSearchTerm] = useState('');

  const stats = dashboardData?.stats || {
    active_lost: 0,
    active_found: 0,
    pending_verification: 0,
  };

  const lostItems = dashboardData?.lost_items || [];
  const foundItems = dashboardData?.found_items || [];

  const filterItems = (items) => {
    if (!searchTerm.trim()) return items;
    const q = searchTerm.toLowerCase();
    return items.filter((item) =>
      `${item.item_name} ${item.category} ${item.color} ${item.location}`.toLowerCase().includes(q)
    );
  };

  const filteredLost = useMemo(() => filterItems(lostItems), [lostItems, searchTerm]);
  const filteredFound = useMemo(() => filterItems(foundItems), [foundItems, searchTerm]);

  return (
    <div className="space-y-7">
      {/* Minimal Header Row */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Lost &amp; Found</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Active lost devices, found items, and pending verification checks.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <div className="relative flex-1 sm:w-60">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-2.5" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search items..."
              className="w-full pl-9 pr-3 py-2 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600"
            />
          </div>
          <button
            type="button"
            onClick={() => onNavigate('report')}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold shadow-xs transition cursor-pointer shrink-0"
          >
            <Plus className="w-4 h-4" />
            Report Item
          </button>
        </div>
      </div>

      {/* 3 Core Counters */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-white rounded-2xl border border-slate-200/90 p-5 flex items-center justify-between shadow-2xs">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Lost Devices</p>
            <p className="text-3xl font-bold text-slate-900 mt-1">{stats.active_lost ?? 0}</p>
            <p className="text-xs text-slate-500 mt-0.5">Currently missing</p>
          </div>
          <div className="w-12 h-12 rounded-2xl bg-rose-50 text-rose-600 flex items-center justify-center">
            <PackageSearch className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200/90 p-5 flex items-center justify-between shadow-2xs">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Found Devices</p>
            <p className="text-3xl font-bold text-slate-900 mt-1">{stats.active_found ?? 0}</p>
            <p className="text-xs text-slate-500 mt-0.5">Ready for claim</p>
          </div>
          <div className="w-12 h-12 rounded-2xl bg-blue-50 text-blue-600 flex items-center justify-center">
            <PackageCheck className="w-6 h-6" />
          </div>
        </div>

        <button
          type="button"
          onClick={() => onNavigate('matches')}
          className="bg-white rounded-2xl border border-slate-200/90 hover:border-blue-300 p-5 flex items-center justify-between shadow-2xs transition text-left cursor-pointer group"
        >
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Pending Verification
            </p>
            <p className="text-3xl font-bold text-blue-600 mt-1">{stats.pending_verification ?? 0}</p>
            <p className="text-xs text-slate-500 mt-0.5 inline-flex items-center gap-1 group-hover:text-blue-600">
              Open verification tests <ArrowRight className="w-3 h-3" />
            </p>
          </div>
          <div className="w-12 h-12 rounded-2xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
            <ShieldCheck className="w-6 h-6" />
          </div>
        </button>
      </div>

      {/* Lost & Found Minimal Two-Column Lists */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Lost Devices Column */}
        <section className="bg-white rounded-2xl border border-slate-200/90 p-5 space-y-4 shadow-2xs">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-rose-500" />
              <h2 className="text-base font-bold text-slate-900">Lost Devices &amp; Items</h2>
            </div>
            <span className="text-xs font-semibold text-slate-400">{filteredLost.length} active</span>
          </div>

          {filteredLost.length === 0 ? (
            <div className="py-10 text-center text-xs text-slate-400 border border-dashed border-slate-200 rounded-xl">
              No active lost items.
            </div>
          ) : (
            <div className="space-y-3">
              {filteredLost.map((item) => (
                <div
                  key={item.id}
                  onClick={() => onSelectReport(item)}
                  className="p-3.5 rounded-xl border border-slate-200/80 hover:border-blue-300 hover:bg-slate-50/60 transition cursor-pointer flex items-center gap-3.5"
                >
                  {item.image_url ? (
                    <img
                      src={resolveImageUrl(item.image_url)}
                      alt={item.item_name}
                      className="w-12 h-12 rounded-xl object-cover border border-slate-200 shrink-0"
                    />
                  ) : (
                    <div className="w-12 h-12 rounded-xl bg-rose-50 text-rose-500 flex items-center justify-center shrink-0">
                      <PackageSearch className="w-5 h-5" />
                    </div>
                  )}

                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="text-sm font-semibold text-slate-900 truncate">{item.item_name}</h3>
                      <StatusBadge status={item.status} />
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
                      <span>{item.category} &bull; {item.color}</span>
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="w-3 h-3" /> {item.location}
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Clock className="w-3 h-3" /> {item.date}
                      </span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Found Devices Column */}
        <section className="bg-white rounded-2xl border border-slate-200/90 p-5 space-y-4 shadow-2xs">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-blue-600" />
              <h2 className="text-base font-bold text-slate-900">Found Devices &amp; Items</h2>
            </div>
            <span className="text-xs font-semibold text-slate-400">{filteredFound.length} active</span>
          </div>

          {filteredFound.length === 0 ? (
            <div className="py-10 text-center text-xs text-slate-400 border border-dashed border-slate-200 rounded-xl">
              No active found items.
            </div>
          ) : (
            <div className="space-y-3">
              {filteredFound.map((item) => (
                <div
                  key={item.id}
                  onClick={() => onSelectReport(item)}
                  className="p-3.5 rounded-xl border border-slate-200/80 hover:border-blue-300 hover:bg-slate-50/60 transition cursor-pointer flex items-center gap-3.5"
                >
                  {item.image_url ? (
                    <img
                      src={resolveImageUrl(item.image_url)}
                      alt={item.item_name}
                      className="w-12 h-12 rounded-xl object-cover border border-slate-200 shrink-0"
                    />
                  ) : (
                    <div className="w-12 h-12 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center shrink-0">
                      <PackageCheck className="w-5 h-5" />
                    </div>
                  )}

                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="text-sm font-semibold text-slate-900 truncate">{item.item_name}</h3>
                      <StatusBadge status={item.status} />
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
                      <span>{item.category} &bull; {item.color}</span>
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="w-3 h-3" /> {item.location}
                      </span>
                      {item.has_confidential_details && item.confidential_details === null && (
                        <span className="inline-flex items-center gap-1 text-blue-600 font-medium">
                          <Lock className="w-3 h-3" /> Protected
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* Minimal History Link Footer */}
      <div className="flex justify-center pt-1">
        <button
          type="button"
          onClick={() => onNavigate('history')}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-white border border-slate-200 hover:border-blue-300 text-xs font-semibold text-slate-600 hover:text-blue-700 transition cursor-pointer shadow-2xs"
        >
          View Returned Items &amp; Full History
          <ArrowRight className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
}
