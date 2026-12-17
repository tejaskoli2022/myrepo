import React, { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Copy,
  Download,
  Loader2,
  LocateFixed,
  MapPin,
  Mic,
  MicOff,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
} from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../../api';
import { CivicMap } from '../../components/ui/CivicMap';
import { Card, PriorityBadge } from '../../components/ui/Primitives';
import { useAuth } from '../../context/AuthContext';
import type { ComplaintDetail, DuplicateMatch, PreviewIntelligence } from '../../types';

const DRAFT_KEY = 'civicflow_report_draft_v2';

const QUICK_EXAMPLES = [
  'There is a deep pothole near the school gate on MG Road causing bikes to skid since yesterday.',
  'Tap water has not reached our lane in Bandra West for three days.',
  'Kal se hamare area mein paani nahi aa raha hai.',
  'आमच्या परिसरात कचरा उचलला जात नाही.',
];

export const ReportIssueWizard: React.FC = () => {
  const [searchParams] = useSearchParams();
  const { systemInfo } = useAuth();
  const categoryHint = searchParams.get('hint');

  const [step, setStep] = useState<1 | 2 | 3 | 4>(1);
  const [text, setText] = useState<string>(() => {
    try {
      const saved = localStorage.getItem(DRAFT_KEY);
      return saved ? JSON.parse(saved).text || '' : '';
    } catch {
      return '';
    }
  });
  const [ward, setWard] = useState<string>(() => {
    try {
      const saved = localStorage.getItem(DRAFT_KEY);
      return saved ? JSON.parse(saved).ward || '' : '';
    } catch {
      return '';
    }
  });
  const [addressText, setAddressText] = useState('');
  const [pin, setPin] = useState<{ lat: number; lon: number }>({ lat: 19.076, lon: 72.8777 });
  const [pinModified, setPinModified] = useState(false);
  const [files, setFiles] = useState<{ file: File; previewUrl: string; desc: string }[]>([]);
  const [speechLang, setSpeechLang] = useState<'en-IN' | 'hi-IN' | 'mr-IN'>('en-IN');
  const [recording, setRecording] = useState(false);
  const recognitionRef = useRef<unknown>(null);

  const [preview, setPreview] = useState<PreviewIntelligence | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [showProbDetails, setShowProbDetails] = useState(false);

  const [duplicates, setDuplicates] = useState<DuplicateMatch[]>([]);
  const [dupLoading, setDupLoading] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState<ComplaintDetail | null>(null);
  const [copied, setCopied] = useState(false);

  // Automatic draft recovery within session
  useEffect(() => {
    localStorage.setItem(DRAFT_KEY, JSON.stringify({ text, ward }));
  }, [text, ward]);

  // Debounced live prediction preview from actual backend ML logic
  useEffect(() => {
    if (text.trim().length < 10) {
      setPreview(null);
      return;
    }
    const timer = window.setTimeout(async () => {
      setPreviewLoading(true);
      try {
        const res = await api.previewComplaint(text);
        setPreview(res);
      } catch {
        setPreview(null);
      } finally {
        setPreviewLoading(false);
      }
    }, 380);
    return () => window.clearTimeout(timer);
  }, [text]);

  const toggleVoiceInput = () => {
    const SpeechRec =
      (window as unknown as { SpeechRecognition?: unknown; webkitSpeechRecognition?: unknown }).SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: unknown }).webkitSpeechRecognition;

    if (!SpeechRec) {
      toast.error('Browser speech recognition is unavailable here. Please type your complaint.');
      return;
    }

    if (recording && recognitionRef.current) {
      (recognitionRef.current as { stop: () => void }).stop();
      setRecording(false);
      return;
    }

    try {
      const rec = new (SpeechRec as new () => {
        lang: string;
        interimResults: boolean;
        continuous: boolean;
        onresult: (ev: { results: ArrayLike<{ 0: { transcript: string } }> }) => void;
        onerror: () => void;
        onend: () => void;
        start: () => void;
      })();
      rec.lang = speechLang;
      rec.interimResults = false;
      rec.continuous = true;
      rec.onresult = (ev) => {
        const parts: string[] = [];
        for (let i = 0; i < ev.results.length; i++) {
          parts.push(ev.results[i][0].transcript);
        }
        setText((prev) => `${prev ? prev.trim() + ' ' : ''}${parts.join(' ')}`.trim());
      };
      rec.onerror = () => {
        setRecording(false);
        toast.error('Microphone permission denied or speech service unavailable.');
      };
      rec.onend = () => setRecording(false);
      recognitionRef.current = rec;
      rec.start();
      setRecording(true);
    } catch {
      setRecording(false);
      toast.error('Could not start voice recording.');
    }
  };

  const handleDetectLocation = () => {
    if (!navigator.geolocation) {
      toast.error('Geolocation is not supported in this browser; please use the map or manual address.');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setPin({
          lat: Number(pos.coords.latitude.toFixed(5)),
          lon: Number(pos.coords.longitude.toFixed(5)),
        });
        setPinModified(true);
        toast.success('Current location pinned on map.');
      },
      () => toast.error('Location permission denied. You can click the map or enter an address manually.')
    );
  };

  const handleAddFiles = (fileList: FileList | null) => {
    if (!fileList) return;
    const next: { file: File; previewUrl: string; desc: string }[] = [];
    Array.from(fileList).forEach((f) => {
      if (!['image/jpeg', 'image/png', 'image/webp'].includes(f.type)) {
        toast.error(`${f.name}: Only JPEG, PNG, or WEBP images are allowed.`);
        return;
      }
      if (f.size > 5 * 1024 * 1024) {
        toast.error(`${f.name}: Exceeds 5 MB size limit.`);
        return;
      }
      next.push({ file: f, previewUrl: URL.createObjectURL(f), desc: '' });
    });
    setFiles((prev) => [...prev, ...next].slice(0, 4));
  };

  const goToStep3 = async () => {
    setStep(3);
    setDupLoading(true);
    try {
      const matches = await api.checkDuplicates({
        complaint_text: text,
        area_or_ward: ward || null,
        latitude: pinModified ? pin.lat : null,
        longitude: pinModified ? pin.lon : null,
        department_hint: preview?.ml_preview?.suggested_department ?? categoryHint,
      });
      setDuplicates(matches);
    } catch {
      setDuplicates([]);
    } finally {
      setDupLoading(false);
    }
  };

  const handleSubmitFinal = async () => {
    if (submitting) return;
    setSubmitting(true);
    try {
      const created = await api.submitComplaint({
        complaint_text: text,
        area_or_ward: ward || null,
        address_text: addressText || null,
        latitude: pinModified ? pin.lat : null,
        longitude: pinModified ? pin.lon : null,
        source_channel: 'Web Portal',
        is_public: true,
      });

      for (const item of files) {
        await api.uploadAttachment(created.complaint_id, item.file, 'evidence', item.desc);
      }

      const fresh = await api.submitComplaint({
        complaint_text: text,
      }).catch(() => null);
      void fresh;

      localStorage.removeItem(DRAFT_KEY);
      setSubmitted(created);
      toast.success(`Grievance submitted: ${created.complaint_id}`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Submission failed.');
    } finally {
      setSubmitting(false);
    }
  };

  if (submitted) {
    return (
      <div className="max-w-2xl mx-auto px-4 py-10">
        <Card className="p-8 space-y-6 text-center">
          <div className="w-14 h-14 rounded-full bg-emerald-100 dark:bg-emerald-950/60 text-emerald-600 flex items-center justify-center mx-auto">
            <CheckCircle2 className="w-8 h-8" />
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-[var(--cf-teal)]">
              Complaint Logged Successfully
            </div>
            <h1 className="text-2xl font-bold mt-1 mono-num">{submitted.complaint_id}</h1>
            <p className="text-sm text-[var(--cf-text-muted)] mt-1">
              {submitted.assigned_department
                ? `Routed to ${submitted.assigned_department}.`
                : 'Your report has been queued for officer triage to confirm the appropriate department.'}
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-left">
            <div className="rounded-lg border border-[var(--cf-border)] p-3">
              <div className="text-[11px] text-[var(--cf-text-muted)]">Department</div>
              <div className="text-sm font-semibold mt-0.5">{submitted.assigned_department ?? 'Pending Officer Review'}</div>
            </div>
            <div className="rounded-lg border border-[var(--cf-border)] p-3">
              <div className="text-[11px] text-[var(--cf-text-muted)]">Priority</div>
              <div className="mt-1"><PriorityBadge priority={submitted.priority} /></div>
            </div>
            <div className="rounded-lg border border-[var(--cf-border)] p-3">
              <div className="text-[11px] text-[var(--cf-text-muted)]">Next Expected Action</div>
              <div className="text-xs font-medium mt-0.5">
                {submitted.assigned_department ? 'Department inspection & field update' : 'Intake officer review'}
              </div>
            </div>
          </div>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-4 pt-2">
            <img
              src={`/api/complaints/${encodeURIComponent(submitted.complaint_id)}/qr`}
              alt={`QR code for ${submitted.complaint_id}`}
              className="w-24 h-24 rounded-lg border border-[var(--cf-border)] bg-white p-1"
            />
            <div className="flex flex-wrap justify-center gap-2.5">
              <button
                type="button"
                onClick={() => {
                  navigator.clipboard?.writeText(submitted.complaint_id);
                  setCopied(true);
                  toast.success('Reference ID copied');
                  setTimeout(() => setCopied(false), 1800);
                }}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-[var(--cf-border)] text-xs font-semibold cursor-pointer"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                Copy Reference
              </button>
              <a
                href={`/api/complaints/${encodeURIComponent(submitted.complaint_id)}/receipt.pdf`}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-[var(--cf-border)] text-xs font-semibold"
              >
                <Download className="w-3.5 h-3.5" />
                PDF Receipt
              </a>
              <Link
                to={`/track?id=${encodeURIComponent(submitted.complaint_id)}&token=${encodeURIComponent(submitted.tracking_token || '')}`}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[var(--cf-blue)] text-white text-xs font-semibold"
              >
                Track Complaint →
              </Link>
            </div>
          </div>
        </Card>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Report a Civic Issue</h1>
          <p className="text-sm text-[var(--cf-text-muted)]">
            {categoryHint ? `Selected category hint: ${categoryHint} (our router verifies from your description).` : 'Complete the four guided steps below.'}
          </p>
        </div>
        <div className="flex items-center gap-1.5 text-xs font-medium">
          {[1, 2, 3, 4].map((num) => (
            <div
              key={num}
              className={`px-3 py-1 rounded-full border mono-num ${
                step === num
                  ? 'bg-[var(--cf-blue)] text-white border-[var(--cf-blue)]'
                  : step > num
                    ? 'bg-teal-50 text-teal-700 border-teal-200 dark:bg-teal-950/60 dark:text-teal-300'
                    : 'border-[var(--cf-border)] text-[var(--cf-text-muted)]'
              }`}
            >
              Step {num}
            </div>
          ))}
        </div>
      </div>

      {/* STEP 1 */}
      {step === 1 && (
        <Card className="p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-semibold">1. Describe the issue</h2>
            <div className="flex items-center gap-2">
              <select
                aria-label="Voice input language"
                value={speechLang}
                onChange={(e) => setSpeechLang(e.target.value as 'en-IN' | 'hi-IN' | 'mr-IN')}
                className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2 py-1 text-xs"
              >
                <option value="en-IN">Voice: English</option>
                <option value="hi-IN">Voice: हिंदी</option>
                <option value="mr-IN">Voice: मराठी</option>
              </select>
              <button
                type="button"
                onClick={toggleVoiceInput}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border cursor-pointer ${
                  recording
                    ? 'bg-red-600 text-white border-red-600'
                    : 'border-[var(--cf-border)] hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                {recording ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
                {recording ? 'Stop Recording' : 'Voice Input'}
              </button>
            </div>
          </div>

          <p className="text-[11px] text-[var(--cf-text-muted)]">
            Optional browser speech recognition may send audio to your browser vendor&apos;s speech service. Text entry is always available.
          </p>

          <div>
            <textarea
              rows={5}
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Describe what happened, where it is located, and since when..."
              className="w-full rounded-xl border border-[var(--cf-border)] bg-[var(--cf-bg)] p-3.5 text-sm focus:outline-none focus:ring-2 focus:ring-[var(--cf-blue)]/40"
            />
            <div className="flex flex-wrap justify-between items-center gap-2 text-xs text-[var(--cf-text-muted)] mt-1.5">
              <span>Draft auto-saved locally.</span>
              <span className="mono-num">{text.length} / 2000 characters</span>
            </div>
          </div>

          <div className="flex flex-wrap gap-1.5">
            {QUICK_EXAMPLES.map((ex, i) => (
              <button
                key={i}
                type="button"
                onClick={() => setText(ex)}
                className="text-[11px] px-2.5 py-1 rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface-subtle)] hover:border-[var(--cf-blue)] cursor-pointer truncate max-w-xs"
              >
                Try: {ex}
              </button>
            ))}
          </div>

          {/* Live Completeness, PII Warning & Prediction Assistant */}
          {previewLoading && (
            <div className="text-xs text-[var(--cf-text-muted)] flex items-center gap-2">
              <Loader2 className="w-3.5 h-3.5 animate-spin" /> Analyzing description...
            </div>
          )}

          {preview && (
            <div className="space-y-3 pt-1">
              {preview.pii_detected.length > 0 && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 dark:bg-amber-950/30 p-3 text-xs text-amber-800 dark:text-amber-200 flex items-start gap-2">
                  <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>
                    Personal info detected ({preview.pii_detected.join(', ')}). CivicFlow automatically masks these identifiers before saving.
                  </span>
                </div>
              )}

              {preview.emergency_guidance && (
                <div className="rounded-lg border border-red-200 bg-red-50 dark:bg-red-950/30 p-3 text-xs text-red-800 dark:text-red-200 flex items-start gap-2">
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{preview.emergency_guidance}</span>
                </div>
              )}

              {preview.completeness_suggestions.length > 0 && (
                <div className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface-subtle)] p-3 text-xs space-y-1">
                  <div className="font-semibold">Helpful additions:</div>
                  <ul className="list-disc pl-4 text-[var(--cf-text-muted)] space-y-0.5">
                    {preview.completeness_suggestions.map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ul>
                </div>
              )}

              {preview.ml_preview && (
                <div className="rounded-xl border border-blue-200 dark:border-blue-900 bg-blue-50/50 dark:bg-blue-950/30 p-4 space-y-2 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold flex items-center gap-1.5 text-[var(--cf-blue)]">
                      <Sparkles className="w-3.5 h-3.5" />
                      Smart Routing Preview
                    </span>
                    <PriorityBadge priority={preview.priority} />
                  </div>
                  {preview.ml_preview.available ? (
                    <>
                      <p className="text-sm font-medium">{preview.ml_preview.guidance_message}</p>
                      <div className="flex flex-wrap gap-3 text-[var(--cf-text-muted)]">
                        <span>
                          Recommendation:{' '}
                          <strong>{preview.ml_preview.automatic_routing ? 'Automatic routing' : 'Officer review'}</strong>
                        </span>
                        {preview.ml_preview.relevant_terms && preview.ml_preview.relevant_terms.length > 0 && (
                          <span>Relevant terms: {preview.ml_preview.relevant_terms.join(', ')}</span>
                        )}
                      </div>
                      <button
                        type="button"
                        onClick={() => setShowProbDetails((s) => !s)}
                        className="text-[11px] text-[var(--cf-blue)] hover:underline cursor-pointer"
                      >
                        {showProbDetails ? 'Hide confidence details' : 'Show detailed explanation'}
                      </button>
                      {showProbDetails && preview.ml_preview.class_scores && (
                        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-1">
                          {Object.entries(preview.ml_preview.class_scores).slice(0, 4).map(([dept, sc]) => (
                            <div key={dept} className="rounded border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2 py-1">
                              <div className="truncate font-medium">{dept}</div>
                              <div className="mono-num text-[var(--cf-text-muted)]">{(sc * 100).toFixed(1)}%</div>
                            </div>
                          ))}
                        </div>
                      )}
                    </>
                  ) : (
                    <p className="text-xs">{preview.ml_preview.guidance_message}</p>
                  )}
                </div>
              )}
            </div>
          )}

          <div className="flex justify-end pt-2">
            <button
              type="button"
              disabled={text.trim().length < 8}
              onClick={() => setStep(2)}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[var(--cf-blue)] text-white text-sm font-semibold disabled:opacity-50 cursor-pointer"
            >
              Continue to Location & Evidence
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </Card>
      )}

      {/* STEP 2 */}
      {step === 2 && (
        <Card className="p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold">2. Location and evidence (Mumbai Demonstration Map)</h2>
              <p className="text-xs text-[var(--cf-text-muted)]">
                Click on the map to drop a pin, detect GPS location, or enter ward/address manually.
              </p>
            </div>
            <button
              type="button"
              onClick={handleDetectLocation}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[var(--cf-border)] text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
            >
              <LocateFixed className="w-3.5 h-3.5 text-[var(--cf-blue)]" />
              Detect Current Location
            </button>
          </div>

          <CivicMap
            center={[pin.lat, pin.lon]}
            zoom={12}
            interactivePin={pin}
            onPickLocation={(lat, lon) => {
              setPin({ lat, lon });
              setPinModified(true);
            }}
            heightClass="h-64"
          />

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-medium mb-1">Ward (Optional)</label>
              <select
                value={ward}
                onChange={(e) => setWard(e.target.value)}
                className="w-full rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-3 py-2 text-sm"
              >
                <option value="">Select Ward</option>
                {(systemInfo?.wards ?? []).map((w) => (
                  <option key={w} value={w}>{w}</option>
                ))}
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="block text-xs font-medium mb-1">Manual Landmark / Street Address</label>
              <input
                type="text"
                value={addressText}
                onChange={(e) => setAddressText(e.target.value)}
                placeholder="e.g., Outside Bandra West Station Road"
                className="w-full rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4 text-xs">
            <div>
              <label className="block text-[var(--cf-text-muted)] mb-1">Latitude</label>
              <input
                type="number"
                step="0.0001"
                value={pin.lat}
                onChange={(e) => {
                  setPin((p) => ({ ...p, lat: Number(e.target.value) }));
                  setPinModified(true);
                }}
                className="w-full rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] px-3 py-1.5 mono-num"
              />
            </div>
            <div>
              <label className="block text-[var(--cf-text-muted)] mb-1">Longitude</label>
              <input
                type="number"
                step="0.0001"
                value={pin.lon}
                onChange={(e) => {
                  setPin((p) => ({ ...p, lon: Number(e.target.value) }));
                  setPinModified(true);
                }}
                className="w-full rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] px-3 py-1.5 mono-num"
              />
            </div>
          </div>

          {/* Drag-and-drop Photo Upload */}
          <div>
            <label className="block text-xs font-medium mb-1.5">Evidence Photographs (Optional, JPEG/PNG/WEBP ≤ 5MB)</label>
            <div
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                handleAddFiles(e.dataTransfer.files);
              }}
              className="rounded-xl border-2 border-dashed border-[var(--cf-border)] p-5 text-center hover:border-[var(--cf-blue)] transition"
            >
              <Upload className="w-6 h-6 text-[var(--cf-text-muted)] mx-auto mb-2" />
              <p className="text-xs text-[var(--cf-text-muted)]">
                Drag and drop photos here, or{' '}
                <label className="text-[var(--cf-blue)] font-semibold cursor-pointer hover:underline">
                  browse files
                  <input
                    type="file"
                    multiple
                    accept="image/jpeg,image/png,image/webp"
                    onChange={(e) => handleAddFiles(e.target.files)}
                    className="hidden"
                  />
                </label>
              </p>
            </div>
            {files.length > 0 && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mt-3">
                {files.map((item, idx) => (
                  <div key={idx} className="flex items-center gap-3 rounded-lg border border-[var(--cf-border)] p-2">
                    <img src={item.previewUrl} alt="Evidence preview" className="w-14 h-14 object-cover rounded" />
                    <div className="flex-1 min-w-0">
                      <div className="text-xs font-medium truncate">{item.file.name}</div>
                      <input
                        type="text"
                        placeholder="Optional caption..."
                        value={item.desc}
                        onChange={(e) =>
                          setFiles((prev) =>
                            prev.map((p, i) => (i === idx ? { ...p, desc: e.target.value } : p))
                          )
                        }
                        className="mt-1 w-full text-xs border border-[var(--cf-border)] rounded px-2 py-1 bg-transparent"
                      />
                    </div>
                    <button
                      type="button"
                      onClick={() => setFiles((prev) => prev.filter((_, i) => i !== idx))}
                      aria-label="Remove photo"
                      className="p-1.5 text-red-600 hover:bg-red-50 rounded cursor-pointer"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="flex justify-between pt-2">
            <button
              type="button"
              onClick={() => setStep(1)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-[var(--cf-border)] text-sm font-medium cursor-pointer"
            >
              <ChevronLeft className="w-4 h-4" /> Back
            </button>
            <button
              type="button"
              onClick={goToStep3}
              className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-xl bg-[var(--cf-blue)] text-white text-sm font-semibold cursor-pointer"
            >
              Check Similar Issues <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </Card>
      )}

      {/* STEP 3 */}
      {step === 3 && (
        <Card className="p-6 space-y-5">
          <div>
            <h2 className="text-base font-semibold">3. Similar complaint check</h2>
            <p className="text-xs text-[var(--cf-text-muted)]">
              Before creating a new record, review nearby or semantically similar public reports. You may support an existing case or continue submitting separately.
            </p>
          </div>

          {dupLoading ? (
            <div className="py-8 text-center text-sm text-[var(--cf-text-muted)] flex items-center justify-center gap-2">
              <Loader2 className="w-4 h-4 animate-spin" /> Checking semantic & nearby matches...
            </div>
          ) : duplicates.length === 0 ? (
            <div className="rounded-xl border border-[var(--cf-border)] bg-[var(--cf-surface-subtle)] p-6 text-center text-sm text-[var(--cf-text-muted)]">
              No similar active complaints found nearby. You can proceed to review and submit.
            </div>
          ) : (
            <div className="space-y-3">
              {duplicates.map((d) => (
                <div key={d.complaint_id} className="rounded-xl border border-[var(--cf-border)] p-4 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-bold mono-num text-[var(--cf-blue)]">{d.complaint_id}</span>
                    <span className="text-xs font-medium text-[var(--cf-text-muted)]">
                      {d.department ?? 'Pending'} · {d.status} · {d.support_count} affected residents
                    </span>
                  </div>
                  <p className="text-sm">{d.summary}</p>
                  <div className="flex flex-wrap gap-1.5">
                    {d.matching_reasons.map((r, i) => (
                      <span key={i} className="text-[11px] px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[var(--cf-text-muted)]">
                        {r}
                      </span>
                    ))}
                  </div>
                  <div className="flex flex-wrap gap-2 pt-1">
                    <button
                      type="button"
                      onClick={async () => {
                        await api.supportCommunityIssue(d.complaint_id, 'AFFECTED');
                        toast.success(`Recorded your support on ${d.complaint_id}`);
                      }}
                      className="px-3 py-1.5 rounded-lg bg-[var(--cf-teal)] text-white text-xs font-medium cursor-pointer"
                    >
                      Confirm I am also affected
                    </button>
                    <Link
                      to={`/track?id=${encodeURIComponent(d.complaint_id)}`}
                      className="px-3 py-1.5 rounded-lg border border-[var(--cf-border)] text-xs font-medium"
                    >
                      Follow existing complaint
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="flex justify-between pt-2">
            <button
              type="button"
              onClick={() => setStep(2)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-[var(--cf-border)] text-sm font-medium cursor-pointer"
            >
              <ChevronLeft className="w-4 h-4" /> Back
            </button>
            <button
              type="button"
              onClick={() => setStep(4)}
              className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-xl bg-[var(--cf-blue)] text-white text-sm font-semibold cursor-pointer"
            >
              Continue with Separate Complaint <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </Card>
      )}

      {/* STEP 4 */}
      {step === 4 && (
        <Card className="p-6 space-y-5">
          <h2 className="text-base font-semibold">4. Review and submit</h2>

          <div className="space-y-3 text-sm">
            <div className="rounded-xl border border-[var(--cf-border)] bg-[var(--cf-surface-subtle)] p-4">
              <div className="flex justify-between items-center mb-1">
                <span className="text-xs font-semibold text-[var(--cf-text-muted)]">DESCRIPTION</span>
                <button type="button" onClick={() => setStep(1)} className="text-xs text-[var(--cf-blue)] hover:underline cursor-pointer">
                  Edit
                </button>
              </div>
              <p>{preview?.redacted_preview || text}</p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="rounded-xl border border-[var(--cf-border)] p-4">
                <div className="flex justify-between items-center mb-1">
                  <span className="text-xs font-semibold text-[var(--cf-text-muted)]">LOCATION & EVIDENCE</span>
                  <button type="button" onClick={() => setStep(2)} className="text-xs text-[var(--cf-blue)] hover:underline cursor-pointer">
                    Edit
                  </button>
                </div>
                <div className="flex items-center gap-1.5 text-xs">
                  <MapPin className="w-3.5 h-3.5 text-[var(--cf-teal)]" />
                  <span>{ward || 'Unspecified Ward'} {addressText ? `· ${addressText}` : ''}</span>
                </div>
                <div className="text-xs text-[var(--cf-text-muted)] mt-1">
                  {files.length} photo(s) attached
                </div>
              </div>

              <div className="rounded-xl border border-[var(--cf-border)] p-4">
                <span className="text-xs font-semibold text-[var(--cf-text-muted)] block mb-1">ROUTING & PRIORITY</span>
                <div className="text-xs space-y-1">
                  <div>
                    Department:{' '}
                    <strong>
                      {preview?.ml_preview?.automatic_routing
                        ? preview.ml_preview.suggested_department
                        : 'Officer Triage Review'}
                    </strong>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span>Priority:</span>
                    <PriorityBadge priority={preview?.priority ?? 'Medium'} />
                  </div>
                </div>
              </div>
            </div>

            <div className="rounded-lg border border-[var(--cf-border)] p-3 text-xs text-[var(--cf-text-muted)]">
              <strong>Privacy Notice:</strong> Direct identifiers are stripped automatically. Approximate ward coordinates may appear on the public Community Issues board without personal details.
            </div>
          </div>

          <div className="flex justify-between pt-2">
            <button
              type="button"
              onClick={() => setStep(3)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-[var(--cf-border)] text-sm font-medium cursor-pointer"
            >
              <ChevronLeft className="w-4 h-4" /> Back
            </button>
            <button
              type="button"
              disabled={submitting}
              onClick={handleSubmitFinal}
              className="inline-flex items-center gap-2 px-6 py-2.5 rounded-xl bg-[var(--cf-teal)] text-white text-sm font-semibold disabled:opacity-60 cursor-pointer"
            >
              {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
              {submitting ? 'Submitting...' : 'Submit Grievance'}
            </button>
          </div>
        </Card>
      )}
    </div>
  );
};
