import { Outlet, useLocation } from 'react-router-dom';
import BottomNav from './BottomNav';
import Navbar from './Navbar';

const Layout = () => {
  const { pathname } = useLocation();
  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col font-sans selection:bg-blue-500/30">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[100] focus:rounded-lg focus:bg-blue-600 focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-white focus:shadow-lg"
      >
        Skip to main content
      </a>
      <Navbar />
      <main id="main-content" className="flex-1 flex flex-col min-h-0 min-w-0 overflow-x-hidden pb-24 md:pb-0">
        <div key={pathname} className="page-transition flex-1 flex flex-col min-h-0 min-w-0">
          <Outlet />
        </div>
      </main>
      <BottomNav />
    </div>
  );
};

export default Layout;
