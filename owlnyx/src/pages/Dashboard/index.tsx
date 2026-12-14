import { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, CameraOff, History, Link2, PlusCircle } from 'lucide-react';
import { EmptyState } from '@/components/common/EmptyState';
import { HandGlyph } from '@/components/gestures/HandGlyph';
import { HoldRing } from '@/components/live/HoldRing';
import { LiveViewport } from '@/components/live/LiveViewport';
import { useAuth } from '@/context/AuthContext';
import { useProfiles } from '@/context/ProfileContext';
import { useLiveEvent, useRecognition } from '@/context/RecognitionContext';
import { errorMessage, useToast } from '@/context/ToastContext';
import {
  formatClock, formatCount, formatDuration, formatMs, formatPercent, formatTime, greeting, timeAgo,
} from '@/lib/format';
import { api, type ActivityItem, type GestureFired, type Health, type StatsSummary } from '@/services/api';

function useClock(startedAt: string | null | undefined): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!startedAt) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [startedAt]);
  return startedAt ? (now - new Date(startedAt).getTime()) / 1000 : 0;
}

function NowPanel() {
  const event = useLiveEvent();
  const { gestures, mappings, gestureName } = useProfiles();
  const { running } = useRecognition();
  const holding = Boolean(event?.candidate_label) && (event?.hold_progress ?? 0) < 1;
  const label = event?.detected ? (holding ? event.candidate_label : event.gesture_label) : null;
  const gesture = gestures.find((item) => item.id === label);
  const mapping = label ? mappings[label] : undefined;
  return (
    <section className="card p-5" aria-labelledby="now-heading">
      <h2 id="now-heading" className="text-sm font-medium text-muted">What the camera sees</h2>
      <div className="mt-4 flex items-center gap-4">
        <HandGlyph gesture={gesture} size={64} active={Boolean(label) && !holding} />
        <div className="min-w-0 flex-1">
          <p className="truncate text-xl font-semibold tracking-tight text-ink" aria-live="polite">
            {!running ? 'Nothing yet' : !event?.detected ? 'No hand in view' : label ? gestureName(label) : 'Hand, no gesture'}
          </p>
          <p className="mt-0.5 text-sm text-muted">
            {holding ? 'Keep holding to confirm' : label ? (mapping?.enabled ? `Mapped to ${mapping.summary ?? mapping.action_type}` : 'Confirmed') : running ? 'Show a pose and hold it' : 'Start the camera to begin'}
          </p>
        </div>
        {holding && <span className="text-accent"><HoldRing progress={event?.hold_progress ?? 0} size={44} /></span>}
      </div>
      <dl className="mt-5 grid grid-cols-2 gap-3 text-sm">
        <div className="rounded-lg bg-surface-2 px-3 py-2">
          <dt className="text-xs text-muted">Hand</dt>
          <dd className="font-medium text-ink">{event?.detected ? event.handedness ?? '—' : '—'}</dd>
        </div>
        <div className="rounded-lg bg-surface-2 px-3 py-2">
          <dt className="text-xs text-muted">Tracking confidence</dt>
          <dd className="font-medium text-ink">{event?.detected && event.confidence != null ? formatPercent(event.confidence) : '—'}</dd>
        </div>
      </dl>
    </section>
  );
}

function SessionPanel() {
  const { recognition, running, stop } = useRecognition();
  const toast = useToast();
  const metrics = recognition?.metrics;
  const elapsed = useClock(running ? recognition?.started_at : null);
  const rows: [string, string][] = [
    ['Running for', running ? formatClock(elapsed) : '—'],
    ['Frame rate', metrics ? `${Math.round(metrics.fps)} FPS` : '—'],
    ['Detector time', metrics?.latency_ms != null ? `${formatMs(metrics.latency_ms)} (95%: ${formatMs(metrics.latency_p95_ms)})` : '—'],
    ['Hand in view', metrics ? formatPercent(metrics.hand_rate) : '—'],
    ['Gestures this session', metrics ? formatCount(metrics.gestures) : '—'],
  ];
  return (
    <section className="card p-5" aria-labelledby="session-heading">
      <div className="flex items-center justify-between gap-3">
        <h2 id="session-heading" className="text-sm font-medium text-muted">This session</h2>
        {running && (
          <button className="btn-secondary px-3 py-1.5" type="button" onClick={() => void stop().catch((cause: unknown) => toast.error(errorMessage(cause, 'The camera could not be stopped.')))}>
            <CameraOff size={15} aria-hidden />Stop camera
          </button>
        )}
      </div>
      <dl className="mt-3 divide-y divide-line text-sm">
        {rows.map(([term, value]) => (
          <div key={term} className="flex items-center justify-between gap-3 py-2">
            <dt className="text-muted">{term}</dt>
            <dd className="font-medium tabular-nums text-ink">{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function StatStrip({ summary }: { summary: StatsSummary | null }) {
  const today = summary?.daily[summary.daily.length - 1];
  const items: [string, string][] = [
    ['Gestures today', summary ? formatCount(today?.gestures ?? 0) : '…'],
    ['Sessions this week', summary ? formatCount(summary.sessions) : '…'],
    ['Active this week', summary ? formatDuration(summary.active_s) : '…'],
    ['Hand in view', summary ? formatPercent(summary.detection_rate) : '…'],
  ];
  return (
    <section className="card grid grid-cols-2 divide-line sm:grid-cols-4 sm:divide-x" aria-label="This week">
      {items.map(([label, value]) => (
        <div key={label} className="px-5 py-4">
          <p className="text-2xl font-semibold tracking-tight tabular-nums text-ink">{value}</p>
          <p className="mt-0.5 text-sm text-muted">{label}</p>
        </div>
      ))}
    </section>
  );
}

type FeedItem = Pick<ActivityItem, 'gesture_id' | 'name' | 'timestamp' | 'handedness'> & { key: string };

function ActivityFeed({ history }: { history: ActivityItem[] }) {
  const { recentGestures } = useRecognition();
  const { gestures, mappings } = useProfiles();
  const [, tick] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => tick((n) => n + 1), 15000);
    return () => clearInterval(timer);
  }, []);
  const items = useMemo<FeedItem[]>(() => {
    const seen = new Set<string>();
    const merged: FeedItem[] = [];
    const add = (item: GestureFired | ActivityItem) => {
      const key = item.id != null ? String(item.id) : `${item.gesture_id}-${item.timestamp}`;
      if (seen.has(key)) return;
      seen.add(key);
      merged.push({ key, gesture_id: item.gesture_id, name: item.name, timestamp: item.timestamp, handedness: item.handedness ?? null });
    };
    recentGestures.forEach(add);
    history.forEach(add);
    return merged.slice(0, 12);
  }, [recentGestures, history]);

  return (
    <section className="card overflow-hidden lg:col-span-7" aria-labelledby="activity-heading">
      <div className="flex items-center justify-between border-b border-line px-5 py-4">
        <h2 id="activity-heading" className="font-medium text-ink">Recent gestures</h2>
        <Link to="/performance" className="text-sm font-medium text-accent hover:underline">See history</Link>
      </div>
      {items.length === 0 ? (
        <EmptyState icon={History} title="No gestures yet" description="Start the camera and hold a pose, such as a fist, for a moment. Each gesture it recognizes shows up here." />
      ) : (
        <ol className="divide-y divide-line" aria-live="polite">
          {items.map((item) => {
            const mapping = mappings[item.gesture_id];
            return (
              <li key={item.key} className="feed-in flex items-center gap-3 px-5 py-3">
                <HandGlyph gesture={gestures.find((gesture) => gesture.id === item.gesture_id)} size={36} />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-ink">{item.name}</p>
                  <p className="truncate text-xs text-muted">
                    {mapping?.enabled ? `Mapped to ${mapping.summary ?? mapping.action_type}` : 'No action mapped'}
                    {item.handedness ? `, ${item.handedness.toLowerCase()} hand` : ''}
                  </p>
                </div>
                <time className="shrink-0 text-xs tabular-nums text-muted" dateTime={item.timestamp} title={formatTime(item.timestamp)}>
                  {timeAgo(item.timestamp)}
                </time>
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}

function TryThese() {
  const { gestures } = useProfiles();
  const event = useLiveEvent();
  const seen = event?.detected ? event.gesture_label : null;
  const enabled = gestures.filter((gesture) => gesture.enabled).slice(0, 9);
  return (
    <section className="card p-5 lg:col-span-5" aria-labelledby="try-heading">
      <div className="flex items-center justify-between gap-3">
        <h2 id="try-heading" className="font-medium text-ink">Gestures in this profile</h2>
        <Link to="/gestures" className="text-sm font-medium text-accent hover:underline">All gestures</Link>
      </div>
      <p className="mt-1 text-sm text-muted">Each one lights up while the camera sees it.</p>
      <ul className="mt-4 grid grid-cols-3 gap-3">
        {enabled.map((gesture) => (
          <li key={gesture.id} className="flex flex-col items-center gap-1.5 text-center">
            <HandGlyph gesture={gesture} size={52} active={seen === gesture.id} />
            <span className={`text-xs ${seen === gesture.id ? 'font-medium text-accent' : 'text-muted'}`}>{gesture.name}</span>
          </li>
        ))}
      </ul>
      <div className="mt-5 flex flex-wrap gap-2">
        <Link to="/gestures/enroll" className="btn-primary"><PlusCircle size={16} aria-hidden />Record a gesture</Link>
        <Link to="/mappings" className="btn-secondary"><Link2 size={16} aria-hidden />Map actions</Link>
      </div>
    </section>
  );
}

export default function DashboardPage() {
  const { user } = useAuth();
  const { activeProfile } = useProfiles();
  const recognition = useRecognition();
  const [history, setHistory] = useState<ActivityItem[]>([]);
  const [summary, setSummary] = useState<StatsSummary | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [showPicture, setShowPicture] = useState(true);
  const refreshTimer = useRef<ReturnType<typeof setTimeout>>();

  useEffect(() => {
    let active = true;
    Promise.all([api.activity(12), api.statsSummary(7), api.health()])
      .then(([items, stats, status]) => {
        if (!active) return;
        setHistory(items);
        setSummary(stats);
        setHealth(status);
      })
      .catch(() => undefined);
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!activeProfile) return;
    api.profileSettings(activeProfile.id).then((settings) => setShowPicture(settings.show_preview)).catch(() => undefined);
  }, [activeProfile]);

  // Keep the counts current as gestures arrive, without asking for them on every single one.
  const gestureCount = recognition.recentGestures.length;
  const state = recognition.recognition?.state;
  useEffect(() => {
    if (!gestureCount && state !== 'stopped') return;
    clearTimeout(refreshTimer.current);
    refreshTimer.current = setTimeout(() => {
      api.statsSummary(7).then(setSummary).catch(() => undefined);
    }, 1500);
    return () => clearTimeout(refreshTimer.current);
  }, [gestureCount, state]);

  return (
    <>
      <section className="mb-6">
        <h1 className="text-2xl font-semibold tracking-tight text-ink">{greeting()}, {user?.name}</h1>
        <p className="mt-1 max-w-prose text-sm text-muted">
          {activeProfile ? `Recognizing with your “${activeProfile.name}” profile. ` : ''}
          The camera and recognizer run on this computer, and only hand landmarks reach this page.
        </p>
      </section>

      {health?.model_available === false && (
        <div className="mb-5 flex items-start gap-3 rounded-xl border border-warning/40 bg-warning/10 p-4 text-sm text-ink" role="status">
          <AlertTriangle size={18} className="mt-0.5 shrink-0 text-warning" aria-hidden />
          <p>
            The hand model isn’t installed, so the webcam can’t track hands yet. Run{' '}
            <code className="rounded bg-surface px-1.5 py-0.5 text-xs">python scripts/download_model.py</code> once while online,
            or use the demo camera in the meantime.
          </p>
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-12">
        <div className="lg:col-span-8">
          <LiveViewport showPicture={showPicture} />
          {recognition.error && recognition.recognition?.state !== 'error' && (
            <p className="mt-3 text-sm text-danger" role="alert">{recognition.error}</p>
          )}
        </div>
        <div className="flex flex-col gap-5 lg:col-span-4">
          <NowPanel />
          <SessionPanel />
        </div>
        <div className="lg:col-span-12"><StatStrip summary={summary} /></div>
        <ActivityFeed history={history} />
        <TryThese />
      </div>
    </>
  );
}
