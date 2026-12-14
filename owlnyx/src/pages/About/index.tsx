import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, CircleAlert } from 'lucide-react';
import { PageHeader } from '@/components/common/PageHeader';
import { OwlLogo } from '@/components/layout/OwlLogo';
import { API_BASE_URL, APP_VERSION } from '@/config/env';
import { api, type Health } from '@/services/api';

const PIPELINE = [
  ['Camera', 'The backend reads your webcam at up to 30 frames a second. Frames stay in memory and are never written to disk.'],
  ['Hand landmarks', 'MediaPipe finds one hand and places 21 points on it: the wrist, and four joints on each finger and the thumb.'],
  ['Smoothing', 'A One-Euro filter steadies the points, so a resting hand doesn’t jitter while a moving one keeps up.'],
  ['Recognizer', 'Joint angles decide which fingers are straight or curled. Your own recordings are compared by the shape of the hand.'],
  ['Hold to confirm', 'A pose has to last a few frames before it counts, so passing through one on the way to another doesn’t trigger it.'],
  ['This page', 'Only the result reaches your browser: the gesture, and the 21 points used to draw the hand.'],
] as const;

const PROMISES = [
  'Camera pictures are never saved, here or in the desktop app.',
  'Nothing leaves this computer. The web app loads no fonts, scripts or trackers from the internet.',
  'The browser never runs actions. Mappings are stored, and only the desktop app carries them out, checking a permission for each kind.',
  'Text a gesture would type is never shown in activity, history or logs, as it may be private.',
];

const SHORTCUTS = [
  ['Ctrl K, or ⌘ K on a Mac', 'Search pages and run commands, such as starting the camera or switching profile'],
  ['Esc', 'Close a dialog or the command menu'],
  ['Tab', 'Move between controls. Everything works with a keyboard'],
] as const;

export default function AboutPage() {
  const [health, setHealth] = useState<Health | null>(null);
  const [unreachable, setUnreachable] = useState(false);

  useEffect(() => {
    api.health().then(setHealth).catch(() => setUnreachable(true));
  }, []);

  return (
    <>
      <PageHeader title="About" description="What Owlnyx is, how it recognizes your hand, and what it does with what it sees." />
      <div className="grid gap-5 lg:grid-cols-12">
        <section className="card p-6 lg:col-span-7" aria-labelledby="what-heading">
          <div className="flex items-center gap-3">
            <span className="text-accent"><OwlLogo size={44} /></span>
            <div>
              <h2 id="what-heading" className="text-lg font-semibold tracking-tight text-ink">Owlnyx</h2>
              <p className="text-sm text-muted">The web companion to Hand Gesture Control</p>
            </div>
          </div>
          <p className="mt-4 max-w-prose text-sm leading-relaxed text-ink">
            Owlnyx lets you see what the gesture recognizer sees, record poses of your own, decide what each gesture should do, and follow how
            well recognition works on your computer. It uses the same recognizer as the Hand Gesture Control desktop app, so a profile set up here
            can be downloaded and used there, where gestures move the mouse, press keys and open apps.
          </p>
        </section>

        <section className="card p-6 lg:col-span-5" aria-labelledby="version-heading">
          <h2 id="version-heading" className="font-medium text-ink">This installation</h2>
          <dl className="mt-3 divide-y divide-line text-sm">
            <div className="flex justify-between gap-3 py-2"><dt className="text-muted">Web app</dt><dd className="tabular-nums text-ink">{APP_VERSION}</dd></div>
            <div className="flex justify-between gap-3 py-2"><dt className="text-muted">Backend</dt><dd className="tabular-nums text-ink">{health?.version ?? (unreachable ? 'Not reachable' : '…')}</dd></div>
            <div className="flex justify-between gap-3 py-2">
              <dt className="text-muted">Hand model</dt>
              <dd className="flex items-center gap-1.5 text-ink">
                {health?.model_available === undefined ? '…' : health.model_available
                  ? <><CheckCircle2 size={15} className="text-success" aria-hidden />Installed</>
                  : <><CircleAlert size={15} className="text-warning" aria-hidden />Missing, run scripts/download_model.py</>}
              </dd>
            </div>
            <div className="flex justify-between gap-3 py-2"><dt className="text-muted">Backend address</dt><dd className="truncate text-ink">{API_BASE_URL}</dd></div>
          </dl>
        </section>

        <section className="card p-6 lg:col-span-12" aria-labelledby="pipeline-heading">
          <h2 id="pipeline-heading" className="font-medium text-ink">How a gesture is recognized</h2>
          <ol className="mt-4 grid gap-x-6 gap-y-5 sm:grid-cols-2 lg:grid-cols-3">
            {PIPELINE.map(([title, text], index) => (
              <li key={title} className="flex gap-3">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-accent-soft text-sm font-semibold text-accent">{index + 1}</span>
                <div>
                  <h3 className="text-sm font-medium text-ink">{title}</h3>
                  <p className="mt-0.5 text-sm text-muted">{text}</p>
                </div>
              </li>
            ))}
          </ol>
        </section>

        <section className="card p-6 lg:col-span-7" aria-labelledby="privacy-heading">
          <h2 id="privacy-heading" className="font-medium text-ink">Privacy</h2>
          <ul className="mt-3 space-y-2.5 text-sm text-ink">
            {PROMISES.map((promise) => (
              <li key={promise} className="flex gap-2.5"><CheckCircle2 size={16} className="mt-0.5 shrink-0 text-success" aria-hidden />{promise}</li>
            ))}
          </ul>
          <p className="mt-4 text-sm text-muted">
            Your history and devices are in <Link className="font-medium text-accent hover:underline" to="/settings#privacy">Settings</Link>, where you can also clear them.
          </p>
        </section>

        <section className="card p-6 lg:col-span-5" aria-labelledby="keys-heading">
          <h2 id="keys-heading" className="font-medium text-ink">Keyboard shortcuts</h2>
          <dl className="mt-3 space-y-3 text-sm">
            {SHORTCUTS.map(([keys, text]) => (
              <div key={keys}>
                <dt><kbd className="rounded border border-line bg-surface-2 px-1.5 py-0.5 text-xs text-ink">{keys}</kbd></dt>
                <dd className="mt-1 text-muted">{text}</dd>
              </div>
            ))}
          </dl>
        </section>

        <p className="text-xs text-muted lg:col-span-12">
          Built on MediaPipe (Apache 2.0), FastAPI, React and IBM Plex Sans (SIL Open Font License). Full licence details are in THIRD_PARTY_NOTICES.md.
          Hand Gesture Control and Owlnyx are under the MIT License.
        </p>
      </div>
    </>
  );
}
