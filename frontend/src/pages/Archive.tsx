import { useCallback, useEffect, useState } from 'react';
import {
  BarChart3,
  BookOpen,
  CalendarClock,
  Camera,
  Database,
  Loader2,
  Search,
  Star,
  Telescope,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiFetch } from '../lib/api';
import { formatNum } from '../lib/format';

type TabKey = 'overview' | 'kepler' | 'hosts' | 'ephemeris' | 'reference';

interface ArchiveStats {
  status: string;
  source: string;
  confirmed_planets: number;
  host_stars: number;
  discovery_methods: Array<{ method: string; count: number }>;
  discoveries_by_year: Array<{ year: number; count: number; cumulative: number }>;
}

interface KoiRecord {
  kepoi_name: string;
  kepler_name?: string | null;
  disposition?: string | null;
  koi_score?: number | null;
  period_days?: number | null;
  radius_earth?: number | null;
  equilibrium_temp_k?: number | null;
  stellar_flux?: number | null;
  depth_ppm?: number | null;
  esi_score?: number | null;
  hz_class?: string | null;
}

interface HostRecord {
  hostname: string;
  sy_pnum?: number | null;
  sy_snum?: number | null;
  st_teff?: number | null;
  st_rad?: number | null;
  st_mass?: number | null;
  st_met?: number | null;
  st_logg?: number | null;
  sy_dist?: number | null;
}

interface EphemerisResponse {
  status: string;
  source?: string;
  planet: string;
  period_days?: number;
  duration_hrs?: number | null;
  events?: Array<{
    epoch: number;
    mid_jd: number;
    mid_utc: string;
    ingress_utc?: string | null;
    egress_utc?: string | null;
  }>;
  note?: string;
  message?: string;
}

interface PubRecord {
  pl_name: string;
  default_flag?: number;
  pl_orbper?: number | null;
  pl_rade?: number | null;
  pl_bmasse?: number | null;
  pl_eqt?: number | null;
  pubdate?: string | null;
  pl_refname?: string | null;
}

interface RefRecord {
  pl_name: string;
  ra?: number | null;
  dec?: number | null;
  angular_sep_arcsec?: number | null;
  projected_sep_au?: number | null;
  distance_pc?: number | null;
  delta_hmag?: number | null;
  mass_earth?: number | null;
  semi_major_axis_au?: number | null;
  einstein_crossing_days?: number | null;
}

const TABS: Array<{ key: TabKey; label: string; icon: typeof BarChart3 }> = [
  { key: 'overview', label: 'Overview & Counts', icon: BarChart3 },
  { key: 'kepler', label: 'Kepler KOIs', icon: Telescope },
  { key: 'hosts', label: 'Host Stars', icon: Star },
  { key: 'ephemeris', label: 'Transit Predictor', icon: CalendarClock },
  { key: 'reference', label: 'Imaging & Lensing', icon: Camera },
];

const starDotColor = (teff?: number | null) => {
  if (!teff) return '#94a3b8';
  if (teff < 3700) return '#f97316';
  if (teff < 5200) return '#fbbf24';
  if (teff < 6200) return '#fde68a';
  if (teff < 7500) return '#e0f2fe';
  return '#93c5fd';
};

const Archive = () => {
  const [tab, setTab] = useState<TabKey>('overview');

  // Overview
  const [stats, setStats] = useState<ArchiveStats | null>(null);
  const [loadingStats, setLoadingStats] = useState(true);

  // Kepler KOI
  const [kois, setKois] = useState<KoiRecord[]>([]);
  const [koiDisp, setKoiDisp] = useState('');
  const [koiQuery, setKoiQuery] = useState('');
  const [loadingKoi, setLoadingKoi] = useState(false);
  const [koiError, setKoiError] = useState('');

  // Stellar hosts
  const [hosts, setHosts] = useState<HostRecord[]>([]);
  const [hostQuery, setHostQuery] = useState('');
  const [minPlanets, setMinPlanets] = useState(2);
  const [loadingHosts, setLoadingHosts] = useState(false);
  const [hostsError, setHostsError] = useState('');

  // Ephemeris & Publications
  const [ephTarget, setEphTarget] = useState('55 Cnc e');
  const [ephemeris, setEphemeris] = useState<EphemerisResponse | null>(null);
  const [pubs, setPubs] = useState<PubRecord[]>([]);
  const [loadingEph, setLoadingEph] = useState(false);
  const [ephError, setEphError] = useState('');

  // Reference catalogs (Direct Imaging & Microlensing)
  const [refMethod, setRefMethod] = useState<'direct_imaging' | 'microlensing'>('direct_imaging');
  const [refRows, setRefRows] = useState<RefRecord[]>([]);
  const [refTotal, setRefTotal] = useState(0);
  const [loadingRef, setLoadingRef] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    apiFetch<ArchiveStats>('/api/archive/stats', { signal: controller.signal })
      .then((res) => setStats(res))
      .catch(() => {})
      .finally(() => setLoadingStats(false));
    return () => controller.abort();
  }, []);

  const loadKois = useCallback((disp: string, q: string) => {
    setLoadingKoi(true);
    setKoiError('');
    const params = new URLSearchParams({ limit: '40' });
    if (disp) params.set('disposition', disp);
    if (q.trim()) params.set('query', q.trim());
    apiFetch<{ data: KoiRecord[]; status?: string; message?: string }>(`/api/archive/kepler?${params.toString()}`)
      .then((res) => {
        setKois(res.data || []);
        if (res.status === 'Unavailable') {
          setKoiError(res.message || 'Kepler KOI data is currently unavailable.');
        }
      })
      .catch((err) => {
        setKois([]);
        setKoiError(err instanceof Error ? err.message : 'Failed to load Kepler KOI table.');
      })
      .finally(() => setLoadingKoi(false));
  }, []);

  const loadHosts = useCallback((q: string, minP: number) => {
    setLoadingHosts(true);
    setHostsError('');
    const params = new URLSearchParams({ min_planets: String(minP), limit: '40' });
    if (q.trim()) params.set('query', q.trim());
    apiFetch<{ data: HostRecord[]; status?: string; message?: string }>(`/api/archive/stellar-hosts?${params.toString()}`)
      .then((res) => {
        setHosts(res.data || []);
        if (res.status === 'Unavailable') {
          setHostsError(res.message || 'Stellar host data is currently unavailable.');
        }
      })
      .catch((err) => {
        setHosts([]);
        setHostsError(err instanceof Error ? err.message : 'Failed to load stellar hosts table.');
      })
      .finally(() => setLoadingHosts(false));
  }, []);

  const runEphemeris = useCallback((target: string) => {
    const clean = target.trim();
    if (!clean) return;
    setLoadingEph(true);
    setEphError('');
    Promise.allSettled([
      apiFetch<EphemerisResponse>(`/api/archive/ephemeris/${encodeURIComponent(clean)}?count=6`),
      apiFetch<{ data: PubRecord[] }>(`/api/archive/planet/${encodeURIComponent(clean)}/publications`),
    ])
      .then(([ephR, pubR]) => {
        if (ephR.status === 'fulfilled') {
          setEphemeris(ephR.value);
        } else {
          setEphemeris(null);
          setEphError(ephR.reason instanceof Error ? ephR.reason.message : 'No transit ephemeris found.');
        }
        if (pubR.status === 'fulfilled') {
          setPubs(pubR.value.data || []);
        } else {
          setPubs([]);
        }
      })
      .finally(() => setLoadingEph(false));
  }, []);

  const loadReference = useCallback((method: 'direct_imaging' | 'microlensing') => {
    setLoadingRef(true);
    apiFetch<{ data: RefRecord[]; total?: number }>(`/api/archive/reference/${method}?limit=100`)
      .then((res) => {
        setRefRows(res.data || []);
        setRefTotal(res.total ?? (res.data?.length || 0));
      })
      .catch(() => setRefRows([]))
      .finally(() => setLoadingRef(false));
  }, []);

  useEffect(() => {
    if (tab === 'kepler' && kois.length === 0) loadKois(koiDisp, koiQuery);
    if (tab === 'hosts' && hosts.length === 0) loadHosts(hostQuery, minPlanets);
    if (tab === 'ephemeris' && !ephemeris && !ephError) runEphemeris(ephTarget);
    if (tab === 'reference') loadReference(refMethod);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab, refMethod]);

  return (
    <div className="flex-1 p-4 md:p-8 overflow-auto">
      <div className="max-w-7xl mx-auto space-y-6 animate-in fade-in slide-in-from-bottom-4">
        <header className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
          <div>
            <h1 className="text-3xl md:text-4xl font-bold tracking-tight flex items-center gap-3">
              <Database className="h-8 w-8 text-blue-500" />
              NASA Exoplanet Archive
            </h1>
            <p className="text-muted-foreground mt-1">
              Direct integration with IPAC/Caltech TAP tables: <code className="text-xs">pscomppars</code>, <code className="text-xs">ps</code>, <code className="text-xs">cumulative</code>, <code className="text-xs">stellarhosts</code> &amp; transit ephemeris.
            </p>
          </div>
          <a
            href="https://exoplanetarchive.ipac.caltech.edu/"
            target="_blank"
            rel="noreferrer"
            className="text-xs px-3 py-1.5 rounded-full border border-border bg-card hover:bg-accent text-muted-foreground hover:text-foreground transition-colors self-start sm:self-auto"
          >
            Official IPAC Portal ↗
          </a>
        </header>

        {/* Tabs */}
        <div className="flex flex-wrap gap-2 border-b border-border pb-3">
          {TABS.map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              type="button"
              onClick={() => setTab(key)}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
                tab === key
                  ? 'bg-blue-600 text-white shadow-sm'
                  : 'bg-card border border-border text-muted-foreground hover:text-foreground hover:bg-accent'
              }`}
            >
              <Icon className="h-4 w-4" />
              {label}
            </button>
          ))}
        </div>

        {/* Tab: Overview */}
        {tab === 'overview' && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="rounded-xl border border-border bg-card p-6 shadow-sm">
                <p className="text-xs text-muted-foreground uppercase">Confirmed Planets</p>
                <p className="text-3xl font-bold mt-1">
                  {loadingStats ? '…' : stats?.confirmed_planets.toLocaleString() ?? '—'}
                </p>
                <p className="text-xs text-muted-foreground mt-1">{stats?.source}</p>
              </div>
              <div className="rounded-xl border border-border bg-card p-6 shadow-sm">
                <p className="text-xs text-muted-foreground uppercase">Host Stars</p>
                <p className="text-3xl font-bold mt-1">
                  {loadingStats ? '…' : stats?.host_stars.toLocaleString() ?? '—'}
                </p>
                <p className="text-xs text-muted-foreground mt-1">Distinct planetary systems</p>
              </div>
              <div className="rounded-xl border border-border bg-card p-6 shadow-sm">
                <p className="text-xs text-muted-foreground uppercase">Discovery Methods</p>
                <p className="text-3xl font-bold mt-1">
                  {loadingStats ? '…' : stats?.discovery_methods.length ?? '—'}
                </p>
                <p className="text-xs text-muted-foreground mt-1">Active detection techniques</p>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="rounded-xl border border-border bg-card p-6 shadow-sm">
                <h2 className="font-semibold text-lg mb-4">Cumulative Discoveries by Year</h2>
                <div className="h-[280px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={stats?.discoveries_by_year || []}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" vertical={false} />
                      <XAxis dataKey="year" stroke="currentColor" opacity={0.5} fontSize={11} />
                      <YAxis stroke="currentColor" opacity={0.5} fontSize={11} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: 'var(--chart-tooltip-bg)',
                          borderColor: 'var(--chart-tooltip-border)',
                          color: 'var(--chart-tooltip-text)',
                          borderRadius: '8px',
                        }}
                      />
                      <Area type="monotone" dataKey="cumulative" name="Total Confirmed" stroke="#3b82f6" fill="#3b82f633" strokeWidth={2} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="rounded-xl border border-border bg-card p-6 shadow-sm">
                <h2 className="font-semibold text-lg mb-4">Planets by Discovery Method</h2>
                <div className="h-[280px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={stats?.discovery_methods.slice(0, 6) || []} layout="vertical" margin={{ left: 20 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" horizontal={false} />
                      <XAxis type="number" stroke="currentColor" opacity={0.5} fontSize={11} />
                      <YAxis type="category" dataKey="method" stroke="currentColor" opacity={0.7} fontSize={11} width={110} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: 'var(--chart-tooltip-bg)',
                          borderColor: 'var(--chart-tooltip-border)',
                          color: 'var(--chart-tooltip-text)',
                          borderRadius: '8px',
                        }}
                      />
                      <Bar dataKey="count" name="Confirmed" fill="#6366f1" radius={[0, 6, 6, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Tab: Kepler KOI cumulative */}
        {tab === 'kepler' && (
          <div className="space-y-4">
            {koiError && (
              <div role="alert" className="rounded-lg border border-red-500/25 bg-red-500/10 px-4 py-2.5 text-xs text-red-600 dark:text-red-400">
                {koiError}
              </div>
            )}
            <div className="flex flex-wrap gap-3 items-center bg-card border border-border p-4 rounded-xl">
              <div className="relative flex-1 min-w-[200px]">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
                <input
                  type="search"
                  placeholder="Search KOI or Kepler name..."
                  value={koiQuery}
                  onChange={(e) => setKoiQuery(e.target.value)}
                  className="w-full h-9 rounded-lg border border-border bg-muted/40 pl-9 pr-3 text-sm"
                />
              </div>
              <select
                value={koiDisp}
                onChange={(e) => setKoiDisp(e.target.value)}
                className="h-9 rounded-lg border border-border bg-card px-3 text-sm"
              >
                <option value="">All Dispositions</option>
                <option value="CONFIRMED">Confirmed</option>
                <option value="CANDIDATE">Candidate</option>
                <option value="FALSE POSITIVE">False Positive</option>
              </select>
              <button
                type="button"
                onClick={() => loadKois(koiDisp, koiQuery)}
                className="h-9 px-4 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium"
              >
                Query KOIs
              </button>
            </div>

            <div className="rounded-xl border border-border bg-card overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="bg-muted/60 text-xs uppercase text-muted-foreground border-b border-border">
                    <tr>
                      <th className="px-5 py-3">KOI</th>
                      <th className="px-5 py-3">Kepler Name</th>
                      <th className="px-5 py-3">Disposition</th>
                      <th className="px-5 py-3">Score</th>
                      <th className="px-5 py-3">Period (d)</th>
                      <th className="px-5 py-3">Radius (R⊕)</th>
                      <th className="px-5 py-3">ESI</th>
                      <th className="px-5 py-3">HZ Class</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {loadingKoi ? (
                      <tr><td colSpan={8} className="py-10 text-center text-muted-foreground"><Loader2 className="h-5 w-5 animate-spin inline mr-2 text-blue-500" />Querying NASA KOI cumulative table…</td></tr>
                    ) : kois.length > 0 ? (
                      kois.map((k) => (
                        <tr key={k.kepoi_name} className="hover:bg-muted/40">
                          <td className="px-5 py-3 font-medium">{k.kepoi_name}</td>
                          <td className="px-5 py-3 text-muted-foreground">{k.kepler_name || '—'}</td>
                          <td className="px-5 py-3 text-xs font-semibold">{k.disposition}</td>
                          <td className="px-5 py-3">{formatNum(k.koi_score, 3)}</td>
                          <td className="px-5 py-3 text-muted-foreground">{formatNum(k.period_days, 2)}</td>
                          <td className="px-5 py-3 text-muted-foreground">{formatNum(k.radius_earth, 2)}</td>
                          <td className="px-5 py-3 font-semibold text-emerald-600 dark:text-emerald-400">{formatNum(k.esi_score, 3, '—')}</td>
                          <td className="px-5 py-3 text-xs text-muted-foreground">{k.hz_class || '—'}</td>
                        </tr>
                      ))
                    ) : (
                      <tr><td colSpan={8} className="py-10 text-center text-muted-foreground">No KOI records returned (requires outbound access to NASA TAP).</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* Tab: Host Stars */}
        {tab === 'hosts' && (
          <div className="space-y-4">
            {hostsError && (
              <div role="alert" className="rounded-lg border border-red-500/25 bg-red-500/10 px-4 py-2.5 text-xs text-red-600 dark:text-red-400">
                {hostsError}
              </div>
            )}
            <div className="flex flex-wrap gap-3 items-center bg-card border border-border p-4 rounded-xl">
              <input
                type="search"
                placeholder="Search host star (e.g. TRAPPIST-1, Kepler-11)..."
                value={hostQuery}
                onChange={(e) => setHostQuery(e.target.value)}
                className="flex-1 min-w-[200px] h-9 rounded-lg border border-border bg-muted/40 px-3 text-sm"
              />
              <label className="text-xs text-muted-foreground flex items-center gap-2">
                Min planets:
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={minPlanets}
                  onChange={(e) => setMinPlanets(Number(e.target.value) || 1)}
                  className="w-16 h-9 rounded-lg border border-border bg-muted/40 px-2 text-sm text-foreground"
                />
              </label>
              <button
                type="button"
                onClick={() => loadHosts(hostQuery, minPlanets)}
                className="h-9 px-4 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium"
              >
                Query Host Stars
              </button>
            </div>

            <div className="rounded-xl border border-border bg-card overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="bg-muted/60 text-xs uppercase text-muted-foreground border-b border-border">
                    <tr>
                      <th className="px-5 py-3">Host Star</th>
                      <th className="px-5 py-3">Planets</th>
                      <th className="px-5 py-3">Teff (K)</th>
                      <th className="px-5 py-3">Radius (R⊙)</th>
                      <th className="px-5 py-3">Mass (M⊙)</th>
                      <th className="px-5 py-3">[Fe/H]</th>
                      <th className="px-5 py-3">Dist (pc)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {loadingHosts ? (
                      <tr><td colSpan={7} className="py-10 text-center text-muted-foreground"><Loader2 className="h-5 w-5 animate-spin inline mr-2 text-blue-500" />Querying NASA stellarhosts…</td></tr>
                    ) : hosts.length > 0 ? (
                      hosts.map((h) => (
                        <tr key={h.hostname} className="hover:bg-muted/40">
                          <td className="px-5 py-3 font-medium flex items-center gap-2">
                            <span className="h-2.5 w-2.5 rounded-full shrink-0" style={{ backgroundColor: starDotColor(h.st_teff) }} />
                            {h.hostname}
                          </td>
                          <td className="px-5 py-3 font-semibold">{h.sy_pnum ?? '—'}</td>
                          <td className="px-5 py-3 text-muted-foreground">{formatNum(h.st_teff, 0)}</td>
                          <td className="px-5 py-3 text-muted-foreground">{formatNum(h.st_rad, 2)}</td>
                          <td className="px-5 py-3 text-muted-foreground">{formatNum(h.st_mass, 2)}</td>
                          <td className="px-5 py-3 text-muted-foreground">{formatNum(h.st_met, 2)}</td>
                          <td className="px-5 py-3 text-muted-foreground">{formatNum(h.sy_dist, 1)}</td>
                        </tr>
                      ))
                    ) : (
                      <tr><td colSpan={7} className="py-10 text-center text-muted-foreground">No host stars returned (requires outbound access to NASA TAP).</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* Tab: Transit Ephemeris Predictor + Literature */}
        {tab === 'ephemeris' && (
          <div className="space-y-6">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                runEphemeris(ephTarget);
              }}
              className="flex flex-wrap gap-3 bg-card border border-border p-4 rounded-xl"
            >
              <input
                type="text"
                value={ephTarget}
                onChange={(e) => setEphTarget(e.target.value)}
                placeholder="Enter transiting planet (e.g. 55 Cnc e, TRAPPIST-1 e)"
                className="flex-1 min-w-[220px] h-10 rounded-lg border border-border bg-muted/40 px-3 text-sm"
              />
              <button
                type="submit"
                disabled={loadingEph}
                className="h-10 px-5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium disabled:opacity-50"
              >
                {loadingEph ? 'Computing…' : 'Predict Next Transits'}
              </button>
            </form>

            {ephError && (
              <div className="rounded-lg border border-amber-500/25 bg-amber-500/10 p-4 text-sm text-amber-700 dark:text-amber-300">
                {ephError}
              </div>
            )}

            {ephemeris?.events && (
              <div className="rounded-xl border border-border bg-card overflow-hidden">
                <div className="p-5 border-b border-border flex flex-wrap justify-between gap-2">
                  <div>
                    <h2 className="font-bold text-lg">{ephemeris.planet} — Upcoming Transits</h2>
                    <p className="text-xs text-muted-foreground">
                      Period: {formatNum(ephemeris.period_days, 5)} d · Source: {ephemeris.source}
                    </p>
                  </div>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">
                    <thead className="bg-muted/60 text-xs uppercase text-muted-foreground border-b border-border">
                      <tr>
                        <th className="px-5 py-3">Epoch</th>
                        <th className="px-5 py-3">Ingress (UTC)</th>
                        <th className="px-5 py-3">Mid-Transit (UTC)</th>
                        <th className="px-5 py-3">Egress (UTC)</th>
                        <th className="px-5 py-3">Mid JD</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {ephemeris.events.map((ev) => (
                        <tr key={ev.epoch} className="hover:bg-muted/40">
                          <td className="px-5 py-3 font-medium">#{ev.epoch}</td>
                          <td className="px-5 py-3 text-muted-foreground">{ev.ingress_utc || '—'}</td>
                          <td className="px-5 py-3 font-semibold text-blue-600 dark:text-blue-400">{ev.mid_utc}</td>
                          <td className="px-5 py-3 text-muted-foreground">{ev.egress_utc || '—'}</td>
                          <td className="px-5 py-3 text-muted-foreground">{ev.mid_jd}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {pubs.length > 0 && (
              <div className="rounded-xl border border-border bg-card overflow-hidden">
                <div className="p-5 border-b border-border flex items-center gap-2">
                  <BookOpen className="h-5 w-5 text-blue-500" />
                  <h3 className="font-semibold">Published Parameter Solutions (<code>ps</code> table)</h3>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">
                    <thead className="bg-muted/60 text-xs uppercase text-muted-foreground border-b border-border">
                      <tr>
                        <th className="px-5 py-3">Date</th>
                        <th className="px-5 py-3">Default</th>
                        <th className="px-5 py-3">Period (d)</th>
                        <th className="px-5 py-3">Radius (R⊕)</th>
                        <th className="px-5 py-3">Mass (M⊕)</th>
                        <th className="px-5 py-3">Eq. Temp (K)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {pubs.slice(0, 12).map((p, i) => (
                        <tr key={i} className="hover:bg-muted/40">
                          <td className="px-5 py-3">{p.pubdate || '—'}</td>
                          <td className="px-5 py-3">{p.default_flag === 1 ? 'Yes' : 'Alt'}</td>
                          <td className="px-5 py-3 text-muted-foreground">{formatNum(p.pl_orbper, 4)}</td>
                          <td className="px-5 py-3 text-muted-foreground">{formatNum(p.pl_rade, 3)}</td>
                          <td className="px-5 py-3 text-muted-foreground">{formatNum(p.pl_bmasse, 3)}</td>
                          <td className="px-5 py-3 text-muted-foreground">{formatNum(p.pl_eqt, 0)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Tab: Direct Imaging & Microlensing Reference */}
        {tab === 'reference' && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setRefMethod('direct_imaging')}
                  className={`px-4 py-2 rounded-lg text-sm font-medium border transition-colors ${
                    refMethod === 'direct_imaging'
                      ? 'bg-blue-600 text-white border-blue-600'
                      : 'bg-card border-border text-muted-foreground hover:text-foreground'
                  }`}
                >
                  Direct Imaging
                </button>
                <button
                  type="button"
                  onClick={() => setRefMethod('microlensing')}
                  className={`px-4 py-2 rounded-lg text-sm font-medium border transition-colors ${
                    refMethod === 'microlensing'
                      ? 'bg-blue-600 text-white border-blue-600'
                      : 'bg-card border-border text-muted-foreground hover:text-foreground'
                  }`}
                >
                  Microlensing
                </button>
              </div>
              <span className="text-xs text-muted-foreground">
                {refTotal} unique reference planets (local NASA CSV snapshot)
              </span>
            </div>

            <div className="rounded-xl border border-border bg-card overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="bg-muted/60 text-xs uppercase text-muted-foreground border-b border-border">
                    {refMethod === 'direct_imaging' ? (
                      <tr>
                        <th className="px-5 py-3">Planet</th>
                        <th className="px-5 py-3">Ang. Sep (″)</th>
                        <th className="px-5 py-3">Proj. Sep (AU)</th>
                        <th className="px-5 py-3">Dist (pc)</th>
                        <th className="px-5 py-3">ΔH mag</th>
                      </tr>
                    ) : (
                      <tr>
                        <th className="px-5 py-3">Planet</th>
                        <th className="px-5 py-3">Mass (M⊕)</th>
                        <th className="px-5 py-3">Semi-Major (AU)</th>
                        <th className="px-5 py-3">Dist (pc)</th>
                        <th className="px-5 py-3">tE (days)</th>
                      </tr>
                    )}
                  </thead>
                  <tbody className="divide-y divide-border">
                    {loadingRef ? (
                      <tr><td colSpan={5} className="py-10 text-center text-muted-foreground">Loading reference catalog…</td></tr>
                    ) : (
                      refRows.map((r) => (
                        <tr key={r.pl_name} className="hover:bg-muted/40">
                          <td className="px-5 py-3 font-medium">{r.pl_name}</td>
                          {refMethod === 'direct_imaging' ? (
                            <>
                              <td className="px-5 py-3 text-muted-foreground">{formatNum(r.angular_sep_arcsec, 3)}</td>
                              <td className="px-5 py-3 text-muted-foreground">{formatNum(r.projected_sep_au, 1)}</td>
                              <td className="px-5 py-3 text-muted-foreground">{formatNum(r.distance_pc, 1)}</td>
                              <td className="px-5 py-3 text-muted-foreground">{formatNum(r.delta_hmag, 2)}</td>
                            </>
                          ) : (
                            <>
                              <td className="px-5 py-3 text-muted-foreground">{formatNum(r.mass_earth, 2)}</td>
                              <td className="px-5 py-3 text-muted-foreground">{formatNum(r.semi_major_axis_au, 2)}</td>
                              <td className="px-5 py-3 text-muted-foreground">{formatNum(r.distance_pc, 0)}</td>
                              <td className="px-5 py-3 text-muted-foreground">{formatNum(r.einstein_crossing_days, 2)}</td>
                            </>
                          )}
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default Archive;
