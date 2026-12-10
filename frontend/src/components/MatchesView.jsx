import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Loader2,
  Lock,
  MapPin,
  ShieldCheck,
  Sparkles,
  Unlock,
  X,
} from 'lucide-react';
import { api, resolveImageUrl } from '../api';
import { ConfidencePill, StatusBadge } from './StatusBadge';

export default function MatchesView({ user, onRefreshDashboard }) {
  const [matches, setMatches] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeMatch, setActiveMatch] = useState(null);
  const [answers, setAnswers] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [verResult, setVerResult] = useState(null);
  const [disputeTarget, setDisputeTarget] = useState(null);
  const [disputeReason, setDisputeReason] = useState('');
  const [error, setError] = useState('');

  const loadMatches = async () => {
    setLoading(true);
    try {
      const res = await api.listMatches();
      setMatches(res.matches || []);
    } catch {
      setMatches([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMatches();
  }, []);

  const openVerification = (match) => {
    setActiveMatch(match);
    setVerResult(null);
    setError('');
    const init = {};
    (match.verification?.questions || []).forEach((q) => {
      const prev = (match.verification?.answers || []).find((a) => a.question_id === q.id);
      init[q.id] = prev?.answer || '';
    });
    setAnswers(init);
  };

  const handleSubmitVerification = async (e) => {
    e.preventDefault();
    if (!activeMatch) return;
    setSubmitting(true);
    setError('');
    try {
      const payload = (activeMatch.verification?.questions || []).map((q) => ({
        question_id: q.id,
        answer: answers[q.id] || '',
      }));
      const res = await api.submitVerification(activeMatch.id, payload);
      setVerResult(res);
      await loadMatches();
      if (onRefreshDashboard) onRefreshDashboard();
    } catch (err) {
      setError(err.message || 'Verification submission failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmitDispute = async (e) => {
    e.preventDefault();
    if (!disputeTarget || !disputeReason.trim()) return;
    setSubmitting(true);
    setError('');
    try {
      await api.disputeMatch(disputeTarget.id, disputeReason);
      setDisputeTarget(null);
      setDisputeReason('');
      await loadMatches();
      if (onRefreshDashboard) onRefreshDashboard();
    } catch (err) {
      setError(err.message || 'Failed to submit dispute.');
    } finally {
      setSubmitting(false);
    }
  };

  const breakdownLabels = [
    { key: 'image_score', label: 'Image Similarity' },
    { key: 'category_score', label: 'Object Category' },
    { key: 'description_score', label: 'Description Match' },
    { key: 'color_feature_score', label: 'Color & Features' },
    { key: 'location_time_score', label: 'Time & Location' },
  ];

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Smart Matches &amp; Ownership Verification</h1>
          <p className="text-xs text-slate-500 mt-1">
            Matches ranked by confidence score across visual features, category, description, color, and campus proximity.
          </p>
        </div>
        <button
          type="button"
          onClick={loadMatches}
          className="px-3.5 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-xs font-semibold text-slate-700 cursor-pointer self-start sm:self-auto"
        >
          Refresh Matches
        </button>
      </div>

      {loading ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 flex justify-center">
          <Loader2 className="w-6 h-6 text-blue-600 animate-spin" />
        </div>
      ) : matches.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center">
          <Sparkles className="w-10 h-10 text-slate-300 mx-auto mb-2" />
          <p className="text-sm font-semibold text-slate-700">No matches found for your reports yet</p>
          <p className="text-xs text-slate-500 mt-1">
            When the Smart Matching Agent discovers a candidate item, it will appear here with verification steps.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {matches.map((m) => {
            const lost = m.lost_report;
            const found = m.found_report;
            const ver = m.verification;
            const isClaimant = m.lost_owner_uid === user?.uid || user?.role === 'admin';
            const isVerified = ver?.verdict === 'verified' || m.status === 'verified' || m.status === 'resolved';

            return (
              <div
                key={m.id}
                className="bg-white rounded-2xl border border-slate-200 p-5 sm:p-6 shadow-xs space-y-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <ConfidencePill score={m.confidence_score} />
                    <StatusBadge status={m.status} />
                    {m.flagged_for_admin && (
                      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-orange-50 text-orange-700 border border-orange-200">
                        <AlertTriangle className="w-3.5 h-3.5" />
                        Escalated to Admin Review
                      </span>
                    )}
                  </div>
                  <span className="text-xs font-mono text-slate-400">{m.id}</span>
                </div>

                <p className="text-xs text-slate-600 bg-slate-50 px-3.5 py-2.5 rounded-xl border border-slate-200">
                  <span className="font-semibold text-slate-800">AI Match Rationale:</span> {m.rationale}
                </p>

                {/* Lost vs Found Side-by-Side */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="rounded-xl border border-rose-100 bg-rose-50/30 p-4">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-rose-700">
                      Lost Report
                    </span>
                    <h3 className="font-bold text-sm text-slate-900 mt-1">{lost?.item_name || 'Lost Item'}</h3>
                    <p className="text-xs text-slate-600 mt-1">{lost?.description}</p>
                    <p className="text-xs text-slate-500 mt-2 inline-flex items-center gap-1">
                      <MapPin className="w-3.5 h-3.5" />
                      {lost?.location} &bull; {lost?.date}
                    </p>
                  </div>

                  <div className="rounded-xl border border-sky-100 bg-sky-50/30 p-4">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-bold uppercase tracking-wider text-sky-700">
                        Found Report
                      </span>
                      {!isVerified && (
                        <span className="inline-flex items-center gap-1 text-[11px] text-blue-700 font-medium">
                          <Lock className="w-3 h-3" />
                          Secrets Protected
                        </span>
                      )}
                    </div>
                    <div className="mt-1 flex gap-3">
                      {found?.image_url && (
                        <img
                          src={resolveImageUrl(found.image_url)}
                          alt={found.item_name}
                          className="w-16 h-16 rounded-lg object-cover border border-slate-200 shrink-0"
                        />
                      )}
                      <div>
                        <h3 className="font-bold text-sm text-slate-900">{found?.item_name || 'Found Item'}</h3>
                        <p className="text-xs text-slate-600 mt-1">{found?.description}</p>
                        <p className="text-xs text-slate-500 mt-2 inline-flex items-center gap-1">
                          <MapPin className="w-3.5 h-3.5" />
                          {found?.location} &bull; {found?.date}
                        </p>
                      </div>
                    </div>

                    {isVerified && found?.reporter_email && (
                      <div className="mt-3 p-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 flex items-center gap-2">
                        <Unlock className="w-4 h-4 shrink-0 text-emerald-600" />
                        <span>
                          Verified! Contact finder <strong>{found.reporter_name}</strong> at{' '}
                          <strong>{found.reporter_email}</strong> or Campus Security Desk.
                        </span>
                      </div>
                    )}
                  </div>
                </div>

                {/* 5-Factor Breakdown */}
                {m.breakdown && (
                  <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 pt-1">
                    {breakdownLabels.map((b) => {
                      const score = m.breakdown[b.key] ?? 0;
                      return (
                        <div key={b.key} className="bg-slate-50 rounded-xl p-2.5 border border-slate-200">
                          <div className="flex items-center justify-between text-[11px] text-slate-600 font-medium">
                            <span>{b.label}</span>
                            <span className="font-bold text-slate-900">{score}%</span>
                          </div>
                          <div className="w-full h-1.5 bg-slate-200 rounded-full mt-1.5 overflow-hidden">
                            <div
                              className="h-full bg-blue-600 rounded-full"
                              style={{ width: `${Math.min(100, Math.max(0, score))}%` }}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}

                {/* Actions */}
                <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100">
                  <div className="text-xs text-slate-500">
                    Verification Status:{' '}
                    <span className="font-semibold text-slate-800 uppercase">
                      {(ver?.verdict || 'pending').replace(/_/g, ' ')}
                    </span>
                    {ver?.score !== null && ver?.score !== undefined && (
                      <span className="ml-2 font-semibold text-blue-700">({ver.score}/100)</span>
                    )}
                  </div>

                  <div className="flex flex-wrap gap-2">
                    {isClaimant && !isVerified && ver?.questions?.length > 0 && (
                      <button
                        type="button"
                        onClick={() => openVerification(m)}
                        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold cursor-pointer"
                      >
                        <ShieldCheck className="w-4 h-4" />
                        {ver?.verdict === 'pending' ? 'Verify Ownership' : 'View / Retry Verification'}
                      </button>
                    )}

                    {m.status !== 'resolved' && m.status !== 'disputed' && (
                      <button
                        type="button"
                        onClick={() => {
                          setDisputeTarget(m);
                          setDisputeReason('');
                          setError('');
                        }}
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 hover:bg-slate-50 text-xs font-semibold text-slate-700 cursor-pointer"
                      >
                        <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                        Flag / Dispute
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Ownership Verification Modal */}
      {activeMatch && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-slate-200 max-w-lg w-full max-h-[90vh] overflow-y-auto p-6 shadow-xl">
            <div className="flex items-start justify-between gap-3">
              <div>
                <span className="inline-flex items-center gap-1.5 text-xs font-bold text-blue-700 bg-blue-50 px-2.5 py-1 rounded-full">
                  <ShieldCheck className="w-3.5 h-3.5" />
                  Blind Ownership Verification
                </span>
                <h2 className="text-lg font-bold text-slate-900 mt-2">
                  Verify ownership of {activeMatch.found_report?.item_name}
                </h2>
                <p className="text-xs text-slate-500 mt-1">
                  Answer these AI-generated questions about private characteristics. Confidential details are never revealed beforehand.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setActiveMatch(null)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {error && (
              <div className="mt-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700">
                {error}
              </div>
            )}

            {verResult ? (
              <div className="mt-5 space-y-4">
                <div
                  className={`p-4 rounded-xl border ${
                    verResult.verification?.verdict === 'verified'
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                      : verResult.verification?.verdict === 'needs_admin_review'
                        ? 'bg-amber-50 border-amber-200 text-amber-900'
                        : 'bg-rose-50 border-rose-200 text-rose-900'
                  }`}
                >
                  <div className="flex items-center gap-2 font-bold text-sm">
                    <CheckCircle2 className="w-5 h-5" />
                    Verdict: {(verResult.verification?.verdict || '').replace(/_/g, ' ').toUpperCase()} (
                    {verResult.verification?.score}/100)
                  </div>
                  <p className="text-xs mt-1.5">{verResult.verification?.evaluation_notes}</p>
                </div>

                {verResult.verification?.verdict === 'verified' && verResult.found_report && (
                  <div className="p-4 rounded-xl border border-slate-200 bg-slate-50 text-xs space-y-1">
                    <p className="font-bold text-slate-900">Handoff Information Unlocked</p>
                    <p className="text-slate-700">
                      Finder: <strong>{verResult.found_report.reporter_name}</strong>{' '}
                      {verResult.found_report.reporter_email && `(${verResult.found_report.reporter_email})`}
                    </p>
                    {verResult.found_report.confidential_details && (
                      <p className="text-slate-600">
                        Verified Clues: {verResult.found_report.confidential_details}
                      </p>
                    )}
                  </div>
                )}

                <button
                  type="button"
                  onClick={() => setActiveMatch(null)}
                  className="w-full py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold cursor-pointer"
                >
                  Done
                </button>
              </div>
            ) : (
              <form onSubmit={handleSubmitVerification} className="mt-5 space-y-4">
                {(activeMatch.verification?.questions || []).map((q, idx) => (
                  <div key={q.id}>
                    <label className="block text-xs font-semibold text-slate-800 mb-1.5">
                      {idx + 1}. {q.question}
                    </label>
                    <textarea
                      rows={2}
                      required
                      value={answers[q.id] || ''}
                      onChange={(e) => setAnswers((p) => ({ ...p, [q.id]: e.target.value }))}
                      placeholder="Enter specific private details only the owner would know..."
                      className="w-full px-3.5 py-2 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600"
                    />
                  </div>
                ))}

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setActiveMatch(null)}
                    className="px-4 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-600 cursor-pointer"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={submitting}
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold cursor-pointer disabled:opacity-60"
                  >
                    {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
                    Submit for AI Verification
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}

      {/* Dispute Modal */}
      {disputeTarget && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4">
          <form
            onSubmit={handleSubmitDispute}
            className="bg-white rounded-2xl border border-slate-200 max-w-md w-full p-6 shadow-xl space-y-4"
          >
            <h3 className="text-lg font-bold text-slate-900">Flag Match / Raise Dispute</h3>
            <p className="text-xs text-slate-500">
              Explain why this match needs Campus Administrator review (e.g., multiple claimants, rejected verification appeal, or mismatched item).
            </p>
            {error && <p className="text-xs text-rose-600">{error}</p>}
            <textarea
              rows={3}
              required
              value={disputeReason}
              onChange={(e) => setDisputeReason(e.target.value)}
              placeholder="Describe the reason for admin review..."
              className="w-full px-3.5 py-2 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setDisputeTarget(null)}
                className="px-4 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-600 cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-4 py-2 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-xs font-semibold cursor-pointer"
              >
                {submitting ? 'Submitting...' : 'Submit to Admin'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
