import React from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Lock,
  Search,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';

const STATUS_STYLES = {
  open: {
    label: 'Open',
    bg: 'bg-blue-50 text-blue-700 border-blue-200',
    icon: Clock,
  },
  potential_match: {
    label: 'Potential Match',
    bg: 'bg-amber-50 text-amber-700 border-amber-200',
    icon: Sparkles,
  },
  verification_pending: {
    label: 'Verification Pending',
    bg: 'bg-indigo-50 text-indigo-700 border-indigo-200',
    icon: ShieldCheck,
  },
  pending_verification: {
    label: 'Awaiting Verification',
    bg: 'bg-indigo-50 text-indigo-700 border-indigo-200',
    icon: ShieldCheck,
  },
  flagged_for_admin: {
    label: 'Admin Review',
    bg: 'bg-orange-50 text-orange-700 border-orange-200',
    icon: AlertTriangle,
  },
  disputed: {
    label: 'Disputed',
    bg: 'bg-rose-50 text-rose-700 border-rose-200',
    icon: AlertTriangle,
  },
  verified: {
    label: 'Verified',
    bg: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    icon: CheckCircle2,
  },
  resolved: {
    label: 'Returned',
    bg: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    icon: CheckCircle2,
  },
  returned: {
    label: 'Returned',
    bg: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    icon: CheckCircle2,
  },
  rejected: {
    label: 'Not Verified',
    bg: 'bg-slate-100 text-slate-600 border-slate-200',
    icon: Lock,
  },
  archived: {
    label: 'Archived',
    bg: 'bg-slate-100 text-slate-500 border-slate-200',
    icon: Clock,
  },
};

export function StatusBadge({ status }) {
  const cfg = STATUS_STYLES[status] || {
    label: status || 'Unknown',
    bg: 'bg-slate-100 text-slate-700 border-slate-200',
    icon: Search,
  };
  const Icon = cfg.icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${cfg.bg}`}
    >
      <Icon className="w-3.5 h-3.5 shrink-0" />
      {cfg.label}
    </span>
  );
}

export function TypeBadge({ type }) {
  const isLost = type === 'lost';
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-md text-xs font-semibold uppercase tracking-wide ${
        isLost
          ? 'bg-rose-50 text-rose-700 border border-rose-200'
          : 'bg-sky-50 text-sky-700 border border-sky-200'
      }`}
    >
      {isLost ? 'Lost Item' : 'Found Item'}
    </span>
  );
}

export function ConfidencePill({ score }) {
  const val = Number(score || 0);
  const color =
    val >= 80
      ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
      : val >= 60
        ? 'bg-blue-50 text-blue-700 border-blue-200'
        : 'bg-amber-50 text-amber-700 border-amber-200';
  return (
    <span className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold border ${color}`}>
      <Sparkles className="w-3.5 h-3.5" />
      {val}% Match
    </span>
  );
}
