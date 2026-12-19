import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { LogOut, Menu, Moon, Search, Sun, User, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', end: true },
  { to: '/explore', label: 'Explore', end: false },
  { to: '/archive', label: 'Archive', end: false },
  { to: '/discover', label: 'Discovery Lab', end: false },
  { to: '/space', label: 'Space Hub', end: false },
  { to: '/stars', label: 'Solar System', end: false },
  { to: '/analyze', label: 'Analyzer', end: false },
  { to: '/ai', label: 'AI', end: false },
];

const Navbar = () => {
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [isDark, setIsDark] = useState(() =>
    typeof document !== 'undefined' ? document.documentElement.classList.contains('dark') : true
  );
  const [searchQuery, setSearchQuery] = useState('');
  const menuRef = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setIsMobileMenuOpen(false);
    };
    const onClickOutside = (e: MouseEvent) => {
      if (isMobileMenuOpen && menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setIsMobileMenuOpen(false);
      }
    };
    document.addEventListener('keydown', onKeyDown);
    document.addEventListener('mousedown', onClickOutside);
    return () => {
      document.removeEventListener('keydown', onKeyDown);
      document.removeEventListener('mousedown', onClickOutside);
    };
  }, [isMobileMenuOpen]);

  const toggleTheme = () => {
    const nextDark = !isDark;
    document.documentElement.classList.toggle('dark', nextDark);
    setIsDark(nextDark);
    try {
      localStorage.setItem('cosmos_theme', nextDark ? 'dark' : 'light');
    } catch {
      // ignore storage errors
    }
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchQuery.trim();
    setIsMobileMenuOpen(false);
    navigate(q ? `/explore?query=${encodeURIComponent(q)}` : '/explore');
  };

  const userInitial = user?.display_name?.trim()?.[0]?.toUpperCase() || user?.email?.[0]?.toUpperCase();

  return (
    <nav
      ref={menuRef}
      className="sticky top-0 z-50 w-full border-b border-border bg-background/80 backdrop-blur-md transition-colors"
    >
      <div className="flex h-16 items-center px-4 md:px-6 gap-4 md:gap-8 justify-between">
        <Link
          to="/"
          className="flex items-center gap-2.5 text-foreground font-bold text-xl tracking-tight hover:opacity-90 transition-opacity"
        >
          <img src="/cosmos-icon.svg" alt="" className="h-7 w-7 rounded-lg shadow-sm" />
          <span className="hidden sm:inline bg-gradient-to-r from-blue-500 to-indigo-400 bg-clip-text text-transparent">
            COSMOS
          </span>
        </Link>

        <div className="hidden md:flex flex-1 items-center gap-6 text-sm font-medium text-muted-foreground">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                isActive
                  ? 'text-foreground font-semibold transition-colors'
                  : 'hover:text-foreground transition-colors'
              }
            >
              {item.label}
            </NavLink>
          ))}
        </div>

        <div className="flex items-center gap-2 sm:gap-3">
          <form onSubmit={handleSearch} className="relative hidden sm:block">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
            <input
              type="search"
              aria-label="Search exoplanet targets"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search targets..."
              className="h-9 w-44 lg:w-64 rounded-lg border border-border bg-muted/50 px-8 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring transition-all"
            />
          </form>

          <button
            type="button"
            onClick={toggleTheme}
            aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            title={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            className="p-2 rounded-full border border-transparent hover:bg-accent hover:border-border transition-colors"
          >
            {isDark ? (
              <Sun className="h-5 w-5 text-foreground" />
            ) : (
              <Moon className="h-5 w-5 text-foreground" />
            )}
          </button>

          {user ? (
            <div className="flex items-center gap-1.5">
              <div
                title={`${user.display_name} (${user.email})`}
                className="h-9 w-9 rounded-full bg-blue-600 text-white text-sm font-semibold flex items-center justify-center shadow-sm"
              >
                {userInitial || <User className="h-4 w-4" />}
              </div>
              <button
                type="button"
                onClick={logout}
                aria-label="Sign out"
                title="Sign out"
                className="p-2 rounded-full hover:bg-accent text-muted-foreground hover:text-foreground transition-colors"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <NavLink
              to="/auth"
              aria-label="Sign in or register"
              title="Sign in or register"
              className="h-9 w-9 rounded-full bg-muted/60 border border-border flex items-center justify-center text-foreground hover:bg-accent transition-colors"
            >
              <User className="h-4 w-4" />
            </NavLink>
          )}

          <button
            type="button"
            aria-label={isMobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={isMobileMenuOpen}
            className="md:hidden p-2 -mr-2 rounded-lg hover:bg-accent transition-colors"
            onClick={() => setIsMobileMenuOpen((v) => !v)}
          >
            {isMobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {isMobileMenuOpen && (
        <div className="md:hidden border-t border-b border-border bg-background/95 backdrop-blur-xl absolute top-16 left-0 w-full shadow-lg animate-in fade-in">
          <div className="flex flex-col p-4 gap-2 text-sm font-medium">
            <form onSubmit={handleSearch} className="relative mb-2 sm:hidden">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
              <input
                type="search"
                aria-label="Search exoplanet targets"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search targets..."
                className="w-full h-9 rounded-lg border border-border bg-muted/50 pl-9 pr-3 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
              />
            </form>
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setIsMobileMenuOpen(false)}
                className={({ isActive }) =>
                  `px-4 py-3 rounded-lg transition-colors ${
                    isActive
                      ? 'bg-accent text-foreground font-semibold'
                      : 'text-muted-foreground hover:bg-muted/60 hover:text-foreground'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </div>
        </div>
      )}
    </nav>
  );
};

export default Navbar;
