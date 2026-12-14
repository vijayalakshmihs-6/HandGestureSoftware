import { useEffect, useMemo, useState, type FormEvent, type KeyboardEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  AppWindow, Ban, Braces, Download, Globe, Keyboard, Loader2, Music2, Pencil, Search, Trash2, Type, type LucideIcon,
} from 'lucide-react';
import { Dialog } from '@/components/common/Dialog';
import { PageHeader } from '@/components/common/PageHeader';
import { Switch } from '@/components/common/Toggle';
import { HandGlyph } from '@/components/gestures/HandGlyph';
import { useProfiles } from '@/context/ProfileContext';
import { errorMessage, useToast } from '@/context/ToastContext';
import { saveFile } from '@/lib/files';
import { chordFromKey } from '@/lib/keys';
import { api, type ActionCatalog, type ActionMapping, type Gesture } from '@/services/api';

const TYPE_ICONS: Record<string, LucideIcon> = {
  none: Ban, system: Music2, media: Music2, keyboard_shortcut: Keyboard, launch_app: AppWindow,
  open_url: Globe, type_text: Type, custom: Braces,
};
const FALLBACK_CATALOG: ActionCatalog = {
  types: [
    { id: 'none', label: 'Do nothing', field: null },
    { id: 'system', label: 'Built-in action', field: 'action' },
    { id: 'keyboard_shortcut', label: 'Press a shortcut', field: 'keys' },
    { id: 'launch_app', label: 'Open an app', field: 'path' },
    { id: 'open_url', label: 'Open a website', field: 'url' },
    { id: 'type_text', label: 'Type text', field: 'text' },
    { id: 'custom', label: 'Custom data', field: null },
  ],
  system_actions: [],
  media_actions: [],
};
// These have a fixed job in the desktop app, so a mapping for them is kept here only.
const DESKTOP_FIXED = new Set(['OPEN_PALM', 'POINTER', 'PINCH']);

interface Draft { type: string; value: string; json: string; enabled: boolean }

function draftFrom(mapping: ActionMapping | undefined): Draft {
  if (!mapping) return { type: 'system', value: '', json: '{}', enabled: true };
  const config = mapping.action_config;
  const value = ['action', 'keys', 'path', 'url', 'text'].map((field) => config[field]).find((item) => typeof item === 'string');
  return {
    type: mapping.action_type === 'media' ? 'system' : mapping.action_type,
    value: typeof value === 'string' ? value : '',
    json: JSON.stringify(config, null, 2),
    enabled: mapping.enabled,
  };
}

function MappingEditor({ gesture, mapping, catalog, onClose }: {
  gesture: Gesture; mapping?: ActionMapping; catalog: ActionCatalog; onClose: () => void;
}) {
  const { activeProfile, refreshMappings } = useProfiles();
  const toast = useToast();
  const [draft, setDraft] = useState<Draft>(() => draftFrom(mapping));
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const field = catalog.types.find((type) => type.id === draft.type)?.field ?? null;
  const update = (patch: Partial<Draft>) => { setError(null); setDraft((current) => ({ ...current, ...patch })); };

  function captureKey(event: KeyboardEvent<HTMLButtonElement>) {
    if (!recording) return;
    event.preventDefault();
    if (event.key === 'Escape' && !event.ctrlKey && !event.altKey && !event.metaKey && !event.shiftKey) {
      setRecording(false);
      return;
    }
    const chord = chordFromKey(event);
    if (chord) {
      update({ value: chord });
      setRecording(false);
    }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!activeProfile) return;
    let config: Record<string, unknown> = {};
    if (draft.type === 'custom') {
      try {
        const parsed: unknown = JSON.parse(draft.json);
        if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) throw new Error('Custom data must be a JSON object, such as {"note": "…"}.');
        config = parsed as Record<string, unknown>;
      } catch (cause) {
        setError(cause instanceof SyntaxError ? 'Custom data is not valid JSON.' : errorMessage(cause, 'Custom data is not valid.'));
        return;
      }
    } else if (field) {
      config = { [field]: draft.value };
    }
    setBusy(true);
    try {
      await api.saveMapping(activeProfile.id, gesture.id, { action_type: draft.type, action_config: config, enabled: draft.enabled });
      await refreshMappings();
      toast.success(`Saved the action for ${gesture.name}.`);
      onClose();
    } catch (cause) {
      setError(errorMessage(cause, 'The action could not be saved.'));
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!activeProfile) return;
    setBusy(true);
    try {
      await api.deleteMapping(activeProfile.id, gesture.id);
      await refreshMappings();
      toast.success(`Removed the action for ${gesture.name}.`);
      onClose();
    } catch (cause) {
      setError(errorMessage(cause, 'The action could not be removed.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog
      open
      wide
      title={`What should ${gesture.name} do?`}
      description="Saved with this profile. The browser never runs it: download the profile for the desktop app to use it there."
      onClose={busy ? () => undefined : onClose}
      footer={
        <>
          {mapping && <button className="btn-secondary mr-auto" type="button" onClick={() => void remove()} disabled={busy}><Trash2 size={15} aria-hidden />Remove</button>}
          <button className="btn-secondary" type="button" onClick={onClose} disabled={busy}>Cancel</button>
          <button className="btn-primary" type="submit" form="mapping-form" disabled={busy}>
            {busy && <Loader2 size={15} className="animate-spin" aria-hidden />}Save action
          </button>
        </>
      }
    >
      <form id="mapping-form" className="space-y-5" onSubmit={(event) => void save(event)}>
        <fieldset>
          <legend className="text-sm font-medium text-ink">Action</legend>
          <div className="mt-2 grid gap-2 sm:grid-cols-2">
            {catalog.types.map((type) => {
              const Icon = TYPE_ICONS[type.id] ?? Braces;
              const selected = draft.type === type.id;
              return (
                <label key={type.id} className={`flex cursor-pointer items-center gap-3 rounded-lg border px-3 py-2.5 text-sm ${selected ? 'border-accent bg-accent-soft text-ink' : 'border-line text-ink hover:bg-surface-2'}`}>
                  <input type="radio" name="action-type" className="sr-only" checked={selected} onChange={() => update({ type: type.id, value: '' })} />
                  <Icon size={17} className={selected ? 'text-accent' : 'text-muted'} aria-hidden />
                  {type.label}
                </label>
              );
            })}
          </div>
        </fieldset>

        {draft.type === 'system' && (
          <label className="block text-sm font-medium text-ink">
            Built-in action
            <select className="input mt-1.5" value={draft.value} onChange={(event) => update({ value: event.target.value })} required>
              <option value="" disabled>Choose an action</option>
              {catalog.system_actions.map((action) => <option key={action.id} value={action.id}>{action.label}</option>)}
            </select>
          </label>
        )}
        {draft.type === 'keyboard_shortcut' && (
          <div>
            <label className="block text-sm font-medium text-ink" htmlFor="shortcut">Shortcut</label>
            <div className="mt-1.5 flex gap-2">
              <input id="shortcut" className="input flex-1" value={draft.value} onChange={(event) => update({ value: event.target.value })} placeholder="ctrl+shift+s" autoComplete="off" />
              <button type="button" className={recording ? 'btn-primary' : 'btn-secondary'} onClick={() => setRecording((value) => !value)} onKeyDown={captureKey}>
                <Keyboard size={15} aria-hidden />{recording ? 'Press the keys…' : 'Record'}
              </button>
            </div>
            <p className="mt-1.5 text-xs text-muted">Type it with + between keys, or press Record and then the keys. Esc cancels.</p>
          </div>
        )}
        {draft.type === 'launch_app' && (
          <label className="block text-sm font-medium text-ink">
            App
            <input className="input mt-1.5" value={draft.value} onChange={(event) => update({ value: event.target.value })} placeholder="notepad.exe, or a full path" required />
          </label>
        )}
        {draft.type === 'open_url' && (
          <label className="block text-sm font-medium text-ink">
            Web address
            <input className="input mt-1.5" type="url" value={draft.value} onChange={(event) => update({ value: event.target.value })} placeholder="https://calendar.google.com" required />
          </label>
        )}
        {draft.type === 'type_text' && (
          <label className="block text-sm font-medium text-ink">
            Text to type
            <textarea className="input mt-1.5 min-h-24" value={draft.value} maxLength={1000} onChange={(event) => update({ value: event.target.value })} required />
            <span className="mt-1.5 block text-xs font-normal text-muted">It may be private, so it’s never shown in activity or logs. The desktop app asks before allowing typed text.</span>
          </label>
        )}
        {draft.type === 'custom' && (
          <label className="block text-sm font-medium text-ink">
            Custom data (JSON)
            <textarea className="input mt-1.5 min-h-28 font-mono text-xs" value={draft.json} onChange={(event) => update({ json: event.target.value })} spellCheck={false} />
            <span className="mt-1.5 block text-xs font-normal text-muted">For your own tools that read the profile export. The desktop app ignores it.</span>
          </label>
        )}
        {draft.type === 'none' && <p className="text-sm text-muted">The gesture is still recognized and shown in activity, but does nothing.</p>}

        <label className="flex items-start gap-3 text-sm text-ink">
          <input type="checkbox" className="mt-0.5 accent-accent" checked={draft.enabled} onChange={(event) => update({ enabled: event.target.checked })} />
          <span>Use this action<span className="block text-xs text-muted">When off, it’s kept but the desktop download uses the default instead.</span></span>
        </label>
        {DESKTOP_FIXED.has(gesture.id) && (
          <p className="rounded-lg bg-surface-2 p-3 text-xs text-muted">{gesture.desktop_default || 'This pose has a fixed job in the desktop app'}, so this action is saved here but not used there.</p>
        )}
        {error && <p className="rounded-lg border border-danger/30 bg-danger/10 p-3 text-sm text-ink" role="alert">{error}</p>}
      </form>
    </Dialog>
  );
}

export default function MappingsPage() {
  const { activeProfile, gestures, mappings, refreshMappings } = useProfiles();
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const [catalog, setCatalog] = useState<ActionCatalog>(FALLBACK_CATALOG);
  const [query, setQuery] = useState('');
  const [savingId, setSavingId] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);
  const editingId = params.get('gesture');
  const editing = gestures.find((gesture) => gesture.id === editingId);

  useEffect(() => {
    api.actionCatalog().then(setCatalog).catch(() => undefined);
  }, []);

  const shown = useMemo(
    () => gestures.filter((gesture) => gesture.name.toLowerCase().includes(query.trim().toLowerCase())),
    [gestures, query],
  );
  const mappedCount = Object.values(mappings).filter((mapping) => mapping.enabled).length;

  function edit(gestureId: string | null) {
    setParams(gestureId ? { gesture: gestureId } : {}, { replace: true });
  }

  async function setEnabled(gesture: Gesture, mapping: ActionMapping, enabled: boolean) {
    if (!activeProfile) return;
    setSavingId(gesture.id);
    try {
      await api.saveMapping(activeProfile.id, gesture.id, { action_type: mapping.action_type, action_config: mapping.action_config, enabled });
      await refreshMappings();
    } catch (cause) {
      toast.error(errorMessage(cause, 'The change could not be saved.'));
    } finally {
      setSavingId(null);
    }
  }

  async function downloadForDesktop() {
    if (!activeProfile) return;
    setDownloading(true);
    try {
      saveFile(await api.exportDesktopSettings(activeProfile.id));
      toast.info('Downloaded settings.json. Quit the desktop app, then replace user_data/settings.json with it.');
    } catch (cause) {
      toast.error(errorMessage(cause, 'The download failed.'));
    } finally {
      setDownloading(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Mappings"
        description="Choose what each gesture should do. The browser only stores your choices; the Hand Gesture Control desktop app is what carries them out."
        actions={
          <button className="btn-secondary" type="button" onClick={() => void downloadForDesktop()} disabled={downloading || !activeProfile}>
            {downloading ? <Loader2 size={16} className="animate-spin" aria-hidden /> : <Download size={16} aria-hidden />}Download for desktop app
          </button>
        }
      />
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <p className="text-sm text-muted">{mappedCount} of {gestures.length} gestures have an action in “{activeProfile?.name ?? '…'}”.</p>
        <label className="relative ml-auto w-full sm:w-64">
          <span className="sr-only">Search gestures</span>
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" aria-hidden />
          <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search gestures" className="input pl-9" />
        </label>
      </div>
      <ul className="card divide-y divide-line">
        {shown.map((gesture) => {
          const mapping = mappings[gesture.id];
          const Icon = mapping ? TYPE_ICONS[mapping.action_type] ?? Braces : null;
          return (
            <li key={gesture.id} className="flex flex-wrap items-center gap-4 px-4 py-3 sm:px-5">
              <HandGlyph gesture={gesture} size={44} />
              <div className="min-w-40 flex-1">
                <p className={`font-medium ${gesture.enabled ? 'text-ink' : 'text-muted'}`}>{gesture.name}</p>
                <p className="flex items-center gap-1.5 text-sm text-muted">
                  {Icon && <Icon size={14} aria-hidden />}
                  {mapping ? mapping.summary ?? mapping.action_type : 'No action'}
                  {!gesture.enabled && ' (gesture is off)'}
                </p>
              </div>
              {mapping && (
                <Switch checked={mapping.enabled} disabled={savingId === gesture.id} onChange={(next) => void setEnabled(gesture, mapping, next)} label={`Use the action for ${gesture.name}`} />
              )}
              <button className="btn-secondary px-3 py-1.5" type="button" onClick={() => edit(gesture.id)}>
                <Pencil size={14} aria-hidden />{mapping ? 'Edit' : 'Add action'}
              </button>
            </li>
          );
        })}
        {shown.length === 0 && <li className="p-6 text-center text-sm text-muted">No gestures match “{query}”.</li>}
      </ul>
      {editing && (
        <MappingEditor key={editing.id} gesture={editing} mapping={mappings[editing.id]} catalog={catalog} onClose={() => edit(null)} />
      )}
    </>
  );
}
