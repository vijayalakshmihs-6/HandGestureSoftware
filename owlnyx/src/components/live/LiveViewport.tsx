import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Camera, CameraOff, Eye, EyeOff, Loader2, MonitorPlay, ScanSearch } from 'lucide-react';
import { useLiveEvent, useRecognition } from '@/context/RecognitionContext';
import { useProfiles } from '@/context/ProfileContext';
import { errorMessage, useToast } from '@/context/ToastContext';
import { HoldRing } from '@/components/live/HoldRing';
import { drawHud } from '@/services/vision/hudRenderer';
import { cameraStreamUrl, type CameraSource } from '@/services/api';

const STALE_MS = 500;

function useStartCamera() {
  const recognition = useRecognition();
  const toast = useToast();
  return (source?: CameraSource) =>
    recognition.start(source).catch((cause: unknown) => toast.error(errorMessage(cause, 'The camera could not be started.')));
}

export function StartCameraButtons({ size = 'normal' }: { size?: 'normal' | 'small' }) {
  const recognition = useRecognition();
  const start = useStartCamera();
  const busy = recognition.recognition?.state === 'busy';
  const starting = recognition.recognition?.state === 'starting';
  return (
    <div className="flex flex-wrap items-center justify-center gap-2">
      <button className={`btn-primary ${size === 'small' ? 'px-3 py-1.5' : ''}`} disabled={busy || starting} onClick={() => void start('camera')} type="button">
        {starting ? <Loader2 size={16} className="animate-spin" aria-hidden /> : <Camera size={16} aria-hidden />}Start camera
      </button>
      <button className="btn-viewport" disabled={busy || starting} onClick={() => void start('demo')} type="button">
        <MonitorPlay size={16} aria-hidden />Use demo camera
      </button>
    </div>
  );
}

/** The confirmed gesture, or the one being held, as a pill on the picture. */
function GestureChip() {
  const event = useLiveEvent();
  const { gestureName } = useProfiles();
  if (!event?.detected) return null;
  const holding = event.candidate_label && (event.hold_progress ?? 0) < 1;
  const label = holding ? event.candidate_label : event.gesture_label;
  return (
    <div className="flex items-center gap-2 rounded-full bg-black/55 py-1 pl-1 pr-3.5 text-sm text-white backdrop-blur-sm">
      <span className="text-hud"><HoldRing progress={holding ? event.hold_progress ?? 0 : label ? 1 : 0} size={28} /></span>
      <span className="font-medium">{label ? gestureName(label) : 'Hand in view'}</span>
      {holding && <span className="text-white/60">hold…</span>}
    </div>
  );
}

function HudCanvas() {
  const { frames } = useRecognition();
  const canvas = useRef<HTMLCanvasElement>(null);
  const receivedAt = useRef(0);

  useEffect(() => frames.subscribe(() => { receivedAt.current = performance.now(); }), [frames]);

  useEffect(() => {
    let raf = 0;
    const reduceMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
    const draw = (time: number) => {
      raf = requestAnimationFrame(draw);
      const element = canvas.current;
      const ctx = element?.getContext('2d');
      if (!element || !ctx) return;
      const ratio = window.devicePixelRatio || 1;
      const width = Math.round(element.clientWidth * ratio);
      const height = Math.round(element.clientHeight * ratio);
      if (element.width !== width || element.height !== height) {
        element.width = width;
        element.height = height;
      }
      const event = frames.get();
      const fresh = performance.now() - receivedAt.current < STALE_MS;
      const points = event?.detected && fresh ? event.landmarks?.image : undefined;
      if (!points) {
        ctx.clearRect(0, 0, width, height);
        return;
      }
      drawHud(ctx, width, height, { hands: [points.map(([x, y]) => ({ x, y }))], faces: [] }, { hands: true, eyes: false }, reduceMotion ? 0 : time);
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, [frames]);

  return <canvas ref={canvas} className="pointer-events-none absolute inset-0 h-full w-full" aria-hidden />;
}

function useFrameAspect(): number {
  const { frames } = useRecognition();
  const [aspect, setAspect] = useState(4 / 3);
  useEffect(() => frames.subscribe(() => {
    const next = frames.get()?.landmarks?.aspect;
    if (next && Math.abs(next - aspect) > 0.01) setAspect(next);
  }), [frames, aspect]);
  return aspect;
}

interface Props {
  showPicture?: boolean;
  /** Drawn over the picture, such as a recording countdown. */
  overlay?: ReactNode;
  footer?: ReactNode;
}

export function LiveViewport({ showPicture = true, overlay, footer }: Props) {
  const recognition = useRecognition();
  const aspect = useFrameAspect();
  const [attempt, setAttempt] = useState(0);
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);
  const [overlayOn, setOverlayOn] = useState(true);
  const state = recognition.recognition?.state;
  const running = recognition.running;
  const connected = running && recognition.camera?.state === 'connected';
  const demo = recognition.recognition?.source === 'demo';
  const fps = recognition.recognition?.metrics?.fps;

  useEffect(() => {
    // A new session is a new stream.
    if (recognition.recognition?.session_id) {
      setAttempt((value) => value + 1);
      setLoaded(false);
      setFailed(false);
    }
  }, [recognition.recognition?.session_id]);

  const cameraError = recognition.camera?.error ?? (state === 'error' ? recognition.recognition?.error : null);

  return (
    <div>
      <div
        className="viewport relative flex items-center justify-center overflow-hidden rounded-xl text-center"
        style={{ aspectRatio: String(aspect) }}
      >
        {connected ? (
          <>
            {showPicture && !failed && (
              <img
                key={attempt}
                alt={demo ? 'Demo camera picture' : 'Live camera picture'}
                className={`absolute inset-0 h-full w-full object-fill transition-opacity ${loaded ? 'opacity-100' : 'opacity-0'}`}
                crossOrigin="use-credentials"
                onLoad={() => setLoaded(true)}
                onError={() => { setLoaded(false); setFailed(true); }}
                src={cameraStreamUrl(attempt)}
              />
            )}
            {(!showPicture || failed) && (
              <p className="absolute bottom-14 px-6 text-xs text-[#9baabe]">
                {failed ? 'The camera picture could not be loaded, but tracking still works.' : 'Camera picture hidden. Only the tracked hand is drawn.'}
              </p>
            )}
            {showPicture && !loaded && !failed && (
              <p className="flex items-center gap-2 text-sm text-[#9baabe]" role="status"><Loader2 size={16} className="animate-spin" aria-hidden />Loading the picture…</p>
            )}
            {overlayOn && <HudCanvas />}
            <div className="absolute inset-x-3 top-3 flex items-center justify-between gap-2 text-xs text-white">
              <span className="flex items-center gap-2 rounded-full bg-black/55 px-2.5 py-1 backdrop-blur-sm">
                <span className="live-dot h-2 w-2 rounded-full bg-[#e5534b]" aria-hidden />
                {demo ? 'Demo camera' : 'Live'}
              </span>
              <span className="flex items-center gap-1.5">
                {fps != null && <span className="rounded-full bg-black/55 px-2.5 py-1 tabular-nums backdrop-blur-sm">{Math.round(fps)} FPS</span>}
                <button
                  type="button"
                  onClick={() => setOverlayOn((on) => !on)}
                  className="rounded-full bg-black/55 p-1.5 backdrop-blur-sm hover:bg-black/70"
                  aria-label={overlayOn ? 'Hide hand tracking overlay' : 'Show hand tracking overlay'}
                  aria-pressed={overlayOn}
                >
                  {overlayOn ? <Eye size={14} aria-hidden /> : <EyeOff size={14} aria-hidden />}
                </button>
              </span>
            </div>
            <div className="absolute bottom-3 left-3"><GestureChip /></div>
          </>
        ) : (
          <div className="flex max-w-md flex-col items-center px-6 text-[#dbe5f0]">
            {running
              ? <ScanSearch size={34} className="mb-3 text-hud" aria-hidden />
              : <CameraOff size={34} className="mb-3 text-hud" aria-hidden />}
            <p className="font-medium">
              {state === 'busy' ? 'Someone else is using the camera'
                : state === 'error' ? 'The camera stopped'
                  : running ? 'Opening the camera…' : 'Camera is off'}
            </p>
            <p className="mb-5 mt-1 text-sm text-[#9baabe]">
              {cameraError
                ?? (state === 'busy'
                  ? 'Another account signed in to this backend has the camera. It frees up when they stop.'
                  : running
                    ? 'Your picture appears here as soon as the camera connects.'
                    : 'Start the camera to see your hand tracked live. No webcam? The demo camera plays back a recorded hand.')}
            </p>
            {!running && state !== 'busy' && <StartCameraButtons />}
          </div>
        )}
        {overlay}
      </div>
      {footer}
    </div>
  );
}
