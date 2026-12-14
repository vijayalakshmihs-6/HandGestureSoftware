import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from 'react';
import { RECOGNITION_WS_URL } from '@/config/env';
import { useAuth } from '@/context/AuthContext';
import {
  ApiError,
  api,
  type CameraSource,
  type CameraStatus,
  type GestureFired,
  type LiveMetrics,
  type RecognitionEvent,
  type RecognitionStatus,
} from '@/services/api';
import { LiveFrames } from '@/lib/liveFrames';

export { LiveFrames };

export interface MetricsSample extends LiveMetrics {
  at: number;
}

export interface RecognitionContextValue {
  recognition: RecognitionStatus | null;
  camera: CameraStatus | null;
  socketConnected: boolean;
  error: string | null;
  frames: LiveFrames;
  /** Gestures recognized while this page has been open, newest first. */
  recentGestures: GestureFired[];
  /** About two minutes of once-a-second metrics from the running session. */
  metricsHistory: MetricsSample[];
  running: boolean;
  start: (source?: CameraSource) => Promise<void>;
  stop: () => Promise<void>;
  clearError: () => void;
  onGesture: (listener: (gesture: GestureFired) => void) => () => void;
}

const RecognitionContext = createContext<RecognitionContextValue | null>(null);
const HISTORY_LENGTH = 120;
const RECENT_LENGTH = 40;

type StatusMessage = { type: 'status'; recognition: RecognitionStatus; camera: CameraStatus };

export function RecognitionProvider({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  const [recognition, setRecognition] = useState<RecognitionStatus | null>(null);
  const [camera, setCamera] = useState<CameraStatus | null>(null);
  const [socketConnected, setSocketConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [recentGestures, setRecentGestures] = useState<GestureFired[]>([]);
  const [metricsHistory, setMetricsHistory] = useState<MetricsSample[]>([]);
  const frames = useMemo(() => new LiveFrames(), []);
  const gestureListeners = useRef(new Set<(gesture: GestureFired) => void>());
  const sessionRef = useRef<string | null>(null);

  const applyStatus = useCallback((nextRecognition: RecognitionStatus, nextCamera: CameraStatus) => {
    setRecognition(nextRecognition);
    setCamera(nextCamera);
    setError(nextRecognition.error ?? nextCamera.error);
    const session = nextRecognition.session_id ?? null;
    if (session !== sessionRef.current) {
      sessionRef.current = session;
      setMetricsHistory([]);
    }
    const metrics = nextRecognition.metrics;
    if (metrics && nextRecognition.state === 'running') {
      setMetricsHistory((current) => {
        const last = current[current.length - 1];
        if (last && last.uptime_s === metrics.uptime_s) return current;
        return [...current, { ...metrics, at: Date.now() }].slice(-HISTORY_LENGTH);
      });
    }
    if (nextRecognition.state !== 'running' && nextRecognition.state !== 'starting') frames.push(null);
  }, [frames]);

  useEffect(() => {
    let active = true;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;
    let socket: WebSocket | undefined;
    let attempts = 0;

    const connect = () => {
      if (!active) return;
      socket = new WebSocket(RECOGNITION_WS_URL);
      socket.onopen = () => {
        attempts = 0;
        if (active) setSocketConnected(true);
      };
      socket.onmessage = (message) => {
        if (!active) return;
        let data: { type?: string };
        try {
          data = JSON.parse(String(message.data)) as { type?: string };
        } catch {
          setError('The backend sent an unreadable recognition event.');
          return;
        }
        if (data.type === 'status') {
          const status = data as StatusMessage;
          applyStatus(status.recognition, status.camera);
        } else if (data.type === 'gesture') {
          const gesture = data as GestureFired;
          setRecentGestures((current) => [gesture, ...current].slice(0, RECENT_LENGTH));
          gestureListeners.current.forEach((listener) => listener(gesture));
        } else if (data.type === 'recognition' || data.type === undefined) {
          frames.push(data as RecognitionEvent);
        }
      };
      socket.onerror = () => {
        if (active) setSocketConnected(false);
      };
      socket.onclose = (closeEvent) => {
        if (!active) return;
        setSocketConnected(false);
        if (closeEvent.code === 4401) {
          void logout().catch(() => undefined);
          return;
        }
        // Back off gently while the backend is down, so a stopped server isn't hammered.
        attempts += 1;
        retryTimer = setTimeout(connect, Math.min(1000 * 2 ** Math.min(attempts, 4), 15000));
      };
    };

    connect();
    return () => {
      active = false;
      if (retryTimer !== undefined) clearTimeout(retryTimer);
      socket?.close();
    };
  }, [user?.id, logout, applyStatus, frames]);

  const refresh = useCallback(async () => {
    try {
      const [nextRecognition, nextCamera] = await Promise.all([api.recognitionStatus(), api.cameraStatus()]);
      applyStatus(nextRecognition, nextCamera);
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 401) {
        await logout();
        return;
      }
      setError(cause instanceof Error ? cause.message : 'The recognition backend could not be reached.');
    }
  }, [logout, applyStatus]);

  useEffect(() => {
    void refresh();
    // The socket pushes status changes; polling is the fallback, and covers another user's camera use.
    const timer = setInterval(() => void refresh(), socketConnected ? 5000 : 2000);
    return () => clearInterval(timer);
  }, [refresh, socketConnected]);

  const start = useCallback(async (source?: CameraSource) => {
    try {
      setError(null);
      const status = await api.startRecognition(source);
      setRecognition(status);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Recognition could not be started.');
      throw cause;
    }
  }, []);

  const stop = useCallback(async () => {
    try {
      setError(null);
      setRecognition(await api.stopRecognition());
      frames.push(null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Recognition could not be stopped.');
      throw cause;
    }
  }, [frames]);

  const clearError = useCallback(() => setError(null), []);
  const onGesture = useCallback((listener: (gesture: GestureFired) => void) => {
    gestureListeners.current.add(listener);
    return () => {
      gestureListeners.current.delete(listener);
    };
  }, []);

  const running = recognition?.state === 'running' || recognition?.state === 'starting';
  const value = useMemo(
    () => ({
      recognition, camera, socketConnected, error, frames, recentGestures, metricsHistory, running,
      start, stop, clearError, onGesture,
    }),
    [recognition, camera, socketConnected, error, frames, recentGestures, metricsHistory, running,
      start, stop, clearError, onGesture],
  );
  return <RecognitionContext.Provider value={value}>{children}</RecognitionContext.Provider>;
}

export function useRecognition(): RecognitionContextValue {
  const context = useContext(RecognitionContext);
  if (context === null) throw new Error('useRecognition must be used within RecognitionProvider.');
  return context;
}

/** The latest frame. Re-renders the caller on every frame, so keep it to small components. */
export function useLiveEvent(): RecognitionEvent | null {
  const { frames } = useRecognition();
  return useSyncExternalStore(frames.subscribe, frames.get, frames.get);
}
