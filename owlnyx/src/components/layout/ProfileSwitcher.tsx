import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, ChevronsUpDown, Layers } from 'lucide-react';
import { useProfiles } from '@/context/ProfileContext';
import { errorMessage, useToast } from '@/context/ToastContext';

export function ProfileSwitcher() {
  const { profiles, activeProfile, activate } = useProfiles();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (event: MouseEvent | KeyboardEvent) => {
      if (event instanceof KeyboardEvent ? event.key === 'Escape' : !root.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener('mousedown', close);
    document.addEventListener('keydown', close);
    return () => {
      document.removeEventListener('mousedown', close);
      document.removeEventListener('keydown', close);
    };
  }, [open]);

  async function choose(id: string, name: string) {
    setOpen(false);
    if (id === activeProfile?.id) return;
    setBusy(true);
    try {
      await activate(id);
      toast.success(`Switched to the “${name}” profile.`);
    } catch (cause) {
      toast.error(errorMessage(cause, 'The profile could not be switched.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="relative" ref={root}>
      <button
        type="button"
        className="flex max-w-[12rem] items-center gap-2 rounded-lg border border-line px-3 py-1.5 text-sm text-ink hover:bg-surface-2 disabled:opacity-60"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={`Profile: ${activeProfile?.name ?? 'loading'}. Switch profile`}
        disabled={busy || !activeProfile}
        onClick={() => setOpen((value) => !value)}
      >
        <Layers size={15} className="shrink-0 text-muted" aria-hidden />
        <span className="truncate font-medium">{activeProfile?.name ?? '…'}</span>
        <ChevronsUpDown size={14} className="shrink-0 text-muted" aria-hidden />
      </button>
      {open && (
        <div className="popover-in absolute right-0 z-40 mt-2 w-64 rounded-xl border border-line bg-surface p-1.5 shadow-xl">
          <p className="px-2.5 pb-1.5 pt-1 text-xs text-muted">Recognition uses the active profile</p>
          <ul role="listbox" aria-label="Profiles">
            {profiles.map((profile) => (
              <li key={profile.id} role="option" aria-selected={profile.active}>
                <button
                  type="button"
                  onClick={() => void choose(profile.id, profile.name)}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-sm text-ink hover:bg-surface-2"
                >
                  <span className="min-w-0 flex-1 truncate">{profile.name}</span>
                  {profile.active && <Check size={15} className="text-accent" aria-hidden />}
                </button>
              </li>
            ))}
          </ul>
          <Link to="/settings#profiles" onClick={() => setOpen(false)} className="mt-1 block rounded-lg border-t border-line px-2.5 py-2 text-sm text-accent hover:bg-surface-2">
            Manage profiles
          </Link>
        </div>
      )}
    </div>
  );
}
