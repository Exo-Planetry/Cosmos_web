import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import type { LucideIcon } from 'lucide-react';
import { Activity, ArrowRight, Globe, Loader2, Sparkles, Star, Telescope } from 'lucide-react';
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { apiFetch } from '../lib/api';
import {
  fetchDashboardFromSupabase,
  type SupabaseCatalogOverview,
} from '../lib/supabaseFallback';
import ImageFallback from '../components/common/ImageFallback';
import SourceBadge from '../components/common/SourceBadge';
import type { AnalyticsSummary, ApodResponse } from '../types/api';

interface TimelinePoint {
  year: string;
  planets: number;
}

interface CompletenessStats {
  total_planets: number;
  known_host_star: number;
  known_radius_earth: number;
  known_mass_earth: number;
  known_orbital_period: number;
  known_equilibrium_temp: number;
  known_stellar_flux: number;
}

interface MetricCardProps {
  title: string;
  value: string;
  icon: LucideIcon;
  description: string;
  to?: string;
}

const MetricCard = ({ title, value, icon: Icon, description, to }: MetricCardProps) => {
  const content = (
    <div className="card-interactive rounded-xl border border-border bg-card p-6 shadow-sm flex flex-col gap-2 hover:border-blue-500/40 hover:shadow-md h-full">
      <div className="flex items-center gap-4">
        <div className="p-3 rounded-lg bg-blue-500/10 text-blue-600 dark:text-blue-400">
          <Icon className="h-6 w-6" />
        </div>
        <div>
          <h3 className="text-sm font-medium text-muted-foreground">{title}</h3>
          <p className="text-3xl font-bold text-foreground tracking-tight">{value}</p>
        </div>
      </div>
      <p className="text-xs text-muted-foreground mt-2">{description}</p>
    </div>
  );
  return to ? (
    <Link to={to} className="block focus:outline-none focus:ring-2 focus:ring-ring rounded-xl">
      {content}
    </Link>
  ) : (
    content
  );
};

const Dashboard = () => {
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [supabaseOverview, setSupabaseOverview] = useState<SupabaseCatalogOverview | null>(null);
  const [apod, setApod] = useState<ApodResponse | null>(null);
  const [timeline, setTimeline] = useState<TimelinePoint[]>([]);
  const [timelineSource, setTimelineSource] = useState('Local COSMOS DB');
  const [dataFreshness, setDataFreshness] = useState<string>('cached');
  const [completeness, setCompleteness] = useState<CompletenessStats | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    apiFetch<{ status: string; data: AnalyticsSummary }>('/api/analytics', {
      signal: controller.signal,
    })
      .then((res) => {
        if (res.data) setSummary(res.data);
      })
      .catch(async (err) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        const sb = await fetchDashboardFromSupabase();
        if (sb) {
          setSupabaseOverview(sb);
          if (sb.completeness) setCompleteness(sb.completeness);
          setDataFreshness('cached');
          setTimelineSource('Supabase PostgreSQL');
          setError(
            'API server offline. Showing Supabase data. Run ./start_dev.ps1 for full access.'
          );
        } else {
          setError('Backend API (:8000) is offline. Run ./start_dev.ps1 to start the server.');
        }
      })
      .finally(() => setIsLoading(false));

    apiFetch<ApodResponse>('/api/space/apod', { signal: controller.signal })
      .then((res) => setApod(res))
      .catch(() => {});

    apiFetch<{ data?: CompletenessStats }>('/api/v1/analytics/completeness', {
      signal: controller.signal,
    })
      .then((res) => {
        if (res.data) setCompleteness(res.data);
      })
      .catch(() => {});

    apiFetch<{
      data?: { by_year?: Array<{ year: number; count: number }> };
    }>('/api/v1/analytics/discoveries', { signal: controller.signal })
      .then((res) => {
        const rows = res.data?.by_year || [];
        if (rows.length > 0) {
          let cum = 0;
          setTimeline(
            rows.map((d) => {
              cum += d.count;
              return { year: String(d.year), planets: cum };
            })
          );
          setTimelineSource('Local PSCompPars DB (exact)');
          setDataFreshness('cached');
        }
      })
      .catch(() => {});

    return () => controller.abort();
  }, []);

  const usingSupabase = !summary && Boolean(supabaseOverview);
  const totalPlanetsText = summary
    ? summary.total_planets.toLocaleString()
    : supabaseOverview
      ? supabaseOverview.totalPlanets.toLocaleString()
      : isLoading
        ? '…'
        : '-';
  const habitableText = summary
    ? summary.habitable_candidates.toLocaleString()
    : supabaseOverview
      ? supabaseOverview.habitableCandidates.toLocaleString()
      : isLoading
        ? '…'
        : '-';
  const analysesText = summary
    ? summary.total_analyses.toLocaleString()
    : supabaseOverview
      ? supabaseOverview.solarSystemBodies.toLocaleString()
      : isLoading
        ? '…'
        : '-';
  const avgScoreText = summary
    ? `${summary.average_candidate_score.toFixed(1)}`
    : supabaseOverview
      ? `${supabaseOverview.modelVersions}`
      : isLoading
        ? '…'
        : '-';

  return (
    <div className="flex-1 p-4 md:p-8 overflow-auto">
      <div className="max-w-7xl mx-auto space-y-8 animate-in fade-in slide-in-from-bottom-4">
        <header className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div className="flex flex-col gap-1.5">
            <h1 className="text-3xl md:text-4xl font-bold tracking-tight">Dashboard</h1>
            <p className="text-muted-foreground text-base md:text-lg">
              Catalog metrics and discovery trends.
            </p>
          </div>
          <Link
            to="/analyze"
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white px-4 py-2.5 text-sm font-medium transition-colors shadow-sm"
          >
            <Sparkles className="h-4 w-4" />
            New Analysis
          </Link>
        </header>

        {error && (
          <div
            role="status"
            className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-700 dark:text-amber-300"
          >
            {error}
          </div>
        )}

        <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 md:gap-6">
          <MetricCard
            title="Catalogued Planets"
            value={totalPlanetsText}
            icon={Globe}
            description="Indexed in local COSMOS database"
            to="/explore"
          />
          <MetricCard
            title="Temperate Candidates"
            value={habitableText}
            icon={Activity}
            description="Equilibrium temp 180 to 320 K"
            to="/explore"
          />
          <MetricCard
            title={usingSupabase ? 'Solar System Bodies' : 'Analyses Run'}
            value={analysesText}
            icon={Telescope}
            description={usingSupabase ? 'Live rows in Supabase solar_system_bodies' : 'Completed pipeline assessments'}
            to={usingSupabase ? '/stars' : '/analyze'}
          />
          <MetricCard
            title={usingSupabase ? 'Registered ML Models' : 'Mean Candidate Score'}
            value={avgScoreText}
            icon={Star}
            description={usingSupabase ? 'Live rows in Supabase model_versions' : 'Out of 100 across saved runs'}
            to={usingSupabase ? '/ai' : undefined}
          />
        </section>

        <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 rounded-xl border border-border bg-card p-4 md:p-6 shadow-sm flex flex-col">
            <div className="flex items-center justify-between mb-6 gap-2 flex-wrap">
              <div className="flex items-center gap-2">
                <h2 className="font-semibold text-lg">Cumulative Exoplanet Discoveries</h2>
                <SourceBadge status={dataFreshness} />
              </div>
              <Link to="/archive" className="text-xs text-blue-600 dark:text-blue-400 hover:underline">
                {timelineSource}
              </Link>
            </div>
            <div className="h-[300px] w-full">
              {timeline.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={timeline} margin={{ top: 10, right: 20, left: 0, bottom: 0 }}>
                  <defs>
                    <linearGradient id="colorPlanets" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <XAxis dataKey="year" stroke="currentColor" opacity={0.5} fontSize={12} tickLine={false} axisLine={false} />
                  <YAxis stroke="currentColor" opacity={0.5} fontSize={12} tickLine={false} axisLine={false} />
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" vertical={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'var(--chart-tooltip-bg)',
                      borderColor: 'var(--chart-tooltip-border)',
                      color: 'var(--chart-tooltip-text)',
                      borderRadius: '10px',
                    }}
                    itemStyle={{ color: 'var(--chart-tooltip-text)' }}
                  />
                  <Area
                    type="monotone"
                    dataKey="planets"
                    name="Confirmed Planets"
                    stroke="#3b82f6"
                    strokeWidth={2}
                    fillOpacity={1}
                    fill="url(#colorPlanets)"
                  />
                </AreaChart>
              </ResponsiveContainer>
              ) : (
                <div className="h-full flex items-center justify-center text-sm text-muted-foreground">
                  {isLoading ? 'Loading verified catalog timeline…' : 'Discovery timeline unavailable.'}
                </div>
              )}
            </div>
            {completeness && completeness.total_planets > 0 && (
              <div className="mt-4 pt-4 border-t border-border grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs">
                {[
                  ['Radius', completeness.known_radius_earth],
                  ['Mass', completeness.known_mass_earth],
                  ['Period', completeness.known_orbital_period],
                  ['Eq. Temp', completeness.known_equilibrium_temp],
                  ['Stellar Flux', completeness.known_stellar_flux],
                ].map(([label, cnt]) => {
                  const pct = Math.round((Number(cnt) / completeness.total_planets) * 100);
                  return (
                    <div key={String(label)} className="space-y-1">
                      <div className="flex justify-between text-muted-foreground">
                        <span>{label}</span>
                        <span className="font-medium text-foreground">{pct}%</span>
                      </div>
                      <div className="h-1.5 w-full rounded-full bg-muted overflow-hidden">
                        <div className="h-full bg-blue-500 rounded-full" style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          <div className="rounded-xl border border-border bg-card p-6 shadow-sm flex flex-col">
            <div className="flex items-center justify-between mb-4">
              <h2 className="font-semibold text-lg">
                {usingSupabase && !summary ? 'Models in Supabase' : 'Recent Analyses'}
              </h2>
              <Link
                to={usingSupabase && !summary ? '/ai' : '/analyze'}
                className="text-xs text-blue-600 dark:text-blue-400 hover:underline inline-flex items-center gap-1"
              >
                Open <ArrowRight className="h-3 w-3" />
              </Link>
            </div>

            {isLoading ? (
              <div className="flex-1 flex items-center justify-center py-12 text-muted-foreground gap-2">
                <Loader2 className="h-5 w-5 animate-spin text-blue-500" />
                <span className="text-sm">Loading activity…</span>
              </div>
            ) : summary && summary.recent.length > 0 ? (
              <ul className="space-y-3">
                {summary.recent.map((item) => (
                  <li
                    key={item.id}
                    className="flex items-center justify-between border-b border-border pb-3 last:border-0 last:pb-0 gap-3"
                  >
                    <div className="min-w-0">
                      <p className="font-medium text-foreground truncate">{item.target_name}</p>
                      <p className="text-xs text-muted-foreground truncate">{item.label}</p>
                    </div>
                    <span className="shrink-0 text-xs font-semibold px-2.5 py-1 bg-blue-500/10 text-blue-600 dark:text-blue-400 rounded-full">
                      {item.score.toFixed(1)}
                    </span>
                  </li>
                ))}
              </ul>
            ) : supabaseOverview && supabaseOverview.recentModels.length > 0 ? (
              <ul className="space-y-3">
                {supabaseOverview.recentModels.map((m) => (
                  <li
                    key={m.id}
                    className="flex items-center justify-between border-b border-border pb-3 last:border-0 last:pb-0 gap-3"
                  >
                    <div className="min-w-0">
                      <p className="font-medium text-foreground truncate">{m.name}</p>
                      <p className="text-xs text-muted-foreground truncate">v{m.version} · Supabase</p>
                    </div>
                    <SourceBadge status={m.status} />
                  </li>
                ))}
              </ul>
            ) : (
              <div className="flex-1 flex flex-col items-center justify-center text-center py-10 gap-3 text-muted-foreground">
                <Telescope className="h-8 w-8 opacity-40" />
                <p className="text-sm">No analyses recorded yet.</p>
                <Link
                  to="/analyze"
                  className="text-xs font-medium text-blue-600 dark:text-blue-400 hover:underline"
                >
                  Run your first candidate assessment
                </Link>
              </div>
            )}
          </div>
        </section>
        {apod?.url && apod.media_type !== 'video' && (
          <Link
            to="/space"
            className="group relative block rounded-2xl border border-border overflow-hidden shadow-sm h-48 sm:h-56"
          >
            <ImageFallback
              src={apod.url}
              alt={apod.title}
              className="w-full h-full object-cover transition-transform duration-700 group-hover:scale-105"
            />
            <div className="absolute inset-0 bg-gradient-to-r from-black/85 via-black/50 to-transparent flex flex-col justify-end p-6">
              <span className="text-[11px] uppercase tracking-widest text-blue-300 font-semibold">
                {apod.source || 'NASA APOD'} · {apod.date}
              </span>
              <h2 className="text-xl sm:text-2xl font-bold text-white mt-1 line-clamp-1">
                {apod.title}
              </h2>
              <span className="text-xs text-white/80 mt-2 inline-flex items-center gap-1 group-hover:translate-x-1 transition-transform">
                Explore Live Space Hub <ArrowRight className="h-3.5 w-3.5" />
              </span>
            </div>
          </Link>
        )}

      </div>
    </div>
  );
};

export default Dashboard;
