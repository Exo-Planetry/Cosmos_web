import { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { LogOut, Moon, Search, Sun, User } from 'lucide-react';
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
  const [isDark, setIsDark] = useState(() =>
    typeof document !== 'undefined' ? document.documentElement.classList.contains('dark') : true
  );
  const [searchQuery, setSearchQuery] = useState('');
  const navigate = useNavigate();
  const { user, logout } = useAuth();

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
    navigate(q ? `/explore?query=${encodeURIComponent(q)}` : '/explore');
  };

  const userInitial = user?.display_name?.trim()?.[0]?.toUpperCase() || user?.email?.[0]?.toUpperCase();

  return (
    <nav className="hidden md:block sticky top-0 z-50 w-full border-b border-border/80 bg-background/80 backdrop-blur-xl transition-colors">
      <div className="flex h-16 items-center px-6 gap-6 justify-between">
        <Link
          to="/"
          className="flex items-center gap-2.5 text-foreground font-bold text-lg tracking-tight hover:opacity-85 transition-opacity shrink-0"
        >
          <img src="/cosmos-icon.svg" alt="" className="h-7 w-7 rounded-lg shadow-sm" />
          <span className="bg-gradient-to-r from-blue-500 to-indigo-400 bg-clip-text text-transparent">
            COSMOS
          </span>
        </Link>

        <div className="flex flex-1 items-center gap-5 text-sm font-medium text-muted-foreground min-w-0 overflow-x-auto no-scrollbar">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `whitespace-nowrap transition-colors duration-200 ${
                  isActive
                    ? 'text-foreground font-semibold'
                    : 'hover:text-foreground'
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </div>

        <div className="flex items-center gap-2.5 shrink-0">
          <form onSubmit={handleSearch} className="relative hidden lg:block">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
            <input
              type="search"
              aria-label="Search exoplanet targets"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search targets..."
              className="h-9 w-52 xl:w-64 rounded-full border border-border/80 bg-muted/50 px-8 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring transition-all"
            />
          </form>

          <button
            type="button"
            onClick={toggleTheme}
            aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            title={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            className="p-2 rounded-full border border-transparent hover:bg-accent hover:border-border/80 transition-colors"
          >
            {isDark ? (
              <Sun className="h-[18px] w-[18px] text-foreground" />
            ) : (
              <Moon className="h-[18px] w-[18px] text-foreground" />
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
              className="h-9 w-9 rounded-full bg-muted/60 border border-border/80 flex items-center justify-center text-foreground hover:bg-accent transition-colors"
            >
              <User className="h-4 w-4" />
            </NavLink>
          )}
        </div>
      </div>
    </nav>
  );
};

export default Navbar;
