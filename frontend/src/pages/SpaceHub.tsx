import { useCallback, useEffect, useState } from 'react';
import {
  Flame,
  Globe2,
  Image as ImageIcon,
  Loader2,
  Orbit,
  RefreshCw,
  Satellite,
  Search,
  Sparkles,
  X,
} from 'lucide-react';
import { apiFetch } from '../lib/api';
import { formatNum } from '../lib/format';
import ImageFallback from '../components/common/ImageFallback';
import type {
  ApodResponse,
  EonetEvent,
  FireballEvent,
  IssPosition,
  NasaImageItem,
  NeoApproach,
} from '../types/api';

const IMAGE_TOPICS = ['exoplanet', 'jwst nebula', 'galaxy', 'black hole', 'mars rover', 'saturn'];

const SpaceHub = () => {
  const [apod, setApod] = useState<ApodResponse | null>(null);
  const [iss, setIss] = useState<IssPosition | null>(null);
  const [neos, setNeos] = useState<NeoApproach[]>([]);
  const [fireballs, setFireballs] = useState<FireballEvent[]>([]);
  const [events, setEvents] = useState<EonetEvent[]>([]);
  const [images, setImages] = useState<NasaImageItem[]>([]);
  const [query, setQuery] = useState('exoplanet');
  const [loadingImages, setLoadingImages] = useState(false);
  const [loadingLive, setLoadingLive] = useState(true);
  const [selectedImage, setSelectedImage] = useState<NasaImageItem | null>(null);

  const loadImages = useCallback((q: string, signal?: AbortSignal) => {
    setLoadingImages(true);
    apiFetch<{ items?: NasaImageItem[] }>(
      `/api/space/images?q=${encodeURIComponent(q)}&limit=12`,
      { signal }
    )
      .then((res) => setImages(res.items || []))
      .catch((err) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setImages([]);
      })
      .finally(() => setLoadingImages(false));
  }, []);

  const refreshIss = useCallback(() => {
    apiFetch<IssPosition>('/api/space/iss')
      .then((res) => setIss(res))
      .catch(() => {});
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setLoadingLive(true);
    Promise.allSettled([
      apiFetch<ApodResponse>('/api/space/apod', { signal: controller.signal }),
      apiFetch<IssPosition>('/api/space/iss', { signal: controller.signal }),
      apiFetch<{ items?: NeoApproach[] }>('/api/space/neo?limit=6', { signal: controller.signal }),
      apiFetch<{ items?: FireballEvent[] }>('/api/space/fireballs?limit=6', {
        signal: controller.signal,
      }),
      apiFetch<{ items?: EonetEvent[] }>('/api/space/eonet?limit=6', {
        signal: controller.signal,
      }),
    ]).then(([apodR, issR, neoR, fbR, eoR]) => {
      if (apodR.status === 'fulfilled') setApod(apodR.value);
      if (issR.status === 'fulfilled') setIss(issR.value);
      if (neoR.status === 'fulfilled') setNeos(neoR.value.items || []);
      if (fbR.status === 'fulfilled') setFireballs(fbR.value.items || []);
      if (eoR.status === 'fulfilled') setEvents(eoR.value.items || []);
      setLoadingLive(false);
    });
    loadImages('exoplanet', controller.signal);
    return () => controller.abort();
  }, [loadImages]);

  useEffect(() => {
    if (!selectedImage) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setSelectedImage(null);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [selectedImage]);

  const handleImageSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim()) loadImages(query.trim());
  };

  return (
    <div className="flex-1 p-4 md:p-8 overflow-y-auto overflow-x-hidden min-w-0">
      <div className="max-w-7xl mx-auto space-y-8 animate-in fade-in slide-in-from-bottom-4 min-w-0">
        <header className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
          <div>
            <h1 className="text-3xl md:text-4xl font-bold tracking-tight">Space Hub</h1>
            <p className="text-muted-foreground mt-1">
              NASA APOD, ISS telemetry, NEOs, and Earth events.
            </p>
          </div>
          <span className="text-xs px-3 py-1 rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/25 inline-flex items-center gap-1.5 self-start sm:self-auto">
            <Sparkles className="h-3.5 w-3.5" /> Free Public APIs · DB Cached
          </span>
        </header>

        {/* APOD Hero */}
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-6 min-w-0">
          <div className="lg:col-span-8 min-w-0 rounded-2xl border border-border bg-card overflow-hidden shadow-sm flex flex-col">
            <div className="relative h-72 sm:h-80 bg-muted/60 overflow-hidden">
              {apod?.url && apod.media_type !== 'video' ? (
                <ImageFallback
                  src={apod.url}
                  alt={apod.title}
                  loading="eager"
                  className="w-full h-full object-cover transition-transform duration-700 hover:scale-105"
                />
              ) : (
                <div className="w-full h-full flex items-center justify-center text-muted-foreground">
                  {loadingLive ? (
                    <Loader2 className="h-8 w-8 animate-spin text-blue-500" />
                  ) : (
                    <ImageIcon className="h-12 w-12 opacity-40" />
                  )}
                </div>
              )}
              <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20 to-transparent" />
              <div className="absolute bottom-0 left-0 right-0 p-6 text-white">
                <p className="text-xs uppercase tracking-widest text-blue-300 font-semibold">
                  {apod?.source || 'NASA APOD'} · {apod?.date || 'Today'}
                </p>
                <h2 className="text-2xl font-bold mt-1">{apod?.title || 'Loading Astronomy Picture…'}</h2>
              </div>
            </div>
            <div className="p-5 text-sm text-foreground/85 leading-relaxed">
              {apod?.explanation || 'Connecting to NASA Astronomy Picture of the Day…'}
              {apod?.copyright && (
                <p className="text-xs text-muted-foreground mt-3">Credit: {apod.copyright}</p>
              )}
            </div>
          </div>

          {/* Live ISS + Summary Telemetry */}
          <div className="lg:col-span-4 min-w-0 flex flex-col gap-6">
            <div className="rounded-2xl border border-border bg-card p-6 shadow-sm space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2.5">
                  <div className="p-2 rounded-lg bg-blue-500/15 text-blue-600 dark:text-blue-400">
                    <Satellite className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="font-semibold">ISS Live Position</h3>
                    <p className="text-xs text-muted-foreground">Open Notify telemetry</p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={refreshIss}
                  aria-label="Refresh ISS position"
                  className="p-2 rounded-lg border border-border hover:bg-accent transition-colors"
                >
                  <RefreshCw className="h-4 w-4" />
                </button>
              </div>
              {iss?.status === 'Success' ? (
                <div className="grid grid-cols-2 gap-3 pt-2">
                  <div className="p-3 rounded-lg bg-muted/50 border border-border">
                    <p className="text-xs text-muted-foreground">Latitude</p>
                    <p className="text-lg font-bold mt-0.5">{formatNum(iss.latitude, 3)}°</p>
                  </div>
                  <div className="p-3 rounded-lg bg-muted/50 border border-border">
                    <p className="text-xs text-muted-foreground">Longitude</p>
                    <p className="text-lg font-bold mt-0.5">{formatNum(iss.longitude, 3)}°</p>
                  </div>
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">
                  {loadingLive ? 'Acquiring orbital coordinates…' : 'ISS feed temporarily unavailable.'}
                </p>
              )}
            </div>

            <div className="rounded-2xl border border-border bg-card p-6 shadow-sm flex-1 space-y-3">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-lg bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
                  <Globe2 className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="font-semibold">EONET Natural Events</h3>
                  <p className="text-xs text-muted-foreground">NASA Earth Observatory feed</p>
                </div>
              </div>
              <ul className="space-y-2.5 text-sm">
                {events.length > 0 ? (
                  events.slice(0, 4).map((ev) => (
                    <li
                      key={ev.id}
                      className="flex items-start justify-between gap-2 border-b border-border pb-2 last:border-0 last:pb-0"
                    >
                      <span className="text-foreground/90 leading-snug">{ev.title}</span>
                      <span className="text-xs text-muted-foreground shrink-0">{ev.date}</span>
                    </li>
                  ))
                ) : (
                  <li className="text-muted-foreground text-xs">
                    {loadingLive ? 'Loading live events…' : 'No live events available.'}
                  </li>
                )}
              </ul>
            </div>
          </div>
        </section>

        {/* JPL NEOs & Fireballs */}
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="rounded-2xl border border-border bg-card p-6 shadow-sm space-y-4">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-lg bg-indigo-500/15 text-indigo-600 dark:text-indigo-400">
                <Orbit className="h-5 w-5" />
              </div>
              <div>
                <h3 className="font-semibold text-lg">Near-Earth Close Approaches</h3>
                <p className="text-xs text-muted-foreground">NASA JPL CAD API (&lt; 0.05 AU)</p>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs uppercase text-muted-foreground border-b border-border">
                  <tr>
                    <th className="py-2 pr-3">Object</th>
                    <th className="py-2 pr-3">Date</th>
                    <th className="py-2 pr-3">Dist (AU)</th>
                    <th className="py-2">Vel (km/s)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {neos.length > 0 ? (
                    neos.map((n, idx) => (
                      <tr key={`${n.designation}-${idx}`}>
                        <td className="py-2.5 pr-3 font-medium">{n.designation}</td>
                        <td className="py-2.5 pr-3 text-muted-foreground text-xs">{n.close_approach_date}</td>
                        <td className="py-2.5 pr-3 text-muted-foreground">{formatNum(n.distance_au, 4)}</td>
                        <td className="py-2.5 text-muted-foreground">{formatNum(n.velocity_km_s, 2)}</td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={4} className="py-6 text-center text-muted-foreground text-xs">
                        {loadingLive ? 'Loading JPL close approach data…' : 'Feed unavailable.'}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-2xl border border-border bg-card p-6 shadow-sm space-y-4">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-lg bg-orange-500/15 text-orange-600 dark:text-orange-400">
                <Flame className="h-5 w-5" />
              </div>
              <div>
                <h3 className="font-semibold text-lg">Recent Fireball Events</h3>
                <p className="text-xs text-muted-foreground">NASA JPL CNEOS Bolide API</p>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs uppercase text-muted-foreground border-b border-border">
                  <tr>
                    <th className="py-2 pr-3">Date (UTC)</th>
                    <th className="py-2 pr-3">Impact (kt)</th>
                    <th className="py-2 pr-3">Alt (km)</th>
                    <th className="py-2">Vel (km/s)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {fireballs.length > 0 ? (
                    fireballs.map((fb, idx) => (
                      <tr key={`${fb.date}-${idx}`}>
                        <td className="py-2.5 pr-3 font-medium text-xs">{fb.date}</td>
                        <td className="py-2.5 pr-3 text-muted-foreground">{formatNum(fb.impact_energy_kt, 3)}</td>
                        <td className="py-2.5 pr-3 text-muted-foreground">{formatNum(fb.altitude_km, 1)}</td>
                        <td className="py-2.5 text-muted-foreground">{formatNum(fb.velocity_km_s, 1)}</td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={4} className="py-6 text-center text-muted-foreground text-xs">
                        {loadingLive ? 'Loading JPL fireball telemetry…' : 'Feed unavailable.'}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </section>

        {/* NASA Image Library Gallery */}
        <section className="space-y-4">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div>
              <h2 className="text-2xl font-bold tracking-tight">NASA Image Library</h2>
              <p className="text-sm text-muted-foreground">Search real mission imagery from Hubble, JWST, Kepler, and JPL.</p>
            </div>
            <form onSubmit={handleImageSearch} className="flex gap-2 w-full md:w-80">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
                <input
                  type="search"
                  aria-label="Search NASA images"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search nebula, JWST, galaxy…"
                  className="w-full h-9 rounded-lg border border-border bg-card pl-9 pr-3 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
                />
              </div>
              <button
                type="submit"
                className="h-9 px-4 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium transition-colors"
              >
                Search
              </button>
            </form>
          </div>

          <div className="flex flex-wrap gap-2">
            {IMAGE_TOPICS.map((topic) => (
              <button
                key={topic}
                type="button"
                onClick={() => {
                  setQuery(topic);
                  loadImages(topic);
                }}
                className={`text-xs px-3 py-1.5 rounded-full border capitalize transition-colors ${
                  query.toLowerCase() === topic
                    ? 'bg-blue-600 text-white border-blue-600'
                    : 'bg-card border-border text-muted-foreground hover:text-foreground hover:bg-accent'
                }`}
              >
                {topic}
              </button>
            ))}
          </div>

          {loadingImages ? (
            <div className="flex items-center justify-center py-16 text-muted-foreground gap-2">
              <Loader2 className="h-6 w-6 animate-spin text-blue-500" />
              <span className="text-sm">Searching NASA archive…</span>
            </div>
          ) : images.length > 0 ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
              {images.map((img) => (
                <button
                  type="button"
                  key={img.nasa_id || img.thumb_url}
                  onClick={() => setSelectedImage(img)}
                  className="group text-left rounded-xl border border-border bg-card overflow-hidden shadow-sm hover:border-blue-500/50 hover:shadow-md transition-all"
                >
                  <div className="h-44 bg-muted/60 overflow-hidden">
                    <ImageFallback
                      src={img.thumb_url}
                      alt={img.title}
                      className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
                    />
                  </div>
                  <div className="p-3.5 space-y-1">
                    <h3 className="font-medium text-sm text-foreground line-clamp-1">{img.title}</h3>
                    <p className="text-xs text-muted-foreground">
                      {img.center} · {img.date_created}
                    </p>
                  </div>
                </button>
              ))}
            </div>
          ) : (
            <div className="rounded-xl border border-border bg-card p-10 text-center text-sm text-muted-foreground">
              No NASA images found for &ldquo;{query}&rdquo;.
            </div>
          )}
        </section>
      </div>

      {/* Lightbox Modal */}
      {selectedImage && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="nasa-img-title"
          onClick={() => setSelectedImage(null)}
          className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4 animate-in fade-in"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="bg-card border border-border rounded-2xl max-w-3xl w-full overflow-hidden shadow-2xl animate-in zoom-in-95 max-h-[90vh] flex flex-col"
          >
            <div className="relative bg-black flex-1 min-h-0 flex items-center justify-center">
              <button
                type="button"
                aria-label="Close image preview"
                onClick={() => setSelectedImage(null)}
                className="absolute top-3 right-3 p-2 rounded-full bg-black/60 text-white hover:bg-black/80 transition-colors"
              >
                <X className="h-5 w-5" />
              </button>
              <ImageFallback
                src={selectedImage.thumb_url}
                alt={selectedImage.title}
                className="max-h-[60vh] w-full object-contain"
              />
            </div>
            <div className="p-6 space-y-2 overflow-y-auto">
              <h3 id="nasa-img-title" className="text-lg font-bold">
                {selectedImage.title}
              </h3>
              <p className="text-xs text-muted-foreground">
                {selectedImage.center} · {selectedImage.date_created} · ID: {selectedImage.nasa_id}
              </p>
              <p className="text-sm text-foreground/85 leading-relaxed">{selectedImage.description}</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default SpaceHub;
