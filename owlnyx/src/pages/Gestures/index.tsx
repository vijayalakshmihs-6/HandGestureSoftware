import { useMemo, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { Link2, Pencil, PlusCircle, Search, Trash2 } from 'lucide-react';
import { ConfirmDialog, Dialog } from '@/components/common/Dialog';
import { EmptyState } from '@/components/common/EmptyState';
import { PageHeader } from '@/components/common/PageHeader';
import { Switch } from '@/components/common/Toggle';
import { HandGlyph } from '@/components/gestures/HandGlyph';
import { useProfiles } from '@/context/ProfileContext';
import { useLiveEvent } from '@/context/RecognitionContext';
import { errorMessage, useToast } from '@/context/ToastContext';
import { api, type Gesture } from '@/services/api';

type Filter = 'all' | 'builtin' | 'custom';
const KIND_LABEL: Record<Gesture['kind'], string> = {
  builtin: 'Built-in pose',
  builtin_pose: 'Ready-made pose',
  builtin_motion: 'Movement',
  custom: 'Your recording',
};

function GestureCard({ gesture, onRename, onDelete }: { gesture: Gesture; onRename: () => void; onDelete: () => void }) {
  const { activeProfile, mappings, refresh } = useProfiles();
  const toast = useToast();
  const event = useLiveEvent();
  const [saving, setSaving] = useState(false);
  const seen = event?.detected && event.gesture_label === gesture.id;
  const mapping = mappings[gesture.id];

  async function toggle(enabled: boolean) {
    if (!activeProfile) return;
    setSaving(true);
    try {
      await api.updateGesture(activeProfile.id, gesture.id, { enabled });
      await refresh();
      toast.success(`${gesture.name} is ${enabled ? 'on' : 'off'}.`);
    } catch (cause) {
      toast.error(errorMessage(cause, 'The change could not be saved.'));
    } finally {
      setSaving(false);
    }
  }

  return (
    <li className={`card flex flex-col p-4 transition-colors ${seen ? 'border-accent ring-2 ring-accent/30' : ''} ${gesture.enabled ? '' : 'bg-surface-2/40'}`}>
      <div className="flex items-start gap-3">
        <HandGlyph gesture={gesture} size={56} active={Boolean(seen)} />
        <div className="min-w-0 flex-1">
          <h3 className={`truncate font-medium ${gesture.enabled ? 'text-ink' : 'text-muted'}`}>{gesture.name}</h3>
          <p className="text-xs text-muted">{KIND_LABEL[gesture.kind]}{seen ? ', in view now' : ''}</p>
        </div>
        <Switch checked={gesture.enabled} disabled={saving} onChange={(next) => void toggle(next)} label={`${gesture.name} on`} />
      </div>
      <p className="mt-3 flex-1 text-sm text-muted">{gesture.description}</p>
      <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
        {gesture.kind === 'custom' && <span>{gesture.sample_count ?? 0} recorded frames</span>}
        {gesture.desktop_default && <span>Desktop app: {gesture.desktop_default}</span>}
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-line pt-3">
        <Link to={`/mappings?gesture=${encodeURIComponent(gesture.id)}`} className="inline-flex min-w-0 flex-1 items-center gap-1.5 text-sm text-accent hover:underline">
          <Link2 size={14} className="shrink-0" aria-hidden />
          <span className="truncate">{mapping?.enabled ? mapping.summary ?? mapping.action_type : 'Map an action'}</span>
        </Link>
        {gesture.kind === 'custom' && (
          <>
            <button className="rounded-lg p-1.5 text-muted hover:bg-surface-2 hover:text-ink" onClick={onRename} aria-label={`Rename ${gesture.name}`} type="button"><Pencil size={15} aria-hidden /></button>
            <button className="rounded-lg p-1.5 text-muted hover:bg-danger/10 hover:text-danger" onClick={onDelete} aria-label={`Delete ${gesture.name}`} type="button"><Trash2 size={15} aria-hidden /></button>
          </>
        )}
      </div>
    </li>
  );
}

export default function GesturesPage() {
  const { activeProfile, gestures, loading, error, refresh } = useProfiles();
  const toast = useToast();
  const [filter, setFilter] = useState<Filter>('all');
  const [query, setQuery] = useState('');
  const [renaming, setRenaming] = useState<Gesture | null>(null);
  const [newName, setNewName] = useState('');
  const [deleting, setDeleting] = useState<Gesture | null>(null);

  const shown = useMemo(() => gestures.filter((gesture) => {
    if (filter === 'custom' && gesture.kind !== 'custom') return false;
    if (filter === 'builtin' && gesture.kind === 'custom') return false;
    const text = `${gesture.name} ${gesture.description ?? ''}`.toLowerCase();
    return text.includes(query.trim().toLowerCase());
  }), [gestures, filter, query]);
  const customCount = gestures.filter((gesture) => gesture.kind === 'custom').length;

  async function rename(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!renaming || !activeProfile) return;
    try {
      await api.updateGesture(activeProfile.id, renaming.id, { name: newName.trim() });
      await refresh();
      toast.success(`Renamed to “${newName.trim()}”.`);
      setRenaming(null);
    } catch (cause) {
      toast.error(errorMessage(cause, 'The gesture could not be renamed.'));
    }
  }

  async function remove() {
    if (!deleting || !activeProfile) return;
    try {
      await api.deleteGesture(activeProfile.id, deleting.id);
      await refresh();
      toast.success(`Deleted “${deleting.name}”.`);
    } catch (cause) {
      toast.error(errorMessage(cause, 'The gesture could not be deleted.'));
    }
  }

  const filters: [Filter, string][] = [['all', `All (${gestures.length})`], ['builtin', 'Built-in'], ['custom', `Yours (${customCount})`]];

  return (
    <>
      <PageHeader
        title="Gestures"
        description={`What the recognizer listens for in your “${activeProfile?.name ?? '…'}” profile. Turn off any you don’t use, so they can’t be recognized by accident.`}
        actions={<Link className="btn-primary" to="/gestures/enroll"><PlusCircle size={16} aria-hidden />Record a gesture</Link>}
      />
      {error && <p className="mb-4 text-sm text-danger" role="alert">{error}</p>}
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <div className="flex rounded-lg border border-line bg-surface p-0.5" role="tablist" aria-label="Show">
          {filters.map(([value, label]) => (
            <button
              key={value}
              role="tab"
              aria-selected={filter === value}
              onClick={() => setFilter(value)}
              className={`rounded-md px-3 py-1.5 text-sm font-medium ${filter === value ? 'bg-accent-soft text-accent' : 'text-muted hover:text-ink'}`}
              type="button"
            >
              {label}
            </button>
          ))}
        </div>
        <label className="relative ml-auto w-full sm:w-64">
          <span className="sr-only">Search gestures</span>
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" aria-hidden />
          <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search gestures" className="input pl-9" />
        </label>
      </div>

      {loading ? (
        <p className="text-sm text-muted" role="status">Loading gestures…</p>
      ) : shown.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={Search}
            title={filter === 'custom' && !query ? 'No gestures of your own yet' : 'No gestures match'}
            description={filter === 'custom' && !query ? 'Record a pose with your camera, and it works alongside the built-in ones.' : 'Try another word, or show all gestures.'}
            action={filter === 'custom' && !query ? <Link className="btn-primary" to="/gestures/enroll"><PlusCircle size={16} aria-hidden />Record a gesture</Link> : undefined}
          />
        </div>
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {shown.map((gesture) => (
            <GestureCard
              key={gesture.id}
              gesture={gesture}
              onRename={() => { setRenaming(gesture); setNewName(gesture.name); }}
              onDelete={() => setDeleting(gesture)}
            />
          ))}
        </ul>
      )}

      <Dialog
        open={renaming !== null}
        title="Rename gesture"
        onClose={() => setRenaming(null)}
        footer={
          <>
            <button className="btn-secondary" type="button" onClick={() => setRenaming(null)}>Cancel</button>
            <button className="btn-primary" type="submit" form="rename-gesture" disabled={!newName.trim()}>Save name</button>
          </>
        }
      >
        <form id="rename-gesture" onSubmit={(event) => void rename(event)}>
          <label className="block text-sm font-medium text-ink">
            Name
            <input className="input mt-1.5" maxLength={64} value={newName} onChange={(event) => setNewName(event.target.value)} />
          </label>
        </form>
      </Dialog>
      <ConfirmDialog
        open={deleting !== null}
        title={`Delete “${deleting?.name ?? ''}”?`}
        description="Its recording and any action mapped to it are removed from this profile. This can’t be undone."
        confirmLabel="Delete gesture"
        danger
        onConfirm={remove}
        onClose={() => setDeleting(null)}
      />
    </>
  );
}
