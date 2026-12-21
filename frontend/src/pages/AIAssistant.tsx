import { useEffect, useRef, useState } from 'react';
import { Bot, Cpu, Loader2, Send, User } from 'lucide-react';
import { ApiError, apiFetch } from '../lib/api';
import { fetchModelsFromSupabase } from '../lib/supabaseFallback';
import { formatNum, toFiniteNumber } from '../lib/format';
import SourceBadge from '../components/common/SourceBadge';
import type { TargetLookupResponse } from '../types/api';

interface RegistryModel {
  model_name: string;
  version: string;
  kind: string;
  architecture?: string | null;
  dataset_version?: string | null;
  approval_status: string;
  evaluation_metrics: Record<string, unknown>;
  scientific_limitations?: string | null;
}

interface PredictResult {
  status: string;
  model_name: string;
  task: string;
  prediction: string;
  probability_positive?: number | null;
  decision_score?: number | null;
  missing_features?: string[];
  disclaimer: string;
}

const PREDICT_PRESETS = [
  {
    label: 'Kepler-22 b-like (KOI)',
    model_name: 'kepler-koi-gradient-boosting',
    features: {
      koi_period: 289.86, koi_duration: 7.4, koi_depth: 492, koi_impact: 0.25,
      koi_prad: 2.38, koi_teq: 262, koi_insol: 1.11, koi_model_snr: 35.0,
      koi_steff: 5518, koi_slogg: 4.44, koi_srad: 0.98,
    },
  },
  {
    label: 'Earth-like Proxy (HWC)',
    model_name: 'hwc-habitability-proxy-gb',
    features: {
      p_mass: 1.0, p_radius: 1.0, p_period: 365.25, p_semi_major_axis: 1.0,
      p_eccentricity: 0.017, p_flux: 1.0, p_temp_equil: 255.0,
      s_temperature: 5778, s_radius: 1.0, s_mass: 1.0, s_luminosity: 1.0, s_metallicity: 0.0,
    },
  },
  {
    label: 'Anomaly Check (Earth)',
    model_name: 'catalog-anomaly-isolation-forest',
    features: {
      pl_rade: 1.0, pl_bmasse: 1.0, pl_orbper: 365.25, pl_eqt: 255.0, pl_insol: 1.0, st_teff: 5778,
    },
  },
];

interface ChatMessage {
  id: string;
  role: 'assistant' | 'user';
  text: string;
}

const QUICK_PROMPTS = [
  'Tell me about TRAPPIST-1 e',
  'Analyze Kepler-22 b',
  'What is K2-18 b',
  'Search for TOI-700 d',
];

const INITIAL_MESSAGES: ChatMessage[] = [
  {
    id: 'welcome',
    role: 'assistant',
    text: 'Hello! I am the COSMOS Catalog Assistant. Ask me about any confirmed exoplanet (e.g. "Tell me about Kepler-22 b") and I will look up its live NASA archive parameters.',
  },
];

const makeId = () =>
  typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

const AIAssistant = () => {
  const [messages, setMessages] = useState<ChatMessage[]>(INITIAL_MESSAGES);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [models, setModels] = useState<RegistryModel[]>([]);
  const [modelsError, setModelsError] = useState('');
  const [predicting, setPredicting] = useState<string | null>(null);
  const [predictResult, setPredictResult] = useState<PredictResult | null>(null);
  const [predictError, setPredictError] = useState('');
  const [activeTab, setActiveTab] = useState<'assistant' | 'models'>('assistant');
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    apiFetch<{ data?: RegistryModel[] }>('/api/v1/ml/models', { signal: controller.signal })
      .then((res) => {
        setModels(res.data || []);
        setModelsError('');
      })
      .catch(async (err) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        const sbModels = await fetchModelsFromSupabase();
        if (sbModels?.length) {
          setModels(sbModels);
          setModelsError('');
        } else {
          setModelsError(err instanceof Error ? err.message : 'Unable to load model registry.');
        }
      });
    return () => controller.abort();
  }, []);

  const runPresetPredict = async (preset: (typeof PREDICT_PRESETS)[number]) => {
    setPredicting(preset.label);
    setPredictError('');
    setPredictResult(null);
    try {
      const res = await apiFetch<PredictResult>('/api/v1/ml/predict', {
        method: 'POST',
        body: JSON.stringify({ model_name: preset.model_name, features: preset.features }),
      });
      setPredictResult(res);
    } catch (err) {
      setPredictError(err instanceof Error ? err.message : 'Prediction failed.');
    } finally {
      setPredicting(null);
    }
  };

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  useEffect(() => {
    return () => abortRef.current?.abort();
  }, []);

  const submitQuery = async (raw: string) => {
    const prompt = raw.trim();
    if (!prompt || isLoading) return;

    setMessages((prev) => [...prev, { id: makeId(), role: 'user', text: prompt }]);
    setInput('');
    setIsLoading(true);

    const targetSearch = prompt
      .replace(/^(analyze|tell me about|what is|search for|lookup|find)\s+/i, '')
      .replace(/[?!.]+$/, '')
      .trim();

    if (!targetSearch) {
      setMessages((prev) => [
        ...prev,
        {
          id: makeId(),
          role: 'assistant',
          text: 'Please include a planet name, such as "Kepler-186 f" or "TRAPPIST-1 e".',
        },
      ]);
      setIsLoading(false);
      return;
    }

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const data = await apiFetch<TargetLookupResponse>(
        `/api/targets/${encodeURIComponent(targetSearch)}`,
        { signal: controller.signal }
      );

      if (data.status === 'Success' && data.data) {
        const p = data.data;
        const mass = toFiniteNumber(p.pl_masse) !== null ? `${formatNum(p.pl_masse, 2)} M⊕` : 'Unknown';
        const rad = toFiniteNumber(p.pl_rade) !== null ? `${formatNum(p.pl_rade, 2)} R⊕` : 'Unknown';
        const per = toFiniteNumber(p.pl_orbper) !== null ? `${formatNum(p.pl_orbper, 2)} days` : 'Unknown';
        const year = p.disc_year != null && p.disc_year !== '' ? String(Math.round(Number(p.disc_year))) : 'Unknown';
        const text = `Catalog telemetry for ${p.pl_name || targetSearch}: Mass ${mass}, Radius ${rad}, Orbital Period ${per}, Discovery Year ${year}.`;
        setMessages((prev) => [...prev, { id: makeId(), role: 'assistant', text }]);
      } else {
        setMessages((prev) => [
          ...prev,
          {
            id: makeId(),
            role: 'assistant',
            text: `I couldn't find confirmed catalog telemetry for "${targetSearch}".`,
          },
        ]);
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      const reason =
        err instanceof ApiError && err.status === 404
          ? `No archive match was found for "${targetSearch}". Try a full designation like "Kepler-22 b".`
          : err instanceof Error
            ? `Unable to retrieve telemetry: ${err.message}`
            : 'Unable to connect to the COSMOS backend.';
      setMessages((prev) => [...prev, { id: makeId(), role: 'assistant', text: reason }]);
    } finally {
      if (!controller.signal.aborted) setIsLoading(false);
    }
  };

  const handleSend = (e: React.FormEvent) => {
    e.preventDefault();
    submitQuery(input);
  };

  return (
    <div className="flex-1 p-4 md:p-8 flex flex-col h-[calc(100dvh-4rem)] min-h-0">
      <div className="max-w-4xl mx-auto w-full flex-1 min-h-0 flex flex-col bg-card border border-border rounded-2xl overflow-hidden shadow-sm animate-in fade-in">
        <header className="p-4 border-b border-border bg-muted/40 flex flex-wrap items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-blue-500/15 text-blue-600 dark:text-blue-400 rounded-lg">
              <Bot className="h-6 w-6" />
            </div>
            <div>
              <h1 className="font-semibold text-foreground">COSMOS AI</h1>
              <p className="text-xs text-muted-foreground">Exoplanet lookup and ML models</p>
            </div>
          </div>
          <div role="tablist" aria-label="AI workspace sections" className="flex rounded-lg border border-border bg-background p-0.5 text-xs">
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'assistant'}
              onClick={() => setActiveTab('assistant')}
              className={`px-3 py-1.5 rounded-md font-medium transition-colors ${activeTab === 'assistant' ? 'bg-blue-600 text-white' : 'text-muted-foreground hover:text-foreground'}`}
            >
              Catalog Lookup
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'models'}
              onClick={() => setActiveTab('models')}
              className={`px-3 py-1.5 rounded-md font-medium inline-flex items-center gap-1.5 transition-colors ${activeTab === 'models' ? 'bg-blue-600 text-white' : 'text-muted-foreground hover:text-foreground'}`}
            >
              <Cpu className="h-3.5 w-3.5" />
              Models ({models.length})
            </button>
          </div>
        </header>

        {activeTab === 'models' ? (
          <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5">
            <p className="text-xs text-muted-foreground">
              Approved and validated models run live predictions. Research models stay inactive until trained on labeled light curves.
            </p>

            {/* Interactive Prediction Panel */}
            <div className="rounded-xl border border-blue-500/25 bg-blue-500/5 p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-foreground">Run Live Model Prediction</h2>
                <span className="text-[11px] text-muted-foreground">POST /api/v1/ml/predict</span>
              </div>
              <div className="flex flex-wrap gap-2">
                {PREDICT_PRESETS.map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    disabled={predicting !== null}
                    onClick={() => runPresetPredict(preset)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-700 text-white disabled:opacity-50 transition-colors"
                  >
                    {predicting === preset.label && <Loader2 className="h-3 w-3 animate-spin" />}
                    {preset.label}
                  </button>
                ))}
              </div>
              {predictError && (
                <p role="alert" className="text-xs text-red-600 dark:text-red-400">
                  {predictError}
                </p>
              )}
              {predictResult && (
                <div className="rounded-lg border border-border bg-card p-3.5 text-xs space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-foreground">{predictResult.model_name}</span>
                    <SourceBadge status="validated" label={predictResult.prediction} />
                  </div>
                  {predictResult.probability_positive != null && (
                    <p>Positive class probability: <strong>{(predictResult.probability_positive * 100).toFixed(1)}%</strong></p>
                  )}
                  {predictResult.decision_score != null && (
                    <p>IsolationForest decision score: <strong>{predictResult.decision_score.toFixed(4)}</strong></p>
                  )}
                  <p className="text-[11px] text-muted-foreground">{predictResult.disclaimer}</p>
                </div>
              )}
            </div>

            {modelsError && (
              <div role="alert" className="rounded-lg border border-red-500/25 bg-red-500/10 p-3 text-xs text-red-600 dark:text-red-400">
                {modelsError}
              </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {models.map((m) => {
                const roc = m.evaluation_metrics?.roc_auc;
                const pr = m.evaluation_metrics?.pr_auc;
                const f1 = m.evaluation_metrics?.f1;
                const fitted = m.evaluation_metrics?.complete_cases_fitted;
                return (
                  <div key={`${m.model_name}-${m.version}`} className="rounded-xl border border-border bg-muted/20 p-4 space-y-2.5">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <h2 className="font-semibold text-sm text-foreground truncate">{m.model_name}</h2>
                        <p className="text-xs text-muted-foreground">v{m.version} · {m.architecture || m.kind}</p>
                      </div>
                      <SourceBadge status={m.approval_status} />
                    </div>
                    {(roc !== undefined || pr !== undefined || f1 !== undefined || fitted !== undefined) && (
                      <div className="flex flex-wrap gap-3 text-xs pt-1">
                        {roc !== undefined && <span>ROC-AUC: <strong>{Number(roc).toFixed(4)}</strong></span>}
                        {pr !== undefined && <span>PR-AUC: <strong>{Number(pr).toFixed(4)}</strong></span>}
                        {f1 !== undefined && <span>F1: <strong>{Number(f1).toFixed(4)}</strong></span>}
                        {fitted !== undefined && <span>Fitted: <strong>{String(fitted)}</strong></span>}
                      </div>
                    )}
                    {m.scientific_limitations && (
                      <p className="text-[11px] text-muted-foreground leading-relaxed">{m.scientific_limitations}</p>
                    )}
                  </div>
                );
              })}
              {models.length === 0 && (
                <p className="text-sm text-muted-foreground col-span-full py-8 text-center">
                  No model registry records returned by the backend.
                </p>
              )}
            </div>
          </div>
        ) : (
        <>

        <div className="flex-1 overflow-y-auto p-4 space-y-5">
          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex gap-3 ${msg.role === 'user' ? 'flex-row-reverse' : 'flex-row'}`}
            >
              <div
                className={`flex-shrink-0 h-8 w-8 rounded-full flex items-center justify-center ${
                  msg.role === 'user'
                    ? 'bg-primary text-primary-foreground shadow-sm'
                    : 'bg-blue-500/15 text-blue-600 dark:text-blue-400'
                }`}
              >
                {msg.role === 'user' ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
              </div>
              <div
                className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                  msg.role === 'user'
                    ? 'bg-blue-600 text-white rounded-tr-sm'
                    : 'bg-muted/60 border border-border text-foreground rounded-tl-sm'
                }`}
              >
                {msg.text}
              </div>
            </div>
          ))}

          {isLoading && (
            <div className="flex gap-3 flex-row">
              <div className="flex-shrink-0 h-8 w-8 rounded-full flex items-center justify-center bg-blue-500/15 text-blue-600 dark:text-blue-400">
                <Bot className="h-4 w-4" />
              </div>
              <div className="rounded-2xl px-4 py-3 bg-muted/60 border border-border text-foreground rounded-tl-sm flex items-center gap-2">
                <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
                <span className="text-sm text-muted-foreground">Querying archive…</span>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        <div className="p-4 bg-background border-t border-border shrink-0 space-y-3">
          {messages.length <= 2 && (
            <div className="flex flex-wrap gap-2">
              {QUICK_PROMPTS.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => submitQuery(q)}
                  disabled={isLoading}
                  className="text-xs px-3 py-1.5 rounded-full border border-border bg-muted/40 hover:bg-accent text-muted-foreground hover:text-foreground transition-colors disabled:opacity-50"
                >
                  {q}
                </button>
              ))}
            </div>
          )}
          <form onSubmit={handleSend} className="relative flex items-center">
            <input
              type="text"
              aria-label="Ask about an exoplanet"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about an exoplanet (e.g. Kepler-22 b)..."
              className="w-full bg-muted/40 border border-border rounded-full pl-5 pr-12 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-ring transition-all text-foreground placeholder:text-muted-foreground"
            />
            <button
              type="submit"
              aria-label="Send message"
              disabled={!input.trim() || isLoading}
              className="absolute right-2 p-2 rounded-full bg-blue-600 hover:bg-blue-700 text-white disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
          <p className="text-center text-[11px] text-muted-foreground">
            Catalog lookup queries live NASA Exoplanet Archive records.
          </p>
        </div>
        </>
        )}
      </div>
    </div>
  );
};

export default AIAssistant;
