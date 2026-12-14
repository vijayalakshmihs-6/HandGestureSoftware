import { render } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import type { ReactNode } from 'react';
import { LiveFrames } from '@/lib/liveFrames';
import type { Gesture, Profile, RecognitionStatus, StatsSummary } from '@/services/api';

export const USER = { id: 'user-1', email: 'sam@example.test', name: 'Sam', createdAt: '2026-01-01' };

export const GESTURES: Gesture[] = [
  { id: 'FIST', name: 'Fist', kind: 'builtin', enabled: true, description: 'Close all fingers.', desktop_default: 'Play / pause', outline: [] },
  { id: 'PEACE', name: 'Peace sign', kind: 'builtin', enabled: false, description: 'Two fingers up.', outline: [] },
  { id: 'custom:wave', name: 'Wave', kind: 'custom', enabled: true, description: 'Your own pose.', outline: [], sample_count: 40 },
];

export const PROFILE: Profile = {
  id: 'profile-1', name: 'Default', active: true, custom_count: 1, gestures: GESTURES,
  created_at: '2026-01-01T00:00:00+00:00', updated_at: '2026-01-01T00:00:00+00:00',
};

export const SUMMARY: StatsSummary = {
  days: 7, since: '2026-01-01T00:00:00+00:00', sessions: 3, active_s: 1800, gestures: 42, detection_rate: 0.8,
  avg_fps: 29.5, avg_latency_ms: 12.2, worst_p95_latency_ms: 25,
  daily: Array.from({ length: 7 }, (_, i) => ({ date: `2026-01-0${i + 1}`, gestures: i, sessions: 1, active_s: 60 })),
  top_gestures: [{ gesture_id: 'FIST', name: 'Fist', kind: 'builtin', count: 20 }],
  by_hour: Array.from({ length: 24 }, () => 1),
  retention_days: 90,
};

export class MockApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = 'ApiError';
  }
}

/** The '@/services/api' module, with every call a successful vi.fn(). */
export function apiModule() {
  return {
    ApiError: MockApiError,
    cameraStreamUrl: () => 'about:blank',
    api: {
      me: vi.fn().mockResolvedValue(USER),
      login: vi.fn().mockResolvedValue(USER),
      register: vi.fn().mockResolvedValue(USER),
      logout: vi.fn().mockResolvedValue(undefined),
      health: vi.fn().mockResolvedValue({ status: 'ok', version: '2.1.0', model_available: true }),
      profiles: vi.fn().mockResolvedValue([PROFILE]),
      mappings: vi.fn().mockResolvedValue([]),
      gestures: vi.fn().mockResolvedValue(GESTURES),
      activity: vi.fn().mockResolvedValue([]),
      statsSummary: vi.fn().mockResolvedValue(SUMMARY),
      recognitionSessions: vi.fn().mockResolvedValue([]),
      profileSettings: vi.fn().mockResolvedValue({ swipe_distance: 0.22, show_preview: true, practice_mode: false }),
      actionCatalog: vi.fn().mockResolvedValue({
        types: [
          { id: 'none', label: 'Do nothing', field: null },
          { id: 'open_url', label: 'Open a website', field: 'url' },
          { id: 'keyboard_shortcut', label: 'Press a shortcut', field: 'keys' },
        ],
        system_actions: [{ id: 'play_pause', label: 'Play / pause' }],
        media_actions: [],
      }),
      updateGesture: vi.fn().mockResolvedValue(GESTURES[0]),
      saveMapping: vi.fn().mockResolvedValue({}),
      deleteMapping: vi.fn().mockResolvedValue(undefined),
      activateProfile: vi.fn().mockResolvedValue(PROFILE),
      deviceSessions: vi.fn().mockResolvedValue([]),
      startRecognition: vi.fn(),
      stopRecognition: vi.fn(),
    },
  };
}

const STOPPED: RecognitionStatus = {
  state: 'stopped', active_profile_id: 'profile-1', active_profile_name: 'Default', latest_event: null, error: null,
  source: null, session_id: null, started_at: null, metrics: null,
};

/** The '@/context/RecognitionContext' module, with the camera off and the socket connected. */
export function recognitionModule() {
  const value = {
    recognition: STOPPED,
    camera: { state: 'stopped', camera_index: 0, last_frame_at: null, error: null },
    socketConnected: true,
    error: null,
    frames: new LiveFrames(),
    recentGestures: [],
    metricsHistory: [],
    running: false,
    start: vi.fn().mockResolvedValue(undefined),
    stop: vi.fn().mockResolvedValue(undefined),
    clearError: vi.fn(),
    onGesture: () => () => undefined,
  };
  return {
    LiveFrames,
    RecognitionProvider: ({ children }: { children: ReactNode }) => children,
    useRecognition: () => value,
    useLiveEvent: () => null,
  };
}

export async function renderApp(path: string) {
  const [{ default: App }, { AuthProvider }] = await Promise.all([import('@/App'), import('@/context/AuthContext')]);
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider><App /></AuthProvider>
    </MemoryRouter>,
  );
}
