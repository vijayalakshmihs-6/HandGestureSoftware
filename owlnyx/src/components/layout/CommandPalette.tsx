import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Camera, CameraOff, CornerDownLeft, Layers, LogOut, Moon, MonitorPlay, Search, type LucideIcon } from 'lucide-react';
import { sidebarNav } from '@/config/navigation';
import { useAuth } from '@/context/AuthContext';
import { useProfiles } from '@/context/ProfileContext';
import { useRecognition } from '@/context/RecognitionContext';
import { errorMessage, useToast } from '@/context/ToastContext';
import { useTheme } from '@/hooks/useTheme';

interface Command {
  id: string;
  label: string;
  group: string;
  icon: LucideIcon;
  keywords?: string;
  run: () => unknown;
}

function score(command: Command, query: string): number {
  if (!query) return 1;
  const haystack = `${command.label} ${command.keywords ?? ''} ${command.group}`.toLowerCase();
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.every((word) => haystack.includes(word))) return 0;
  return command.label.toLowerCase().startsWith(words[0]) ? 2 : 1;
}

export function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const navigate = useNavigate();
  const recognition = useRecognition();
  const { profiles, activate } = useProfiles();
  const { logout } = useAuth();
  const { toggle } = useTheme();
  const toast = useToast();
  const [query, setQuery] = useState('');
  const [index, setIndex] = useState(0);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setQuery('');
      setIndex(0);
      setTimeout(() => input.current?.focus(), 0);
    }
  }, [open]);

  const commands = useMemo<Command[]>(() => {
    const report = (promise: Promise<unknown>, failure: string) =>
      promise.catch((cause: unknown) => toast.error(errorMessage(cause, failure)));
    const list: Command[] = sidebarNav.map((item) => ({
      id: `go:${item.to}`, label: item.label, group: 'Go to', icon: item.icon, keywords: item.keywords,
      run: () => navigate(item.to),
    }));
    if (recognition.running) {
      list.unshift({ id: 'stop', label: 'Stop the camera', group: 'Camera', icon: CameraOff, keywords: 'off end',
        run: () => report(recognition.stop(), 'The camera could not be stopped.') });
    } else {
      list.unshift(
        { id: 'start', label: 'Start the camera', group: 'Camera', icon: Camera, keywords: 'on webcam begin',
          run: () => report(recognition.start('camera'), 'The camera could not be started.') },
        { id: 'demo', label: 'Start the demo camera', group: 'Camera', icon: MonitorPlay, keywords: 'try sample no webcam',
          run: () => report(recognition.start('demo'), 'The demo camera could not be started.') },
      );
    }
    for (const profile of profiles) {
      if (profile.active) continue;
      list.push({ id: `profile:${profile.id}`, label: `Switch to ${profile.name}`, group: 'Profiles', icon: Layers,
        keywords: 'profile activate use', run: () => report(activate(profile.id), 'The profile could not be switched.') });
    }
    list.push(
      { id: 'theme', label: 'Switch light or dark theme', group: 'Appearance', icon: Moon, keywords: 'dark light mode colour color', run: toggle },
      { id: 'logout', label: 'Sign out', group: 'Account', icon: LogOut, keywords: 'log out leave',
        run: () => report(logout().then(() => navigate('/login', { replace: true })), 'Signing out failed.') },
    );
    return list;
  }, [navigate, recognition, profiles, activate, toggle, logout, toast]);

  const results = useMemo(
    () => commands
      .map((command) => ({ command, rank: score(command, query) }))
      .filter((item) => item.rank > 0)
      .sort((a, b) => b.rank - a.rank)
      .map((item) => item.command),
    [commands, query],
  );

  useEffect(() => setIndex(0), [query]);
  if (!open) return null;

  function run(command: Command | undefined) {
    if (!command) return;
    onClose();
    void command.run();
  }

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/40 px-4 pt-[12vh]" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <div role="dialog" aria-modal="true" aria-label="Command menu" className="dialog-in w-full max-w-lg overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl">
        <div className="flex items-center gap-3 border-b border-line px-4">
          <Search size={18} className="text-muted" aria-hidden />
          <input
            ref={input}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'ArrowDown') { event.preventDefault(); setIndex((i) => Math.min(i + 1, results.length - 1)); }
              if (event.key === 'ArrowUp') { event.preventDefault(); setIndex((i) => Math.max(i - 1, 0)); }
              if (event.key === 'Enter') { event.preventDefault(); run(results[index]); }
              if (event.key === 'Escape') onClose();
            }}
            placeholder="Type a command or page"
            aria-label="Search commands"
            aria-controls="command-results"
            aria-activedescendant={results[index] ? `command-${results[index].id}` : undefined}
            className="h-14 flex-1 bg-transparent text-base text-ink outline-none placeholder:text-subtle"
          />
          <kbd className="rounded border border-line px-1.5 py-0.5 text-xs text-muted">Esc</kbd>
        </div>
        <ul id="command-results" role="listbox" className="max-h-80 overflow-y-auto p-2">
          {results.length === 0 && <li className="px-3 py-6 text-center text-sm text-muted">Nothing matches “{query}”.</li>}
          {results.map((command, position) => {
            const Icon = command.icon;
            const selected = position === index;
            return (
              <li
                key={command.id}
                id={`command-${command.id}`}
                role="option"
                aria-selected={selected}
                onMouseEnter={() => setIndex(position)}
                onClick={() => run(command)}
                className={`flex cursor-pointer items-center gap-3 rounded-lg px-3 py-2.5 text-sm ${selected ? 'bg-accent-soft text-ink' : 'text-ink'}`}
              >
                <Icon size={17} className={selected ? 'text-accent' : 'text-muted'} aria-hidden />
                <span className="flex-1">{command.label}</span>
                <span className="text-xs text-subtle">{command.group}</span>
                {selected && <CornerDownLeft size={14} className="text-muted" aria-hidden />}
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
