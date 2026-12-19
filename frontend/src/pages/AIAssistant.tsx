import { useEffect, useRef, useState } from 'react';
import { Bot, Loader2, Send, User } from 'lucide-react';
import { ApiError, apiFetch } from '../lib/api';
import { formatNum, toFiniteNumber } from '../lib/format';
import type { TargetLookupResponse } from '../types/api';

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
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);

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
        <header className="p-4 border-b border-border bg-muted/40 flex items-center gap-3 shrink-0">
          <div className="p-2 bg-blue-500/15 text-blue-600 dark:text-blue-400 rounded-lg">
            <Bot className="h-6 w-6" />
          </div>
          <div>
            <h1 className="font-semibold text-foreground">COSMOS Catalog Assistant</h1>
            <p className="text-xs text-muted-foreground">Live NASA Exoplanet Archive lookup</p>
          </div>
        </header>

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
            Catalog lookup mode — queries live NASA Exoplanet Archive records rather than a generative LLM.
          </p>
        </div>
      </div>
    </div>
  );
};

export default AIAssistant;
