import { NavLink } from 'react-router-dom';
import { X } from 'lucide-react';
import { sidebarNav } from '@/config/navigation';
import { OwlLogo } from './OwlLogo';
import { useAuth } from '@/context/AuthContext';
import { useRecognition } from '@/context/RecognitionContext';

function CameraState() {
  const { recognition, camera, socketConnected } = useRecognition();
  const state = recognition?.state;
  const on = state === 'running' && camera?.state === 'connected';
  const text = !socketConnected && !recognition ? 'Connecting to backend'
    : state === 'busy' ? 'Camera in use elsewhere'
      : state === 'error' ? 'Camera stopped with an error'
        : state === 'starting' ? 'Camera starting'
          : on ? (recognition?.source === 'demo' ? 'Demo camera on' : 'Camera on')
            : 'Camera off';
  const dot = on ? 'bg-success' : state === 'error' ? 'bg-danger' : state === 'starting' || state === 'busy' ? 'bg-warning' : 'bg-line';
  return (
    <p className="flex items-center gap-2 px-5 pb-3 text-xs text-muted" role="status">
      <span className={`h-2 w-2 rounded-full ${dot}`} aria-hidden />{text}
    </p>
  );
}

export function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { user } = useAuth();
  return (
    <>
      {open && <div className="fixed inset-0 z-30 bg-black/40 lg:hidden" onClick={onClose} aria-hidden />}
      <aside
        aria-label="Primary"
        className={`fixed inset-y-0 left-0 z-40 flex w-60 flex-col border-r border-line bg-surface transition-transform lg:static lg:translate-x-0 ${open ? 'translate-x-0' : '-translate-x-full'}`}
      >
        <button className="absolute right-3 top-3 rounded p-1 text-muted hover:bg-surface-2 lg:hidden" onClick={onClose} aria-label="Close menu"><X size={20} /></button>
        <div className="flex items-center gap-3 px-5 pb-6 pt-6">
          <span className="text-accent"><OwlLogo size={36} /></span>
          <div>
            <p className="text-lg font-semibold leading-tight tracking-tight text-ink">Owlnyx</p>
            <p className="text-xs text-muted">Adaptive Gesture Access</p>
          </div>
        </div>
        <nav className="flex-1 space-y-0.5 overflow-y-auto px-3">
          {sidebarNav.map(({ label, to, icon: Icon }) => (
            <NavLink key={to} to={to} end onClick={onClose}
              className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${isActive ? 'bg-accent-soft text-accent' : 'text-muted hover:bg-surface-2 hover:text-ink'}`}>
              <Icon size={19} aria-hidden />{label}
            </NavLink>
          ))}
        </nav>
        <CameraState />
        <div className="flex items-center gap-3 border-t border-line p-4">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-accent-soft font-medium text-accent" aria-hidden>
            {user?.name.charAt(0).toUpperCase() ?? '?'}
          </span>
          <div className="min-w-0 text-sm">
            <p className="truncate font-medium text-ink">{user?.name ?? 'Account'}</p>
            <p className="truncate text-xs text-muted">{user?.email}</p>
          </div>
        </div>
      </aside>
    </>
  );
}
