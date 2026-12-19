import { lazy, Suspense } from 'react';
import { BrowserRouter, Link, Route, Routes } from 'react-router-dom';
import { Loader2, Compass } from 'lucide-react';
import Layout from './components/layout/Layout';
import ErrorBoundary from './components/common/ErrorBoundary';
import { AuthProvider } from './context/AuthContext';

const Dashboard = lazy(() => import('./pages/Dashboard'));
const Explore = lazy(() => import('./pages/Explore'));
const Archive = lazy(() => import('./pages/Archive'));
const Discover = lazy(() => import('./pages/Discover'));
const SpaceHub = lazy(() => import('./pages/SpaceHub'));
const Stars = lazy(() => import('./pages/Stars'));
const Analyzer = lazy(() => import('./pages/Analyzer'));
const AIAssistant = lazy(() => import('./pages/AIAssistant'));
const Auth = lazy(() => import('./pages/Auth'));

const PageLoader = () => (
  <div className="flex-1 flex items-center justify-center p-12 text-muted-foreground">
    <div className="flex flex-col items-center gap-3 animate-in fade-in">
      <Loader2 className="h-7 w-7 animate-spin text-blue-500" />
      <span className="text-sm">Loading view…</span>
    </div>
  </div>
);

const NotFound = () => (
  <div className="flex-1 flex items-center justify-center p-6">
    <div className="max-w-md w-full rounded-2xl border border-border bg-card p-8 text-center shadow-lg space-y-4 animate-in fade-in slide-in-from-bottom-4">
      <div className="mx-auto w-14 h-14 rounded-full bg-red-500/10 text-destructive flex items-center justify-center">
        <Compass className="h-7 w-7" />
      </div>
      <h1 className="text-4xl font-bold tracking-tight">404</h1>
      <p className="text-muted-foreground text-sm">
        That sector of the archive does not exist.
      </p>
      <Link
        to="/"
        className="inline-flex items-center justify-center rounded-lg bg-blue-600 hover:bg-blue-700 text-white px-5 py-2.5 text-sm font-medium transition-colors"
      >
        Return to Dashboard
      </Link>
    </div>
  </div>
);

function App() {
  return (
    <ErrorBoundary>
      <AuthProvider>
        <BrowserRouter>
          <Suspense fallback={<PageLoader />}>
            <Routes>
              <Route path="/" element={<Layout />}>
                <Route index element={<Dashboard />} />
                <Route path="explore" element={<Explore />} />
                <Route path="archive" element={<Archive />} />
                <Route path="discover" element={<Discover />} />
                <Route path="space" element={<SpaceHub />} />
                <Route path="stars" element={<Stars />} />
                <Route path="analyze" element={<Analyzer />} />
                <Route path="ai" element={<AIAssistant />} />
                <Route path="auth" element={<Auth />} />
                <Route path="*" element={<NotFound />} />
              </Route>
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AuthProvider>
    </ErrorBoundary>
  );
}

export default App;
