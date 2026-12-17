import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Building2,
  CheckCircle2,
  Construction,
  Droplets,
  HeartPulse,
  Lightbulb,
  Search,
  Sparkles,
  Trash2,
  Waves,
} from 'lucide-react';
import { api } from '../../api';
import { CitySkylineIllustration } from '../../components/BrandAssets';
import { AnimatedCounter, Card } from '../../components/ui/Primitives';
import { UI_COPY, useTheme } from '../../context/ThemeContext';
import type { PublicStats } from '../../types';

const CATEGORIES = [
  {
    name: 'Roads',
    title: 'Roads and potholes',
    desc: 'Potholes, broken footpaths, damaged speed breakers, faded crossings.',
    icon: <Construction className="w-5 h-5 text-blue-600" />,
  },
  {
    name: 'Water Supply',
    title: 'Water supply',
    desc: 'No tap supply, low pressure, leaking pipelines, muddy drinking water.',
    icon: <Droplets className="w-5 h-5 text-sky-600" />,
  },
  {
    name: 'Electricity',
    title: 'Electricity',
    desc: 'Streetlight outages, sparking transformers, voltage drops, hanging wires.',
    icon: <Lightbulb className="w-5 h-5 text-amber-600" />,
  },
  {
    name: 'Sanitation',
    title: 'Waste management',
    desc: 'Overflowing community bins, missed waste vans, street sweeping, toilets.',
    icon: <Trash2 className="w-5 h-5 text-emerald-600" />,
  },
  {
    name: 'Drainage',
    title: 'Drainage',
    desc: 'Blocked storm drains, uncovered manholes, sewer backflow, waterlogging.',
    icon: <Waves className="w-5 h-5 text-teal-600" />,
  },
  {
    name: 'Public Health',
    title: 'Public health',
    desc: 'Clinic medicine stock, mosquito fogging, food hygiene, stray rabies care.',
    icon: <HeartPulse className="w-5 h-5 text-rose-600" />,
  },
  {
    name: 'Others',
    title: 'Other civic issues',
    desc: 'Parks, late-night noise, encroachments, civic records, public seating.',
    icon: <Building2 className="w-5 h-5 text-slate-600" />,
  },
];

export const HomePage: React.FC = () => {
  const { language } = useTheme();
  const copy = UI_COPY[language];
  const navigate = useNavigate();
  const [quickId, setQuickId] = useState('');
  const [stats, setStats] = useState<PublicStats | null>(null);

  useEffect(() => {
    api.getPublicStats().then(setStats).catch(() => {});
  }, []);

  const handleQuickTrack = (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickId.trim()) return;
    navigate(`/track?id=${encodeURIComponent(quickId.trim().toUpperCase())}`);
  };

  return (
    <div className="space-y-14 pb-14">
      {/* Hero Section */}
      <section className="border-b border-[var(--cf-border)] bg-[var(--cf-surface)]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-12 lg:py-16 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-6 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-50 dark:bg-blue-950/60 border border-blue-200 dark:border-blue-800 text-xs font-medium text-[var(--cf-blue)]">
              <Sparkles className="w-3.5 h-3.5" />
              Intelligent Civic Triage & Transparent Tracking
            </div>
            <h1 className="text-3xl sm:text-5xl font-bold tracking-tight text-[var(--cf-text)]">
              {copy.heroTitle}
            </h1>
            <p className="text-base sm:text-lg text-[var(--cf-text-muted)] max-w-xl">
              {copy.heroSub}
            </p>

            <div className="flex flex-wrap gap-3">
              <Link
                to="/report"
                className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-[var(--cf-blue)] text-white text-sm font-semibold shadow-sm hover:opacity-95 transition"
              >
                {copy.reportCta}
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                to="/track"
                className="inline-flex items-center gap-2 px-5 py-3 rounded-xl border border-[var(--cf-border)] bg-[var(--cf-surface)] text-sm font-semibold hover:bg-slate-50 dark:hover:bg-slate-800 transition"
              >
                {copy.trackCta}
              </Link>
            </div>

            <form onSubmit={handleQuickTrack} className="pt-2 max-w-md">
              <label htmlFor="hero-track-input" className="block text-xs font-medium text-[var(--cf-text-muted)] mb-1.5">
                Quick complaint lookup
              </label>
              <div className="flex gap-2">
                <div className="flex-1 flex items-center gap-2 rounded-xl border border-[var(--cf-border)] bg-[var(--cf-bg)] px-3 py-2">
                  <Search className="w-4 h-4 text-[var(--cf-text-muted)]" />
                  <input
                    id="hero-track-input"
                    type="text"
                    value={quickId}
                    onChange={(e) => setQuickId(e.target.value)}
                    placeholder="Enter Reference ID (e.g. GRV-2026-0001)"
                    className="w-full bg-transparent text-sm mono-num focus:outline-none"
                  />
                </div>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-[var(--cf-navy)] text-white text-sm font-medium cursor-pointer"
                >
                  Track
                </button>
              </div>
            </form>
          </div>

          <div className="lg:col-span-6">
            <CitySkylineIllustration className="w-full h-auto" />
          </div>
        </div>
      </section>

      {/* Live Public Service Stats (DB-backed) */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6">
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4">
          <Card className="p-4">
            <div className="text-xs text-[var(--cf-text-muted)]">Complaints Received</div>
            <div className="text-2xl font-bold mt-1">
              {stats ? <AnimatedCounter value={stats.complaints_received} /> : '—'}
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-[var(--cf-text-muted)]">Complaints Resolved</div>
            <div className="text-2xl font-bold text-emerald-600 mt-1">
              {stats ? <AnimatedCounter value={stats.complaints_resolved} /> : '—'}
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-[var(--cf-text-muted)]">Resolution Rate</div>
            <div className="text-2xl font-bold text-[var(--cf-teal)] mt-1">
              {stats ? <AnimatedCounter value={stats.resolution_rate_pct} suffix="%" decimals={1} /> : '—'}
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-[var(--cf-text-muted)]">Median Resolution Time</div>
            <div className="text-2xl font-bold mt-1">
              {stats && stats.median_resolution_hours !== null ? (
                <AnimatedCounter value={stats.median_resolution_hours} suffix="h" decimals={1} />
              ) : (
                '—'
              )}
            </div>
          </Card>
          <Card className="p-4 col-span-2 sm:col-span-1">
            <div className="text-xs text-[var(--cf-text-muted)]">Active Cases</div>
            <div className="text-2xl font-bold text-[var(--cf-blue)] mt-1">
              {stats ? <AnimatedCounter value={stats.active_cases} /> : '—'}
            </div>
          </Card>
        </div>
      </section>

      {/* Interactive Civic Categories */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 space-y-5">
        <div className="flex flex-wrap items-end justify-between gap-2">
          <div>
            <h2 className="text-2xl font-bold tracking-tight">Civic Service Categories</h2>
            <p className="text-sm text-[var(--cf-text-muted)]">
              Select a category to start a guided report, or describe any issue in your own words.
            </p>
          </div>
          <Link to="/community" className="text-sm font-medium text-[var(--cf-blue)] hover:underline">
            Browse community issues →
          </Link>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {CATEGORIES.map((cat) => (
            <button
              key={cat.name}
              type="button"
              onClick={() => navigate(`/report?hint=${encodeURIComponent(cat.name)}`)}
              className="text-left rounded-xl border border-[var(--cf-border)] bg-[var(--cf-surface)] p-5 hover:border-[var(--cf-blue)] hover:-translate-y-0.5 transition duration-150 cursor-pointer group"
            >
              <div className="w-10 h-10 rounded-lg bg-slate-100 dark:bg-slate-800 flex items-center justify-center mb-3 group-hover:scale-105 transition">
                {cat.icon}
              </div>
              <h3 className="font-semibold text-sm">{cat.title}</h3>
              <p className="text-xs text-[var(--cf-text-muted)] mt-1 leading-relaxed">{cat.desc}</p>
            </button>
          ))}
        </div>
      </section>

      {/* How It Works */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 space-y-5">
        <h2 className="text-2xl font-bold tracking-tight">How CivicFlow Works</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[
            {
              step: '01',
              title: 'Describe the issue',
              desc: 'Write or speak in English, Hindi, Marathi, or Hinglish. Personal identifiers are automatically masked.',
            },
            {
              step: '02',
              title: 'Intelligent routing',
              desc: 'Our classifier suggests the responsible department or forwards uncertain cases to an intake officer.',
            },
            {
              step: '03',
              title: 'Department action',
              desc: 'Assigned teams work against tracked service deadlines with automatic escalation if delayed.',
            },
            {
              step: '04',
              title: 'Resolution confirmation',
              desc: 'Inspect resolution updates and before/after evidence, rate the response, or request reopening.',
            },
          ].map((item) => (
            <Card key={item.step} className="p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-[var(--cf-blue)] mono-num">STEP {item.step}</span>
                <CheckCircle2 className="w-4 h-4 text-[var(--cf-teal)]" />
              </div>
              <h3 className="font-semibold text-sm">{item.title}</h3>
              <p className="text-xs text-[var(--cf-text-muted)] leading-relaxed">{item.desc}</p>
            </Card>
          ))}
        </div>
      </section>
    </div>
  );
};
