import React, { useState } from 'react';
import {
  AlertCircle,
  Camera,
  CheckCircle2,
  GitBranch,
  Loader2,
  Lock,
  Sparkles,
  Upload,
} from 'lucide-react';
import { api } from '../api';
import { ConfidencePill } from './StatusBadge';

const CAMPUS_LOCATIONS = [
  'Main Library - 1st Floor',
  'Main Library - 3rd Floor',
  'Student Union Cafeteria',
  'Engineering Hall - Room 204',
  'Science Building - Atrium',
  'Campus Recreation Center',
  'North Dormitory Lobby',
  'Central Quad Lawn',
  'Auditorium & Arts Center',
];

export default function ReportFormView({ categories, onCreated, onNavigateMatches }) {
  const todayStr = new Date().toISOString().slice(0, 10);
  const [form, setForm] = useState({
    type: 'lost',
    item_name: '',
    category: categories[0] || 'Electronics',
    color: '',
    location: CAMPUS_LOCATIONS[0],
    customLocation: '',
    date: todayStr,
    time: '12:00',
    description: '',
    confidential_details: '',
  });
  const [imageFile, setImageFile] = useState(null);
  const [imagePreview, setImagePreview] = useState('');
  const [analyzing, setAnalyzing] = useState(false);
  const [aiPreview, setAiPreview] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);

  const handleField = (e) => {
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));
    setError('');
  };

  const handleImageSelect = (file) => {
    if (!file) return;
    setImageFile(file);
    setAiPreview(null);
    const reader = new FileReader();
    reader.onload = () => setImagePreview(reader.result);
    reader.readAsDataURL(file);
  };

  const runAiPreview = async () => {
    setError('');
    setAnalyzing(true);
    try {
      const fd = new FormData();
      if (imageFile) fd.append('image', imageFile);
      fd.append('item_name', form.item_name);
      fd.append('category', form.category);
      fd.append('color', form.color);
      fd.append('description', form.description);
      fd.append('confidential_details', form.confidential_details);

      const res = await api.analyzeImage(fd);
      setAiPreview(res.analysis);
      // Optionally autofill empty color/category if helpful
      if (!form.color && res.analysis?.primary_color && res.analysis.primary_color !== 'Unknown') {
        setForm((prev) => ({ ...prev, color: res.analysis.primary_color }));
      }
    } catch (err) {
      setError(err.message || 'AI image analysis failed.');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    setResult(null);

    const finalLocation = form.location === '__custom__' ? form.customLocation.trim() : form.location;
    if (!finalLocation) {
      setError('Please specify a campus location.');
      setSubmitting(false);
      return;
    }

    try {
      let res;
      if (imageFile) {
        const fd = new FormData();
        fd.append('type', form.type);
        fd.append('item_name', form.item_name);
        fd.append('category', form.category);
        fd.append('color', form.color || 'Unspecified');
        fd.append('location', finalLocation);
        fd.append('date', form.date);
        fd.append('time', form.time);
        fd.append('description', form.description);
        fd.append('confidential_details', form.confidential_details);
        fd.append('image', imageFile);
        res = await api.createReport(fd);
      } else {
        res = await api.createReport({
          type: form.type,
          item_name: form.item_name,
          category: form.category,
          color: form.color || 'Unspecified',
          location: finalLocation,
          date: form.date,
          time: form.time,
          description: form.description,
          confidential_details: form.confidential_details,
          ai_analysis: aiPreview || undefined,
        });
      }
      setResult(res);
      onCreated();
    } catch (err) {
      setError(err.message || 'Failed to submit report.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-xs">
        <h1 className="text-xl font-bold text-slate-900">Report a Lost or Found Item</h1>
        <p className="text-sm text-slate-500 mt-1">
          Submit item details and an optional photo. Our 7-step Agent Coordinator will analyze the image, scan campus reports, and initiate blind ownership verification.
        </p>

        {error && (
          <div className="mt-4 flex items-start gap-2.5 rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-sm text-rose-700">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 grid grid-cols-1 lg:grid-cols-5 gap-6">
          {/* Left Column: Image Upload + AI Intelligence */}
          <div className="lg:col-span-2 space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-2">
                Item Photo (Optional)
              </label>
              <label className="block border-2 border-dashed border-slate-300 hover:border-blue-400 rounded-2xl p-4 text-center cursor-pointer bg-slate-50/60 transition">
                <input
                  type="file"
                  accept="image/png,image/jpeg,image/webp,image/gif"
                  className="hidden"
                  onChange={(e) => handleImageSelect(e.target.files?.[0])}
                />
                {imagePreview ? (
                  <img
                    src={imagePreview}
                    alt="Preview"
                    className="w-full h-48 object-cover rounded-xl border border-slate-200"
                  />
                ) : (
                  <div className="py-8 flex flex-col items-center">
                    <div className="w-12 h-12 rounded-full bg-blue-50 text-blue-600 flex items-center justify-center mb-3">
                      <Upload className="w-5 h-5" />
                    </div>
                    <p className="text-sm font-semibold text-slate-700">Click to upload photo</p>
                    <p className="text-xs text-slate-400 mt-1">PNG, JPG, WEBP up to 8MB</p>
                  </div>
                )}
              </label>

              <button
                type="button"
                onClick={runAiPreview}
                disabled={analyzing || (!imageFile && !form.item_name && !form.description)}
                className="mt-3 w-full inline-flex items-center justify-center gap-2 py-2.5 px-3.5 rounded-xl bg-blue-50 hover:bg-blue-100 text-blue-700 border border-blue-200 text-xs font-semibold transition disabled:opacity-50 cursor-pointer"
              >
                {analyzing ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
                Analyze with AI Image Intelligence
              </button>
            </div>

            {aiPreview && (
              <div className="rounded-2xl border border-blue-200 bg-blue-50/50 p-4 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-xs font-bold text-blue-800">
                    <Camera className="w-4 h-4" />
                    AI Visual Intelligence
                  </span>
                  <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-white text-blue-700 border border-blue-200">
                    Consistency: {aiPreview.description_consistency_score}%
                  </span>
                </div>
                <div className="text-xs text-slate-700 space-y-1">
                  <p>
                    <span className="font-semibold">Category:</span> {aiPreview.detected_category}
                  </p>
                  <p>
                    <span className="font-semibold">Primary Color:</span> {aiPreview.primary_color}
                  </p>
                  {aiPreview.shape_and_form && (
                    <p>
                      <span className="font-semibold">Form:</span> {aiPreview.shape_and_form}
                    </p>
                  )}
                  {aiPreview.consistency_notes && (
                    <p className="text-slate-600 italic pt-1">{aiPreview.consistency_notes}</p>
                  )}
                </div>
                {aiPreview.distinguishing_features?.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {aiPreview.distinguishing_features.map((feat, i) => (
                      <span
                        key={i}
                        className="px-2 py-0.5 rounded-md bg-white border border-blue-100 text-[11px] text-slate-700"
                      >
                        {feat}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Right Column: Report Metadata */}
          <div className="lg:col-span-3 space-y-4">
            <div className="flex rounded-xl bg-slate-100 p-1">
              {[
                { key: 'lost', label: 'I Lost an Item' },
                { key: 'found', label: 'I Found an Item' },
              ].map((opt) => (
                <button
                  key={opt.key}
                  type="button"
                  onClick={() => setForm((prev) => ({ ...prev, type: opt.key }))}
                  className={`flex-1 py-2 text-sm font-semibold rounded-lg transition cursor-pointer ${
                    form.type === opt.key ? 'bg-white text-blue-600 shadow-xs' : 'text-slate-600'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">
                  Item Name *
                </label>
                <input
                  type="text"
                  name="item_name"
                  required
                  value={form.item_name}
                  onChange={handleField}
                  placeholder="e.g., Apple AirPods Pro 2"
                  className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">
                  Category *
                </label>
                <select
                  name="category"
                  value={form.category}
                  onChange={handleField}
                  className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600"
                >
                  {categories.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">
                  Color *
                </label>
                <input
                  type="text"
                  name="color"
                  required
                  value={form.color}
                  onChange={handleField}
                  placeholder="e.g., Navy Blue"
                  className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">
                  Date *
                </label>
                <input
                  type="date"
                  name="date"
                  required
                  value={form.date}
                  onChange={handleField}
                  className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">
                  Time
                </label>
                <input
                  type="time"
                  name="time"
                  value={form.time}
                  onChange={handleField}
                  className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">
                Campus Location *
              </label>
              <select
                name="location"
                value={form.location}
                onChange={handleField}
                className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600"
              >
                {CAMPUS_LOCATIONS.map((loc) => (
                  <option key={loc} value={loc}>
                    {loc}
                  </option>
                ))}
                <option value="__custom__">Other Campus Location...</option>
              </select>
              {form.location === '__custom__' && (
                <input
                  type="text"
                  name="customLocation"
                  required
                  value={form.customLocation}
                  onChange={handleField}
                  placeholder="Enter building / room / outdoor spot"
                  className="mt-2 w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600"
                />
              )}
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">
                Public Description *
              </label>
              <textarea
                name="description"
                rows={3}
                required
                value={form.description}
                onChange={handleField}
                placeholder="Describe visible appearance, brand, case, and where it was last seen or found..."
                className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600"
              />
            </div>

            <div>
              <label className="flex items-center gap-1.5 text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">
                <Lock className="w-3.5 h-3.5 text-blue-600" />
                Confidential Identifying Details (Protected)
              </label>
              <textarea
                name="confidential_details"
                rows={2}
                value={form.confidential_details}
                onChange={handleField}
                placeholder="Private clues used ONLY for blind ownership verification (e.g., sticker inside cover, lockscreen, contents, initials)..."
                className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-blue-200 bg-blue-50/30 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600"
              />
              <p className="text-[11px] text-slate-500 mt-1">
                Never displayed publicly on found reports before ownership verification passes.
              </p>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-3 px-4 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold text-sm shadow-sm transition flex items-center justify-center gap-2 disabled:opacity-60 cursor-pointer"
            >
              {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
              Submit Report &amp; Run AI Coordinator
            </button>
          </div>
        </form>
      </div>

      {/* Live Coordinator Workflow Result */}
      {result && (
        <div className="bg-white rounded-2xl border border-emerald-200 p-6 shadow-xs space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="w-6 h-6 text-emerald-600" />
              <div>
                <h2 className="text-lg font-bold text-slate-900">Report Submitted &amp; Processed</h2>
                <p className="text-xs text-slate-500">
                  Report ID: <span className="font-mono">{result.report.id}</span>
                </p>
              </div>
            </div>
            {result.matches?.length > 0 && (
              <button
                type="button"
                onClick={onNavigateMatches}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold cursor-pointer"
              >
                <Sparkles className="w-4 h-4" />
                Review {result.matches.length} Match(es) &amp; Verify
              </button>
            )}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1.5 mb-3">
                <GitBranch className="w-4 h-4 text-blue-600" />
                7-Step Agent Coordinator Execution
              </h3>
              <div className="space-y-2.5">
                {result.workflow?.steps?.map((s) => (
                  <div key={s.step_number} className="flex items-start gap-2.5 text-xs">
                    <span
                      className={`w-5 h-5 rounded-full flex items-center justify-center font-bold shrink-0 ${
                        s.status === 'completed'
                          ? 'bg-emerald-100 text-emerald-700'
                          : 'bg-slate-100 text-slate-500'
                      }`}
                    >
                      {s.step_number}
                    </span>
                    <div>
                      <p className="font-semibold text-slate-800">{s.name}</p>
                      <p className="text-slate-500">{s.detail}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-3">
                Candidate Matches Discovered
              </h3>
              {result.matches?.length > 0 ? (
                <div className="space-y-2.5">
                  {result.matches.map((m) => (
                    <div key={m.id} className="p-3.5 rounded-xl border border-blue-200 bg-blue-50/40">
                      <div className="flex items-center justify-between">
                        <ConfidencePill score={m.confidence_score} />
                        <span className="text-[11px] font-medium text-slate-500 uppercase">{m.status.replace(/_/g, ' ')}</span>
                      </div>
                      <p className="text-xs text-slate-700 mt-2">{m.rationale}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="p-4 rounded-xl border border-slate-200 bg-slate-50 text-xs text-slate-600">
                  No matching opposite-type reports crossed the 45% confidence threshold yet. You will be notified automatically as soon as a matching item is reported.
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
