import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, Check, Circle, Link2, Loader2, RotateCcw, Save } from 'lucide-react';
import { PageHeader } from '@/components/common/PageHeader';
import { HandGlyph } from '@/components/gestures/HandGlyph';
import { HoldRing } from '@/components/live/HoldRing';
import { LiveViewport } from '@/components/live/LiveViewport';
import { useProfiles } from '@/context/ProfileContext';
import { useLiveEvent, useRecognition } from '@/context/RecognitionContext';
import { errorMessage, useToast } from '@/context/ToastContext';
import { outlineFromSamples, sampleSpread } from '@/lib/hand';
import { api, type Gesture, type LandmarkPayload } from '@/services/api';

const TARGET_SAMPLES = 40;
const MINIMUM_SAMPLES = 20;
// Every other frame: about three seconds of holding at 30 FPS, so the recording covers a little natural movement.
const KEEP_EVERY = 2;
const COUNTDOWN_S = 3;

type Phase = 'ready' | 'countdown' | 'recording' | 'review' | 'saving' | 'testing';

function Steps({ phase }: { phase: Phase }) {
  const current = phase === 'ready' ? 0 : phase === 'testing' ? 2 : 1;
  const steps = ['Name it', 'Record the pose', 'Try it'];
  return (
    <ol className="mb-6 flex flex-wrap gap-x-6 gap-y-2 text-sm" aria-label="Steps">
      {steps.map((label, index) => (
        <li key={label} className={`flex items-center gap-2 ${index <= current ? 'text-ink' : 'text-muted'}`} aria-current={index === current ? 'step' : undefined}>
          <span className={`flex h-6 w-6 items-center justify-center rounded-full text-xs font-semibold ${index < current ? 'bg-success text-white' : index === current ? 'bg-accent text-accent-ink' : 'bg-surface-2 text-muted'}`}>
            {index < current ? <Check size={13} aria-hidden /> : index + 1}
          </span>
          {label}
        </li>
      ))}
    </ol>
  );
}

function TestPanel({ gesture }: { gesture: Gesture }) {
  const event = useLiveEvent();
  const [matches, setMatches] = useState(0);
  const lastSeen = useRef(false);
  const seen = Boolean(event?.detected && event.gesture_label === gesture.id);
  useEffect(() => {
    if (seen && !lastSeen.current) setMatches((count) => count + 1);
    lastSeen.current = seen;
  }, [seen]);
  return (
    <div className={`rounded-xl border p-5 ${matches ? 'border-success/40 bg-success/10' : 'border-line bg-surface-2'}`} role="status">
      <div className="flex items-center gap-4">
        <HandGlyph gesture={gesture} size={64} active={seen} />
        <div>
          <p className="font-medium text-ink">
            {matches ? `Recognized ${matches === 1 ? 'once' : `${matches} times`}` : `Show “${gesture.name}” to the camera`}
          </p>
          <p className="mt-0.5 text-sm text-muted">
            {matches ? 'It works. Lower your hand and show it again to check it is reliable.' : 'Hold it for a moment, as you did while recording.'}
          </p>
        </div>
      </div>
    </div>
  );
}

export default function EnrollGesturePage() {
  const recognition = useRecognition();
  const { activeProfile, refresh } = useProfiles();
  const toast = useToast();
  const [name, setName] = useState('');
  const [phase, setPhase] = useState<Phase>('ready');
  const [countdown, setCountdown] = useState(COUNTDOWN_S);
  const [samples, setSamples] = useState<LandmarkPayload[]>([]);
  const [handMissing, setHandMissing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<Gesture | null>(null);
  const collected = useRef<LandmarkPayload[]>([]);

  // Countdown, then recording.
  useEffect(() => {
    if (phase !== 'countdown') return;
    if (countdown <= 0) {
      setPhase('recording');
      return;
    }
    const timer = setTimeout(() => setCountdown((value) => value - 1), 1000);
    return () => clearTimeout(timer);
  }, [phase, countdown]);

  useEffect(() => {
    if (phase !== 'recording') return;
    collected.current = [];
    setSamples([]);
    let handFrames = 0;
    let lastHandAt = performance.now();
    const missingTimer = setInterval(() => setHandMissing(performance.now() - lastHandAt > 800), 250);
    const unsubscribe = recognition.frames.onFrame((event) => {
      if (!event.detected || !event.landmarks) return;
      lastHandAt = performance.now();
      handFrames += 1;
      if (handFrames % KEEP_EVERY) return;
      collected.current = [...collected.current, event.landmarks];
      setSamples(collected.current);
      if (collected.current.length >= TARGET_SAMPLES) setPhase('review');
    });
    return () => {
      unsubscribe();
      clearInterval(missingTimer);
      setHandMissing(false);
    };
  }, [phase, recognition.frames]);

  const outline = useMemo(() => outlineFromSamples(samples), [samples]);
  const shaky = phase === 'review' && sampleSpread(samples) > 0.08;

  async function begin(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault();
    setError(null);
    if (!name.trim()) {
      setError('Give the gesture a name first.');
      return;
    }
    try {
      if (!recognition.running) await recognition.start();
      setCountdown(COUNTDOWN_S);
      setPhase('countdown');
    } catch (cause) {
      setError(errorMessage(cause, 'The camera could not be started.'));
    }
  }

  async function save() {
    if (!activeProfile) return;
    setPhase('saving');
    setError(null);
    try {
      const gesture = await api.enrollGesture(activeProfile.id, name.trim(), samples);
      await refresh();
      setSaved(gesture);
      setPhase('testing');
      toast.success(`Saved “${gesture.name}”.`);
    } catch (cause) {
      setError(errorMessage(cause, 'The gesture could not be saved.'));
      setPhase('review');
    }
  }

  function again() {
    setSaved(null);
    setSamples([]);
    setError(null);
    setCountdown(COUNTDOWN_S);
    setPhase('countdown');
  }

  function another() {
    setSaved(null);
    setSamples([]);
    setName('');
    setError(null);
    setPhase('ready');
  }

  const recordingOverlay = phase === 'countdown' ? (
    <div className="absolute inset-0 flex flex-col items-center justify-center bg-black/35 text-white" role="status" aria-live="assertive">
      <p className="countdown-pop text-7xl font-semibold tabular-nums" key={countdown}>{countdown}</p>
      <p className="mt-2 text-sm text-white/80">Get your pose ready</p>
    </div>
  ) : phase === 'recording' ? (
    <div className="absolute right-3 top-14 flex items-center gap-2 rounded-full bg-black/60 py-1 pl-1 pr-3 text-sm text-white" role="status">
      <span className="text-[#e5534b]"><HoldRing progress={samples.length / TARGET_SAMPLES} size={28} label="Recording" /></span>
      {handMissing ? 'Show your whole hand' : 'Recording, hold still'}
    </div>
  ) : null;

  return (
    <>
      <PageHeader
        title="Record a gesture"
        description={`Teach the recognizer a pose of your own. It’s saved to your “${activeProfile?.name ?? '…'}” profile as a description of the hand’s shape: no picture is stored.`}
      />
      <Steps phase={phase} />
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1.35fr)_minmax(19rem,0.65fr)]">
        <div>
          <LiveViewport overlay={recordingOverlay} />
          <p className="mt-3 text-sm text-muted">
            Use the hand you’ll normally use, keep all of it in view, and pick a shape that looks clearly different from your other gestures.
          </p>
        </div>

        <section className="card p-5" aria-live="polite">
          {phase === 'ready' && (
            <form className="space-y-4" onSubmit={(event) => void begin(event)}>
              <div>
                <h2 className="font-medium text-ink">Name it</h2>
                <p className="mt-1 text-sm text-muted">A name you’ll recognize later, such as “Rock on” or “Open mail”.</p>
              </div>
              <label className="block text-sm font-medium text-ink">
                Gesture name
                <input className="input mt-1.5" maxLength={64} value={name} onChange={(event) => setName(event.target.value)} autoComplete="off" />
              </label>
              <button className="btn-primary w-full" type="submit" disabled={!activeProfile || recognition.recognition?.state === 'busy'}>
                <Circle size={14} className="fill-current" aria-hidden />Start recording
              </button>
              <p className="text-xs text-muted">A {COUNTDOWN_S}-second countdown gives you time to get ready, then hold the pose for about three seconds.</p>
            </form>
          )}

          {(phase === 'countdown' || phase === 'recording') && (
            <div>
              <h2 className="font-medium text-ink">Recording “{name.trim()}”</h2>
              <p className="mt-1 text-sm text-muted">{phase === 'countdown' ? 'Starting in a moment.' : 'Hold the pose steady until the ring fills.'}</p>
              <div className="mt-4 h-2 overflow-hidden rounded-full bg-line" role="progressbar" aria-label="Frames recorded" aria-valuemin={0} aria-valuemax={TARGET_SAMPLES} aria-valuenow={samples.length}>
                <div className="h-full rounded-full bg-accent transition-all" style={{ width: `${(samples.length / TARGET_SAMPLES) * 100}%` }} />
              </div>
              <p className="mt-2 text-xs tabular-nums text-muted">{samples.length} of {TARGET_SAMPLES} frames</p>
              <button className="btn-secondary mt-4" type="button" onClick={() => setPhase(samples.length >= MINIMUM_SAMPLES ? 'review' : 'ready')}>
                {samples.length >= MINIMUM_SAMPLES ? 'Finish now' : 'Cancel'}
              </button>
            </div>
          )}

          {(phase === 'review' || phase === 'saving') && (
            <div>
              <h2 className="font-medium text-ink">Check the recording</h2>
              <div className="mt-4 flex items-center gap-4">
                <HandGlyph outline={outline} size={88} active />
                <div className="text-sm">
                  <p className="font-medium text-ink">{name.trim()}</p>
                  <p className="text-muted">{samples.length} frames recorded</p>
                </div>
              </div>
              {shaky && (
                <p className="mt-4 flex items-start gap-2 rounded-lg bg-warning/10 p-3 text-sm text-ink">
                  <AlertTriangle size={16} className="mt-0.5 shrink-0 text-warning" aria-hidden />
                  Your hand moved quite a bit. It may still work, but recording again with a steadier pose is more reliable.
                </p>
              )}
              {error && <p className="mt-4 rounded-lg border border-danger/30 bg-danger/10 p-3 text-sm text-ink" role="alert">{error}</p>}
              <div className="mt-5 flex flex-wrap gap-2">
                <button className="btn-primary" type="button" onClick={() => void save()} disabled={phase === 'saving'}>
                  {phase === 'saving' ? <Loader2 size={16} className="animate-spin" aria-hidden /> : <Save size={16} aria-hidden />}
                  {phase === 'saving' ? 'Checking…' : 'Save gesture'}
                </button>
                <button className="btn-secondary" type="button" onClick={again} disabled={phase === 'saving'}>
                  <RotateCcw size={16} aria-hidden />Record again
                </button>
              </div>
              <p className="mt-3 text-xs text-muted">Saving checks that the pose was steady and doesn’t clash with your other gestures.</p>
            </div>
          )}

          {phase === 'testing' && saved && (
            <div className="space-y-4">
              <h2 className="font-medium text-ink">Try it</h2>
              <TestPanel gesture={saved} />
              <div className="flex flex-wrap gap-2">
                <Link className="btn-primary" to={`/mappings?gesture=${encodeURIComponent(saved.id)}`}><Link2 size={16} aria-hidden />Map an action</Link>
                <button className="btn-secondary" type="button" onClick={another}>Record another</button>
                <Link className="btn-secondary" to="/gestures">Done</Link>
              </div>
            </div>
          )}

          {phase === 'ready' && error && <p className="mt-4 text-sm text-danger" role="alert">{error}</p>}
        </section>
      </div>
    </>
  );
}
