import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle,
  Download,
  FileUp,
  Loader2,
  Play,
  SlidersHorizontal,
  Sparkles,
} from 'lucide-react';
import PropertyEstimator from '../components/analysis/PropertyEstimator';
import HabitabilityScore from '../components/analysis/HabitabilityScore';
import { ApiError, apiFetch, apiUrl } from '../lib/api';
import { formatNum, parseOptionalNum, toFiniteNumber } from '../lib/format';
import type { PipelineResult } from '../types/api';

const DETECTION_METHODS = [
  'Transit',
  'Radial Velocity',
  'Direct Imaging',
  'Astrometry',
  'Gravitational Microlensing',
  'Orbital Phase Curve',
  'Spectroscopic Detection',
];

const INPUT_CLS =
  'w-full h-9 rounded-lg border border-border bg-muted/40 px-3 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring transition-all';

const Analyzer = () => {
  const [searchParams] = useSearchParams();
  const [targetName, setTargetName] = useState(() => searchParams.get('target') || '');
  const [defaultCandidate] = useState(
    () => `CANDIDATE-${Math.random().toString(36).substring(2, 6).toUpperCase()}`
  );
  const [method, setMethod] = useState('Transit');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<PipelineResult | null>(null);
  const [uploadStatus, setUploadStatus] = useState('');

  // Common Inputs
  const [stellarRadius, setStellarRadius] = useState('1.0');
  const [orbitalDistance, setOrbitalDistance] = useState('1.0');
  const [stellarTeff, setStellarTeff] = useState('5778');
  const [stellarMass, setStellarMass] = useState('1.0');

  // Method-specific inputs
  const [transitDepth, setTransitDepth] = useState('84');
  const [transitDuration, setTransitDuration] = useState('13.0');
  const [transitPeriod, setTransitPeriod] = useState('365.25');
  const [ttvFlag, setTtvFlag] = useState(false);
  const [dopplerShift, setDopplerShift] = useState('1.2');
  const [angularSeparation, setAngularSeparation] = useState('50');
  const [astrometricWobble, setAstrometricWobble] = useState('1.5');
  const [crossingTime, setCrossingTime] = useState('20.5');
  const [phaseVariation, setPhaseVariation] = useState('45');

  // Spectroscopy composition
  const [compO2, setCompO2] = useState('0.21');
  const [compCH4, setCompCH4] = useState('0.000002');
  const [compH2O, setCompH2O] = useState('0.01');
  const [compO3, setCompO3] = useState('0.0000006');

  // Validation flags
  const [anomalyCheck, setAnomalyCheck] = useState(false);
  const [multiPlanet, setMultiPlanet] = useState(false);

  const abortRef = useRef<AbortController | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const runAnalysis = useCallback(async () => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setIsLoading(true);
    setError('');

    const currentTarget = targetName.trim() || defaultCandidate;
    const data: Record<string, unknown> = {
      stellar_radius: parseOptionalNum(stellarRadius),
      stellar_mass: parseOptionalNum(stellarMass),
      orbital_distance: parseOptionalNum(orbitalDistance),
      stellar_teff: parseOptionalNum(stellarTeff),
      anomaly_check: anomalyCheck,
      multi_planet: multiPlanet,
    };

    if (method === 'Transit') {
      data.transit_depth = parseOptionalNum(transitDepth);
      data.transit_duration = parseOptionalNum(transitDuration);
      data.transit_period = parseOptionalNum(transitPeriod);
      data.ttv_flag = ttvFlag;
    } else if (method === 'Radial Velocity') {
      data.doppler_shift = parseOptionalNum(dopplerShift);
      data.orbital_period_days = parseOptionalNum(transitPeriod);
    } else if (method === 'Direct Imaging') {
      data.angular_separation = parseOptionalNum(angularSeparation);
    } else if (method === 'Astrometry') {
      data.astrometric_wobble = parseOptionalNum(astrometricWobble);
    } else if (method === 'Gravitational Microlensing') {
      data.crossing_time = parseOptionalNum(crossingTime);
    } else if (method === 'Orbital Phase Curve') {
      data.phase_variation = parseOptionalNum(phaseVariation);
    } else if (method === 'Spectroscopic Detection') {
      data.composition = {
        O2: parseOptionalNum(compO2) ?? 0,
        CH4: parseOptionalNum(compCH4) ?? 0,
        H2O: parseOptionalNum(compH2O) ?? 0,
        O3: parseOptionalNum(compO3) ?? 0,
      };
    }

    try {
      const res = await apiFetch<PipelineResult>('/api/pipeline/run', {
        method: 'POST',
        signal: controller.signal,
        body: JSON.stringify({ target: currentTarget, method, data }),
      });
      setResult(res);
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      setError(err instanceof ApiError ? err.message : 'Unable to reach analysis backend.');
      setResult(null);
    } finally {
      if (!controller.signal.aborted) {
        setIsLoading(false);
      }
    }
  }, [
    targetName,
    defaultCandidate,
    method,
    stellarRadius,
    stellarMass,
    orbitalDistance,
    stellarTeff,
    transitDepth,
    transitDuration,
    transitPeriod,
    ttvFlag,
    dopplerShift,
    angularSeparation,
    astrometricWobble,
    crossingTime,
    phaseVariation,
    compO2,
    compCH4,
    compH2O,
    compO3,
    anomalyCheck,
    multiPlanet,
  ]);

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadStatus('');
    setError('');
    setIsLoading(true);
    const formData = new FormData();
    formData.append('file', file);
    try {
      const res = await apiFetch<{
        target_name?: string;
        candidate_assessment?: { score: number; label: string };
      }>('/api/upload', {
        method: 'POST',
        body: formData,
      });
      setUploadStatus(
        `Analyzed ${file.name} — Score ${res.candidate_assessment?.score ?? '—'}/100 (${res.candidate_assessment?.label ?? 'Complete'})`
      );
      if (res.target_name) setTargetName(res.target_name);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'File upload failed.');
    } finally {
      setIsLoading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleRunPipeline = (e: React.FormEvent) => {
    e.preventDefault();
    runAnalysis();
  };

  const analysisId = result?.analysis_id || result?.provenance?.analysis_id;

  return (
    <div className="flex-1 p-4 md:p-8 overflow-auto">
      <div className="max-w-7xl mx-auto space-y-8 animate-in fade-in slide-in-from-bottom-4">
        <header className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">Advanced Analysis Pipeline</h1>
            <p className="text-muted-foreground mt-1">
              Multi-method exoplanet detection, candidate validation, and physical parameter estimation.
            </p>
          </div>
          <div>
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv,.fits,.fit,.fz"
              className="hidden"
              onChange={handleFileUpload}
              aria-label="Upload CSV or FITS observation file"
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isLoading}
              className="inline-flex items-center gap-2 rounded-lg border border-border bg-card hover:bg-accent px-4 py-2 text-sm font-medium transition-colors disabled:opacity-50"
            >
              <FileUp className="h-4 w-4 text-blue-500" />
              Upload CSV / FITS
            </button>
          </div>
        </header>

        {uploadStatus && (
          <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-700 dark:text-emerald-300">
            {uploadStatus}
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
          <div className="lg:col-span-4 space-y-6">
            <form
              onSubmit={handleRunPipeline}
              className="bg-card border border-border rounded-xl p-6 space-y-6 shadow-sm"
            >
              <div className="space-y-4 border-b border-border pb-4">
                <h2 className="font-semibold text-lg flex items-center gap-2">
                  <SlidersHorizontal className="h-5 w-5 text-blue-500" />
                  Primary Configuration
                </h2>
                <div className="space-y-1.5">
                  <label htmlFor="an-target" className="text-xs font-medium text-muted-foreground">
                    Target Name
                  </label>
                  <input
                    id="an-target"
                    type="text"
                    placeholder={defaultCandidate}
                    value={targetName}
                    onChange={(e) => setTargetName(e.target.value)}
                    className={INPUT_CLS}
                  />
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="an-method" className="text-xs font-medium text-muted-foreground">
                    Detection Method
                  </label>
                  <select
                    id="an-method"
                    value={method}
                    onChange={(e) => setMethod(e.target.value)}
                    className={`${INPUT_CLS} bg-card`}
                  >
                    {DETECTION_METHODS.map((m) => (
                      <option key={m} value={m} className="bg-card text-foreground">
                        {m}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1.5">
                    <label htmlFor="an-srad" className="text-xs font-medium text-muted-foreground">
                      Stellar Rad (R⊙)
                    </label>
                    <input
                      id="an-srad"
                      type="number"
                      min="0.05"
                      step="0.01"
                      value={stellarRadius}
                      onChange={(e) => setStellarRadius(e.target.value)}
                      className={INPUT_CLS}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <label htmlFor="an-smass" className="text-xs font-medium text-muted-foreground">
                      Stellar Mass (M⊙)
                    </label>
                    <input
                      id="an-smass"
                      type="number"
                      min="0.05"
                      step="0.01"
                      value={stellarMass}
                      onChange={(e) => setStellarMass(e.target.value)}
                      className={INPUT_CLS}
                    />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1.5">
                    <label htmlFor="an-teff" className="text-xs font-medium text-muted-foreground">
                      Stellar Teff (K)
                    </label>
                    <input
                      id="an-teff"
                      type="number"
                      min="1000"
                      step="1"
                      value={stellarTeff}
                      onChange={(e) => setStellarTeff(e.target.value)}
                      className={INPUT_CLS}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <label htmlFor="an-dist" className="text-xs font-medium text-muted-foreground">
                      Orbital Dist (AU)
                    </label>
                    <input
                      id="an-dist"
                      type="number"
                      min="0.001"
                      step="0.01"
                      value={orbitalDistance}
                      onChange={(e) => setOrbitalDistance(e.target.value)}
                      className={INPUT_CLS}
                    />
                  </div>
                </div>
              </div>

              <div className="space-y-4 border-b border-border pb-4">
                <h3 className="font-semibold text-xs text-blue-600 dark:text-blue-400 uppercase tracking-wider">
                  {method} Parameters
                </h3>

                {method === 'Transit' && (
                  <div className="space-y-3">
                    <div className="grid grid-cols-2 gap-3">
                      <div className="space-y-1.5">
                        <label htmlFor="an-depth" className="text-xs font-medium text-muted-foreground">
                          Depth (ppm)
                        </label>
                        <input id="an-depth" type="number" min="0" step="0.1" value={transitDepth} onChange={(e) => setTransitDepth(e.target.value)} className={INPUT_CLS} />
                      </div>
                      <div className="space-y-1.5">
                        <label htmlFor="an-dur" className="text-xs font-medium text-muted-foreground">
                          Duration (hrs)
                        </label>
                        <input id="an-dur" type="number" min="0" step="0.1" value={transitDuration} onChange={(e) => setTransitDuration(e.target.value)} className={INPUT_CLS} />
                      </div>
                    </div>
                    <div className="grid grid-cols-2 gap-3">
                      <div className="space-y-1.5">
                        <label htmlFor="an-per" className="text-xs font-medium text-muted-foreground">
                          Period (days)
                        </label>
                        <input id="an-per" type="number" min="0.01" step="0.1" value={transitPeriod} onChange={(e) => setTransitPeriod(e.target.value)} className={INPUT_CLS} />
                      </div>
                      <div className="flex items-end pb-2">
                        <label className="flex items-center gap-2 cursor-pointer">
                          <input type="checkbox" checked={ttvFlag} onChange={(e) => setTtvFlag(e.target.checked)} className="h-4 w-4 accent-blue-600 rounded" />
                          <span className="text-xs font-medium text-muted-foreground">TTV Present</span>
                        </label>
                      </div>
                    </div>
                  </div>
                )}

                {method === 'Radial Velocity' && (
                  <div className="space-y-3">
                    <div className="space-y-1.5">
                      <label htmlFor="an-rv" className="text-xs font-medium text-muted-foreground">
                        Doppler Amplitude K (m/s)
                      </label>
                      <input id="an-rv" type="number" min="0" step="0.1" value={dopplerShift} onChange={(e) => setDopplerShift(e.target.value)} className={INPUT_CLS} />
                    </div>
                    <div className="space-y-1.5">
                      <label htmlFor="an-rvp" className="text-xs font-medium text-muted-foreground">
                        Orbital Period (days)
                      </label>
                      <input id="an-rvp" type="number" min="0.01" step="0.1" value={transitPeriod} onChange={(e) => setTransitPeriod(e.target.value)} className={INPUT_CLS} />
                    </div>
                  </div>
                )}

                {method === 'Direct Imaging' && (
                  <div className="space-y-1.5">
                    <label htmlFor="an-sep" className="text-xs font-medium text-muted-foreground">
                      Angular Separation (mas)
                    </label>
                    <input id="an-sep" type="number" min="0" step="1" value={angularSeparation} onChange={(e) => setAngularSeparation(e.target.value)} className={INPUT_CLS} />
                  </div>
                )}

                {method === 'Astrometry' && (
                  <div className="space-y-1.5">
                    <label htmlFor="an-wob" className="text-xs font-medium text-muted-foreground">
                      Astrometric Wobble (μas)
                    </label>
                    <input id="an-wob" type="number" min="0" step="0.1" value={astrometricWobble} onChange={(e) => setAstrometricWobble(e.target.value)} className={INPUT_CLS} />
                  </div>
                )}

                {method === 'Gravitational Microlensing' && (
                  <div className="space-y-1.5">
                    <label htmlFor="an-te" className="text-xs font-medium text-muted-foreground">
                      Einstein Crossing Time (days)
                    </label>
                    <input id="an-te" type="number" min="0.01" step="0.1" value={crossingTime} onChange={(e) => setCrossingTime(e.target.value)} className={INPUT_CLS} />
                  </div>
                )}

                {method === 'Orbital Phase Curve' && (
                  <div className="space-y-1.5">
                    <label htmlFor="an-pv" className="text-xs font-medium text-muted-foreground">
                      Phase Variation (ppm)
                    </label>
                    <input id="an-pv" type="number" min="0" step="0.1" value={phaseVariation} onChange={(e) => setPhaseVariation(e.target.value)} className={INPUT_CLS} />
                  </div>
                )}

                {method === 'Spectroscopic Detection' && (
                  <div className="grid grid-cols-2 gap-3">
                    <div className="space-y-1.5">
                      <label htmlFor="an-o2" className="text-xs font-medium text-muted-foreground">O₂ Fraction</label>
                      <input id="an-o2" type="number" min="0" max="1" step="any" value={compO2} onChange={(e) => setCompO2(e.target.value)} className={INPUT_CLS} />
                    </div>
                    <div className="space-y-1.5">
                      <label htmlFor="an-h2o" className="text-xs font-medium text-muted-foreground">H₂O Fraction</label>
                      <input id="an-h2o" type="number" min="0" max="1" step="any" value={compH2O} onChange={(e) => setCompH2O(e.target.value)} className={INPUT_CLS} />
                    </div>
                    <div className="space-y-1.5">
                      <label htmlFor="an-ch4" className="text-xs font-medium text-muted-foreground">CH₄ Fraction</label>
                      <input id="an-ch4" type="number" min="0" max="1" step="any" value={compCH4} onChange={(e) => setCompCH4(e.target.value)} className={INPUT_CLS} />
                    </div>
                    <div className="space-y-1.5">
                      <label htmlFor="an-o3" className="text-xs font-medium text-muted-foreground">O₃ Fraction</label>
                      <input id="an-o3" type="number" min="0" max="1" step="any" value={compO3} onChange={(e) => setCompO3(e.target.value)} className={INPUT_CLS} />
                    </div>
                  </div>
                )}
              </div>

              <div className="space-y-3">
                <h3 className="font-semibold text-xs text-emerald-600 dark:text-emerald-400 uppercase tracking-wider">
                  Candidate Validation
                </h3>
                <div className="grid grid-cols-2 gap-3">
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input type="checkbox" checked={anomalyCheck} onChange={(e) => setAnomalyCheck(e.target.checked)} className="h-4 w-4 accent-emerald-600 rounded" />
                    <span className="text-xs font-medium text-muted-foreground">Anomaly ML</span>
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input type="checkbox" checked={multiPlanet} onChange={(e) => setMultiPlanet(e.target.checked)} className="h-4 w-4 accent-emerald-600 rounded" />
                    <span className="text-xs font-medium text-muted-foreground">Multi-Planet</span>
                  </label>
                </div>
              </div>

              <button
                type="submit"
                disabled={isLoading}
                className="w-full h-10 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-medium flex items-center justify-center gap-2 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {isLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                {isLoading ? 'Processing Pipeline…' : 'Run Analysis'}
              </button>
            </form>
          </div>

          <div className="lg:col-span-8">
            <div className="bg-card border border-border rounded-xl p-6 min-h-[540px] flex flex-col shadow-sm">
              <div className="flex flex-wrap items-center justify-between border-b border-border pb-4 gap-3">
                <h2 className="font-semibold text-lg">Analysis Results</h2>
                {analysisId && (
                  <div className="flex items-center gap-2 text-xs">
                    <a
                      href={apiUrl(`/api/analysis/${analysisId}/report`)}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md border border-border hover:bg-accent transition-colors"
                    >
                      <Download className="h-3.5 w-3.5" /> HTML
                    </a>
                    <a
                      href={apiUrl(`/api/analysis/${analysisId}/csv`)}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md border border-border hover:bg-accent transition-colors"
                    >
                      <Download className="h-3.5 w-3.5" /> CSV
                    </a>
                    <a
                      href={apiUrl(`/api/analysis/${analysisId}/pdf`)}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md border border-border hover:bg-accent transition-colors"
                    >
                      <Download className="h-3.5 w-3.5" /> PDF
                    </a>
                  </div>
                )}
              </div>

              {error && (
                <div
                  role="alert"
                  className="mt-6 rounded-lg border border-red-500/25 bg-red-500/10 p-4 flex items-center gap-2 text-sm text-red-600 dark:text-red-400"
                >
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>{error}</span>
                </div>
              )}

              {!result && !isLoading && !error && (
                <div className="flex-1 flex flex-col items-center justify-center text-muted-foreground py-16 text-center">
                  <Sparkles className="h-10 w-10 text-blue-500/50 mb-4" />
                  <p className="font-medium text-foreground">Ready for pipeline execution</p>
                  <p className="text-sm mt-1">
                    Configure stellar and detection parameters, then click Run Analysis.
                  </p>
                </div>
              )}

              {isLoading && (
                <div className="flex-1 flex flex-col items-center justify-center text-blue-500 gap-3 py-16">
                  <Loader2 className="h-8 w-8 animate-spin" />
                  <p className="text-sm font-medium">Processing scientific pipeline…</p>
                </div>
              )}

              {result && !isLoading && (
                <div className="mt-6 animate-in fade-in slide-in-from-bottom-4 space-y-6">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <h3 className="text-2xl font-bold text-foreground">
                        {result.target_name || result.target}
                      </h3>
                      <p className="text-sm text-muted-foreground">Detection: {result.method}</p>
                    </div>
                    {result.validation?.validated ? (
                      <span className="px-3 py-1 rounded-full text-xs font-semibold bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30 flex items-center gap-1.5">
                        <CheckCircle className="h-3.5 w-3.5" /> Validated Candidate
                      </span>
                    ) : (
                      <span className="px-3 py-1 rounded-full text-xs font-semibold bg-red-500/15 text-red-600 dark:text-red-400 border border-red-500/30 flex items-center gap-1.5">
                        <AlertCircle className="h-3.5 w-3.5" /> High False Positive Risk
                      </span>
                    )}
                  </div>

                  <div>
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-2">
                      Physical Properties
                    </h4>
                    <PropertyEstimator
                      properties={result.properties}
                      densityGCm3={result.physics_cgs?.density_g_cm3 ?? null}
                    />
                  </div>

                  {result.special_outputs && Object.keys(result.special_outputs).length > 0 && (
                    <div>
                      <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-3">
                        Method Specific Output
                      </h4>
                      <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
                        {Object.entries(result.special_outputs).map(([k, v]) => (
                          <div key={k} className="p-3 bg-muted/40 border border-border rounded-lg">
                            <p className="text-xs text-muted-foreground capitalize">
                              {k.replace(/_/g, ' ')}
                            </p>
                            <p className="text-sm font-medium text-foreground mt-1 break-words">
                              {Array.isArray(v)
                                ? v.join(', ') || 'None'
                                : v && typeof v === 'object'
                                  ? JSON.stringify(v)
                                  : String(v ?? 'N/A')}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {result.validation && (
                    <div>
                      <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-3">
                        Validation & Models
                      </h4>
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                        <div className="p-4 bg-muted/40 border border-border rounded-lg">
                          <p className="text-xs text-muted-foreground">False Positive Prob.</p>
                          <p className="text-lg font-bold text-foreground mt-1">
                            {toFiniteNumber(result.validation.false_positive_prob) !== null
                              ? `${formatNum(result.validation.false_positive_prob * 100, 2)}%`
                              : 'N/A'}
                          </p>
                        </div>
                        <div className="p-4 bg-muted/40 border border-border rounded-lg">
                          <p className="text-xs text-muted-foreground">ML Anomaly Score</p>
                          <p className="text-lg font-bold text-foreground mt-1">
                            {toFiniteNumber(result.validation.anomaly_score) !== null
                              ? `${formatNum(result.validation.anomaly_score * 100, 1)}%`
                              : 'N/A'}
                          </p>
                        </div>
                        <div className="p-4 bg-muted/40 border border-border rounded-lg">
                          <p className="text-xs text-muted-foreground">Multi-Planet System</p>
                          <p className="text-lg font-bold text-foreground mt-1">
                            {result.validation.multi_planet_system ? 'Indicated' : 'Unlikely'}
                          </p>
                        </div>
                      </div>
                    </div>
                  )}

                  <HabitabilityScore habitability={result.habitability} />
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Analyzer;
