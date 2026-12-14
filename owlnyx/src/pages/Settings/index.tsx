import { useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Check, Copy, Download, LogOut, MonitorSmartphone, Pencil, Plus, Trash2, Upload } from 'lucide-react';
import { ConfirmDialog, Dialog } from '@/components/common/Dialog';
import { PageHeader } from '@/components/common/PageHeader';
import { StatusBadge } from '@/components/common/StatusBadge';
import { Toggle } from '@/components/common/Toggle';
import { PasswordField, PasswordStrength } from '@/components/common/PasswordField';
import { useAuth } from '@/context/AuthContext';
import { useProfiles } from '@/context/ProfileContext';
import { errorMessage, useToast } from '@/context/ToastContext';
import { readJsonFile, saveFile } from '@/lib/files';
import { describeDevice, formatDateTime, timeAgo } from '@/lib/format';
import { api, type DeviceSession, type Profile, type ProfileSettings } from '@/services/api';

const SECTIONS = [
  ['profiles', 'Profiles'],
  ['recognition', 'Recognition'],
  ['account', 'Account'],
  ['devices', 'Signed-in devices'],
  ['privacy', 'Data and privacy'],
] as const;

function Section({ id, title, description, children }: { id: string; title: string; description: string; children: ReactNode }) {
  return (
    <section id={id} className="card scroll-mt-6 p-5 sm:p-6" aria-labelledby={`${id}-heading`}>
      <h2 id={`${id}-heading`} className="text-lg font-semibold tracking-tight text-ink">{title}</h2>
      <p className="mt-1 max-w-prose text-sm text-muted">{description}</p>
      <div className="mt-5">{children}</div>
    </section>
  );
}

function ProfilesSection() {
  const { profiles, refresh, activate } = useProfiles();
  const toast = useToast();
  const [newName, setNewName] = useState('');
  const [busy, setBusy] = useState(false);
  const [renaming, setRenaming] = useState<Profile | null>(null);
  const [rename, setRename] = useState('');
  const [deleting, setDeleting] = useState<Profile | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  async function run(action: () => Promise<unknown>, success: string, failure: string) {
    setBusy(true);
    try {
      await action();
      await refresh();
      toast.success(success);
      return true;
    } catch (cause) {
      toast.error(errorMessage(cause, failure));
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = newName.trim();
    if (await run(() => api.createProfile(name), `Created the “${name}” profile.`, 'The profile could not be created.')) setNewName('');
  }

  async function importFile(file: File | undefined) {
    if (!file) return;
    try {
      const data = await readJsonFile(file);
      await run(async () => {
        const created = await api.importProfile(data);
        toast.info(`Imported as “${created.name}”.`);
      }, 'Profile imported.', 'The profile could not be imported.');
    } catch (cause) {
      toast.error(errorMessage(cause, 'That file could not be read.'));
    } finally {
      if (fileInput.current) fileInput.current.value = '';
    }
  }

  async function exportProfile(profile: Profile) {
    try {
      saveFile(await api.exportProfile(profile.id));
    } catch (cause) {
      toast.error(errorMessage(cause, 'The export failed.'));
    }
  }

  return (
    <Section id="profiles" title="Profiles" description="Each profile has its own gestures, actions and preferences, such as one for work and one for presenting. Recognition always uses the active one.">
      <ul className="divide-y divide-line rounded-xl border border-line">
        {profiles.map((profile) => (
          <li key={profile.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
            <div className="min-w-40 flex-1">
              <p className="flex items-center gap-2 font-medium text-ink">
                {profile.name}
                {profile.active && <StatusBadge tone="success">Active</StatusBadge>}
              </p>
              <p className="text-xs text-muted">
                {profile.custom_count ?? 0} of your own gestures{profile.updated_at ? `, changed ${timeAgo(profile.updated_at)}` : ''}
              </p>
            </div>
            <div className="flex flex-wrap gap-1">
              {!profile.active && (
                <button className="btn-secondary px-3 py-1.5" type="button" disabled={busy}
                  onClick={() => void run(() => activate(profile.id), `“${profile.name}” is now active.`, 'The profile could not be activated.')}>
                  <Check size={14} aria-hidden />Make active
                </button>
              )}
              <button className="icon-btn" type="button" aria-label={`Rename ${profile.name}`} title="Rename" onClick={() => { setRenaming(profile); setRename(profile.name); }}><Pencil size={15} aria-hidden /></button>
              <button className="icon-btn" type="button" aria-label={`Duplicate ${profile.name}`} title="Duplicate" disabled={busy}
                onClick={() => void run(() => api.duplicateProfile(profile.id), `Duplicated “${profile.name}”.`, 'The profile could not be duplicated.')}>
                <Copy size={15} aria-hidden />
              </button>
              <button className="icon-btn" type="button" aria-label={`Export ${profile.name}`} title="Export" onClick={() => void exportProfile(profile)}><Download size={15} aria-hidden /></button>
              <button className="icon-btn hover:!bg-danger/10 hover:!text-danger" type="button" aria-label={`Delete ${profile.name}`} title="Delete" disabled={busy || profiles.length <= 1} onClick={() => setDeleting(profile)}>
                <Trash2 size={15} aria-hidden />
              </button>
            </div>
          </li>
        ))}
      </ul>
      <div className="mt-5 flex flex-wrap items-end gap-3">
        <form className="flex min-w-64 flex-1 gap-2" onSubmit={(event) => void create(event)}>
          <label className="flex-1 text-sm font-medium text-ink">
            New profile
            <input className="input mt-1.5" maxLength={64} value={newName} onChange={(event) => setNewName(event.target.value)} placeholder="For example, Presenting" />
          </label>
          <button className="btn-primary self-end" disabled={busy || !newName.trim()} type="submit"><Plus size={16} aria-hidden />Create</button>
        </form>
        <input ref={fileInput} type="file" accept="application/json,.json" className="sr-only" tabIndex={-1} aria-hidden onChange={(event) => void importFile(event.target.files?.[0])} />
        <button className="btn-secondary" type="button" disabled={busy} onClick={() => fileInput.current?.click()}><Upload size={16} aria-hidden />Import a profile</button>
      </div>
      <p className="mt-3 text-xs text-muted">An export holds the profile’s preferences, actions, and the shape of each recorded gesture. It never contains camera pictures.</p>

      <Dialog
        open={renaming !== null}
        title="Rename profile"
        onClose={() => setRenaming(null)}
        footer={<>
          <button className="btn-secondary" type="button" onClick={() => setRenaming(null)}>Cancel</button>
          <button className="btn-primary" type="submit" form="rename-profile" disabled={!rename.trim() || busy}>Save name</button>
        </>}
      >
        <form id="rename-profile" onSubmit={(event) => {
          event.preventDefault();
          if (!renaming) return;
          void run(() => api.renameProfile(renaming.id, rename.trim()), 'Profile renamed.', 'The profile could not be renamed.')
            .then((ok) => ok && setRenaming(null));
        }}>
          <label className="block text-sm font-medium text-ink">Name<input className="input mt-1.5" maxLength={64} value={rename} onChange={(event) => setRename(event.target.value)} /></label>
        </form>
      </Dialog>
      <ConfirmDialog
        open={deleting !== null}
        title={`Delete “${deleting?.name ?? ''}”?`}
        description={`Its recorded gestures and actions are deleted too.${deleting?.active ? ' Another profile becomes active.' : ''} This can’t be undone, so export it first if you might want it back.`}
        confirmLabel="Delete profile"
        danger
        onConfirm={async () => { if (deleting) await run(() => api.deleteProfile(deleting.id), 'Profile deleted.', 'The profile could not be deleted.'); }}
        onClose={() => setDeleting(null)}
      />
    </Section>
  );
}

function RecognitionSection() {
  const { activeProfile } = useProfiles();
  const toast = useToast();
  const [settings, setSettings] = useState<ProfileSettings | null>(null);
  const [saved, setSaved] = useState<ProfileSettings | null>(null);
  const [busy, setBusy] = useState(false);

  const activeId = activeProfile?.id;
  useEffect(() => {
    if (!activeId) return;
    api.profileSettings(activeId).then((value) => { setSettings(value); setSaved(value); }).catch(() => undefined);
  }, [activeId]);

  const changed = settings && saved && JSON.stringify(settings) !== JSON.stringify(saved);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!activeProfile || !settings) return;
    setBusy(true);
    try {
      const next = await api.updateProfileSettings(activeProfile.id, settings);
      setSettings(next);
      setSaved(next);
      toast.success('Recognition preferences saved.');
    } catch (cause) {
      toast.error(errorMessage(cause, 'The preferences could not be saved.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section id="recognition" title="Recognition" description={`Preferences for the “${activeProfile?.name ?? '…'}” profile. Changes apply straight away, even while the camera is on.`}>
      {!settings ? <p className="text-sm text-muted">Loading…</p> : (
        <form className="space-y-6" onSubmit={(event) => void save(event)}>
          <label className="block text-sm font-medium text-ink">
            Swipe distance <span className="font-normal tabular-nums text-muted">{Math.round(settings.swipe_distance * 100)}% of the picture’s width</span>
            <input className="mt-3 w-full accent-accent" max="0.6" min="0.08" step="0.01" type="range" value={settings.swipe_distance}
              onChange={(event) => setSettings({ ...settings, swipe_distance: Number(event.target.value) })} />
            <span className="mt-1 flex justify-between text-xs font-normal text-muted"><span>Short swipes count</span><span>Only long swipes count</span></span>
          </label>
          <Toggle label="Show the camera picture" hint="When off, the live view draws only your tracked hand. Useful when sharing your screen." checked={settings.show_preview}
            onChange={(value) => setSettings({ ...settings, show_preview: value })} />
          <Toggle label="Practice mode in the desktop app" hint="Saved with the profile, for the desktop download. Gestures are shown but nothing really happens." checked={settings.practice_mode}
            onChange={(value) => setSettings({ ...settings, practice_mode: value })} />
          <button className="btn-primary" disabled={busy || !changed} type="submit">Save preferences</button>
        </form>
      )}
    </Section>
  );
}

function AccountSection() {
  const { user, updateUser } = useAuth();
  const toast = useToast();
  const [name, setName] = useState(user?.name ?? '');
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function saveName(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    try {
      updateUser(await api.updateAccount(name.trim()));
      toast.success('Name saved.');
    } catch (cause) {
      toast.error(errorMessage(cause, 'Your name could not be saved.'));
    } finally {
      setBusy(false);
    }
  }

  async function changePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    if (next !== confirmation) {
      setError('The new passwords don’t match.');
      return;
    }
    setBusy(true);
    try {
      const result = await api.changePassword(current, next);
      setCurrent(''); setNext(''); setConfirmation('');
      toast.success(result.signed_out_sessions
        ? `Password changed. ${result.signed_out_sessions} other ${result.signed_out_sessions === 1 ? 'device was' : 'devices were'} signed out.`
        : 'Password changed.');
    } catch (cause) {
      setError(errorMessage(cause, 'Your password could not be changed.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section id="account" title="Account" description={`Signed in as ${user?.email ?? ''}. Accounts live only in this backend’s database, on this computer.`}>
      <form className="flex flex-wrap items-end gap-2" onSubmit={(event) => void saveName(event)}>
        <label className="min-w-56 flex-1 text-sm font-medium text-ink">
          Name
          <input className="input mt-1.5" maxLength={64} value={name} onChange={(event) => setName(event.target.value)} autoComplete="name" />
        </label>
        <button className="btn-secondary" type="submit" disabled={busy || !name.trim() || name.trim() === user?.name}>Save name</button>
      </form>
      <form className="mt-6 grid gap-4 border-t border-line pt-6 sm:grid-cols-2" onSubmit={(event) => void changePassword(event)}>
        <h3 className="font-medium text-ink sm:col-span-2">Change password</h3>
        <PasswordField label="Current password" value={current} onChange={setCurrent} autoComplete="current-password" className="sm:col-span-2" />
        <div>
          <PasswordField label="New password" value={next} onChange={setNext} autoComplete="new-password" minLength={12} />
          <PasswordStrength password={next} />
        </div>
        <PasswordField label="Confirm new password" value={confirmation} onChange={setConfirmation} autoComplete="new-password" minLength={12} />
        {error && <p className="text-sm text-danger sm:col-span-2" role="alert">{error}</p>}
        <div className="sm:col-span-2">
          <button className="btn-primary" type="submit" disabled={busy || !current || next.length < 12}>Change password</button>
          <p className="mt-2 text-xs text-muted">Changing it signs out every other device.</p>
        </div>
      </form>
    </Section>
  );
}

function DevicesSection() {
  const toast = useToast();
  const [sessions, setSessions] = useState<DeviceSession[] | null>(null);
  const load = useCallback(() => api.deviceSessions().then(setSessions).catch(() => setSessions([])), []);
  useEffect(() => { void load(); }, [load]);
  const others = (sessions ?? []).filter((session) => !session.current).length;

  async function revoke(session: DeviceSession) {
    try {
      await api.revokeDeviceSession(session.id);
      toast.success(`Signed out ${describeDevice(session.user_agent)}.`);
      await load();
    } catch (cause) {
      toast.error(errorMessage(cause, 'That device could not be signed out.'));
    }
  }

  async function revokeOthers() {
    try {
      const result = await api.revokeOtherSessions();
      toast.success(`Signed out ${result.signed_out_sessions} other ${result.signed_out_sessions === 1 ? 'device' : 'devices'}.`);
      await load();
    } catch (cause) {
      toast.error(errorMessage(cause, 'The other devices could not be signed out.'));
    }
  }

  return (
    <Section id="devices" title="Signed-in devices" description="Browsers signed in to your account. Sign out any you don’t recognize.">
      {sessions === null ? <p className="text-sm text-muted">Loading…</p> : (
        <ul className="divide-y divide-line rounded-xl border border-line">
          {sessions.map((session) => (
            <li key={session.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
              <MonitorSmartphone size={20} className="text-muted" aria-hidden />
              <div className="min-w-40 flex-1">
                <p className="flex items-center gap-2 text-sm font-medium text-ink">
                  {describeDevice(session.user_agent)}
                  {session.current && <StatusBadge tone="success">This device</StatusBadge>}
                </p>
                <p className="text-xs text-muted" title={`Signed in ${formatDateTime(session.created_at)}`}>
                  Active {timeAgo(session.last_seen_at)}, signed in {formatDateTime(session.created_at)}
                </p>
              </div>
              {!session.current && (
                <button className="btn-secondary px-3 py-1.5" type="button" onClick={() => void revoke(session)}><LogOut size={14} aria-hidden />Sign out</button>
              )}
            </li>
          ))}
        </ul>
      )}
      {others > 0 && (
        <button className="btn-secondary mt-4" type="button" onClick={() => void revokeOthers()}>Sign out all other devices</button>
      )}
    </Section>
  );
}

function PrivacySection() {
  const { signedOut } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const [clearing, setClearing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function deleteAccount(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.deleteAccount(password);
      signedOut();
      navigate('/login', { replace: true });
    } catch (cause) {
      setError(errorMessage(cause, 'Your account could not be deleted.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section id="privacy" title="Data and privacy" description="Camera pictures are never saved. Owlnyx keeps which gestures were recognized and when, plus timing figures for each session, so the Performance page can show trends.">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line p-4">
        <div>
          <p className="font-medium text-ink">Activity history</p>
          <p className="text-sm text-muted">Recognized gestures and past sessions. Older entries are removed automatically.</p>
        </div>
        <button className="btn-secondary" type="button" onClick={() => setClearing(true)}>Clear history</button>
      </div>
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-danger/30 p-4">
        <div>
          <p className="font-medium text-ink">Delete account</p>
          <p className="text-sm text-muted">Deletes your account, profiles, recorded gestures and history from this computer.</p>
        </div>
        <button className="btn-danger" type="button" onClick={() => { setDeleting(true); setPassword(''); setError(null); }}>Delete account</button>
      </div>
      <ConfirmDialog
        open={clearing}
        title="Clear your activity history?"
        description="Recognized gestures and past sessions are deleted, and the Performance page starts again from empty. Your profiles and gestures stay."
        confirmLabel="Clear history"
        danger
        onConfirm={async () => {
          try {
            const result = await api.clearActivity();
            toast.success(`Cleared ${result.deleted.gestures} gestures and ${result.deleted.sessions} sessions.`);
          } catch (cause) {
            toast.error(errorMessage(cause, 'The history could not be cleared.'));
          }
        }}
        onClose={() => setClearing(false)}
      />
      <Dialog
        open={deleting}
        title="Delete your account?"
        description="This can’t be undone. Export any profiles you want to keep first."
        onClose={() => !busy && setDeleting(false)}
        footer={<>
          <button className="btn-secondary" type="button" onClick={() => setDeleting(false)} disabled={busy}>Cancel</button>
          <button className="btn-danger" type="submit" form="delete-account" disabled={busy || !password}>{busy ? 'Deleting…' : 'Delete my account'}</button>
        </>}
      >
        <form id="delete-account" onSubmit={(event) => void deleteAccount(event)}>
          <PasswordField label="Enter your password to confirm" value={password} onChange={setPassword} autoComplete="current-password" />
          {error && <p className="mt-3 text-sm text-danger" role="alert">{error}</p>}
        </form>
      </Dialog>
    </Section>
  );
}

export default function SettingsPage() {
  const { hash } = useLocation();
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView?.({ block: 'start' });
  }, [hash]);
  return (
    <>
      <PageHeader title="Settings" description="Profiles, recognition preferences, your account and your data." />
      <div className="grid gap-6 lg:grid-cols-[12rem_minmax(0,1fr)]">
        <nav aria-label="Settings sections" className="hidden lg:block">
          <ul className="sticky top-0 space-y-0.5">
            {SECTIONS.map(([id, label]) => (
              <li key={id}><a href={`#${id}`} className="block rounded-lg px-3 py-2 text-sm text-muted hover:bg-surface-2 hover:text-ink">{label}</a></li>
            ))}
          </ul>
        </nav>
        <div className="space-y-6">
          <ProfilesSection />
          <RecognitionSection />
          <AccountSection />
          <DevicesSection />
          <PrivacySection />
        </div>
      </div>
    </>
  );
}
