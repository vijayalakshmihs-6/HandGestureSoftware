import { useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { LogOut, Menu, Search } from 'lucide-react';
import { pageTitles } from '@/config/navigation';
import { ThemeToggle } from './ThemeToggle';
import { ProfileSwitcher } from './ProfileSwitcher';
import { useAuth } from '@/context/AuthContext';
import { useRecognition } from '@/context/RecognitionContext';

const isMac = typeof navigator !== 'undefined' && /mac|iphone|ipad/i.test(navigator.platform || navigator.userAgent);

export function Topbar({ onMenu, onSearch }: { onMenu: () => void; onSearch: () => void }) {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { logout } = useAuth();
  const { socketConnected } = useRecognition();
  const [logoutError, setLogoutError] = useState<string | null>(null);

  async function signOut() {
    setLogoutError(null);
    try {
      await logout();
    } catch (error) {
      setLogoutError(error instanceof Error ? error.message : 'Sign out could not reach the backend.');
    } finally {
      navigate('/login', { replace: true });
    }
  }

  return (
    <header className="flex h-16 shrink-0 items-center gap-3 border-b border-line bg-surface px-4 sm:px-8">
      <button className="rounded-lg p-2 text-muted hover:bg-surface-2 lg:hidden" onClick={onMenu} aria-label="Open menu"><Menu size={22} /></button>
      <p className="font-semibold text-ink">{pageTitles[pathname] ?? 'Owlnyx'}</p>
      {!socketConnected && (
        <span className="hidden items-center gap-1.5 rounded-full bg-warning/15 px-2.5 py-0.5 text-xs font-medium text-warning md:inline-flex" role="status">
          Reconnecting to the backend…
        </span>
      )}
      <button
        type="button"
        onClick={onSearch}
        className="ml-auto hidden h-9 min-w-56 items-center gap-2 rounded-lg border border-line px-3 text-sm text-muted hover:bg-surface-2 md:flex"
        aria-label="Search and run commands"
      >
        <Search size={15} aria-hidden />
        <span className="flex-1 text-left">Search or jump to</span>
        <kbd className="rounded border border-line px-1.5 text-xs">{isMac ? '⌘' : 'Ctrl'} K</kbd>
      </button>
      {logoutError && <span className="sr-only" role="status">{logoutError}</span>}
      <div className="ml-auto flex items-center gap-2 md:ml-0">
        <button type="button" onClick={onSearch} className="flex h-9 w-9 items-center justify-center rounded-lg border border-line text-muted hover:bg-surface-2 md:hidden" aria-label="Search and run commands">
          <Search size={17} aria-hidden />
        </button>
        <ProfileSwitcher />
        <ThemeToggle />
        <button className="btn-secondary h-9 px-2.5" onClick={() => void signOut()} aria-label="Sign out" title="Sign out">
          <LogOut size={16} aria-hidden />
        </button>
      </div>
    </header>
  );
}
