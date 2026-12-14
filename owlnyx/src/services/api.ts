import { API_BASE_URL } from '@/config/env';

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = 'ApiError';
  }
}

export interface User {
  id: string;
  email: string;
  name: string;
  createdAt: string;
}

export type GestureKind = 'builtin' | 'builtin_pose' | 'builtin_motion' | 'custom';

export interface Gesture {
  id: string;
  name: string;
  kind: GestureKind;
  enabled: boolean;
  description?: string;
  desktop_default?: string;
  /** 21 [x, y] points fitted to a 0–1 box, or empty when there is no picture of the pose. */
  outline?: number[][];
  sample_count?: number;
}

export interface Profile {
  id: string;
  name: string;
  active: boolean;
  created_at?: string;
  updated_at?: string;
  custom_count?: number;
  gestures: Gesture[];
}

export interface ActionMapping {
  id: string;
  gesture_id: string;
  action_type: string;
  action_config: Record<string, unknown>;
  enabled: boolean;
  summary?: string;
  updated_at: string;
}

export interface ActionCatalog {
  types: { id: string; label: string; field: string | null }[];
  system_actions: { id: string; label: string }[];
  media_actions: string[];
}

export interface LandmarkPayload {
  image: number[][];
  world: number[][];
  aspect: number;
}

export interface RecognitionEvent {
  type?: 'recognition';
  sequence: number;
  gesture_label: string | null;
  detected: boolean;
  timestamp: string;
  candidate_label?: string | null;
  hold_progress?: number;
  landmarks?: LandmarkPayload;
  handedness?: string;
  confidence?: number;
}

export interface GestureFired {
  type: 'gesture';
  id?: number;
  gesture_id: string;
  name: string;
  kind: string;
  timestamp: string;
  handedness?: string | null;
  confidence?: number | null;
  session_id?: string | null;
  profile_id?: string | null;
}

export interface LiveMetrics {
  fps: number;
  latency_ms: number | null;
  latency_p95_ms: number | null;
  hand_rate: number;
  frames: number;
  processed_frames: number;
  hand_frames: number;
  gestures: number;
  uptime_s: number;
  avg_fps: number | null;
  avg_latency_ms: number | null;
}

export type CameraSource = 'camera' | 'demo';

export interface RecognitionStatus {
  state: 'starting' | 'running' | 'stopping' | 'stopped' | 'error' | 'busy';
  active_profile_id: string | null;
  active_profile_name: string | null;
  latest_event?: RecognitionEvent | null;
  error: string | null;
  source?: CameraSource | null;
  session_id?: string | null;
  started_at?: string | null;
  metrics?: LiveMetrics | null;
}

export interface CameraStatus {
  state: 'starting' | 'connected' | 'disconnected' | 'stopped' | 'error' | 'busy';
  camera_index: number;
  source?: CameraSource | null;
  last_frame_at: string | null;
  error: string | null;
}

export interface Health {
  status: string;
  version?: string;
  model_available?: boolean;
  demo_camera?: boolean;
}

export interface ProfileSettings {
  swipe_distance: number;
  show_preview: boolean;
  practice_mode: boolean;
}

export interface ActivityItem {
  id: number;
  session_id: string | null;
  profile_id: string | null;
  gesture_id: string;
  name: string;
  kind: string;
  handedness: string | null;
  confidence: number | null;
  timestamp: string;
}

export interface SessionRecord {
  id: string;
  profile_id: string | null;
  profile_name: string;
  source: CameraSource;
  started_at: string;
  ended_at: string | null;
  duration_s: number;
  frames: number;
  hand_frames: number;
  gestures: number;
  detection_rate: number | null;
  avg_fps: number | null;
  avg_latency_ms: number | null;
  p95_latency_ms: number | null;
  end_reason: string;
  error: string | null;
}

export interface StatsSummary {
  days: number;
  since: string;
  sessions: number;
  active_s: number;
  gestures: number;
  detection_rate: number | null;
  avg_fps: number | null;
  avg_latency_ms: number | null;
  worst_p95_latency_ms: number | null;
  daily: { date: string; gestures: number; sessions: number; active_s: number }[];
  top_gestures: { gesture_id: string; name: string; kind: string; count: number }[];
  by_hour: number[];
  retention_days?: number;
}

export interface DeviceSession {
  id: string;
  created_at: string;
  last_seen_at: string;
  expires_at: string;
  user_agent: string;
  current: boolean;
}

export interface DownloadedFile {
  blob: Blob;
  filename: string;
}

function backendUnreachable(): ApiError {
  return new ApiError(`Can't reach the Owlnyx backend at ${API_BASE_URL}. Check that it is running.`, 0);
}

async function send(path: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers);
  if (init.body !== undefined) headers.set('Content-Type', 'application/json');
  try {
    return await fetch(`${API_BASE_URL}${path}`, { ...init, headers, credentials: 'include' });
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') throw cause;
    throw backendUnreachable();
  }
}

async function failure(response: Response): Promise<ApiError> {
  const payload: unknown = await response.json().catch(() => null);
  let detail = `Request failed (${response.status}).`;
  if (typeof payload === 'object' && payload !== null && 'detail' in payload) {
    const value = (payload as { detail: unknown }).detail;
    if (typeof value === 'string') detail = value;
    else if (Array.isArray(value) && value.length && typeof value[0]?.msg === 'string') {
      // FastAPI validation errors: report the first, which is usually the one to fix.
      detail = String(value[0].msg).replace(/^Value error, /, '');
    }
  }
  return new ApiError(detail, response.status);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await send(path, init);
  if (!response.ok) throw await failure(response);
  if (response.status === 204) return undefined as T;
  return (await response.json().catch(() => null)) as T;
}

async function download(path: string, fallbackName: string): Promise<DownloadedFile> {
  const response = await send(path, {});
  if (!response.ok) throw await failure(response);
  const disposition = response.headers.get('Content-Disposition') ?? '';
  const filename = /filename="([^"]+)"/.exec(disposition)?.[1] ?? fallbackName;
  return { blob: await response.blob(), filename };
}

function jsonBody(value: unknown): string {
  return JSON.stringify(value);
}

const enc = encodeURIComponent;

type ApiUser = { id: string; email: string; name: string; created_at: string };

function mapUser(user: ApiUser): User {
  return { id: user.id, email: user.email, name: user.name, createdAt: user.created_at };
}

export const api = {
  async register(name: string, email: string, password: string): Promise<User> {
    const result = await request<{ user: ApiUser }>('/auth/register', {
      method: 'POST',
      body: jsonBody({ name, email, password }),
    });
    return mapUser(result.user);
  },
  async login(email: string, password: string): Promise<User> {
    const result = await request<{ user: ApiUser }>('/auth/login', {
      method: 'POST',
      body: jsonBody({ email, password }),
    });
    return mapUser(result.user);
  },
  async me(): Promise<User> {
    const result = await request<{ user: ApiUser }>('/auth/me');
    return mapUser(result.user);
  },
  async updateAccount(name: string): Promise<User> {
    const result = await request<{ user: ApiUser }>('/auth/me', { method: 'PATCH', body: jsonBody({ name }) });
    return mapUser(result.user);
  },
  changePassword: (currentPassword: string, newPassword: string) =>
    request<{ signed_out_sessions: number }>('/auth/password', {
      method: 'POST',
      body: jsonBody({ current_password: currentPassword, new_password: newPassword }),
    }),
  deleteAccount: (password: string) =>
    request<void>('/auth/me', { method: 'DELETE', body: jsonBody({ password }) }),
  deviceSessions: () => request<DeviceSession[]>('/auth/sessions'),
  revokeDeviceSession: (id: string) => request<void>(`/auth/sessions/${enc(id)}`, { method: 'DELETE' }),
  revokeOtherSessions: () =>
    request<{ signed_out_sessions: number }>('/auth/sessions/revoke-others', { method: 'POST' }),
  logout: () => request<void>('/auth/logout', { method: 'POST' }),

  health: () => request<Health>('/health'),
  cameraStatus: () => request<CameraStatus>('/camera/status'),
  recognitionStatus: () => request<RecognitionStatus>('/recognition/status'),
  startRecognition: (source?: CameraSource) =>
    request<RecognitionStatus>('/recognition/start', {
      method: 'POST',
      ...(source ? { body: jsonBody({ source }) } : {}),
    }),
  stopRecognition: () => request<RecognitionStatus>('/recognition/stop', { method: 'POST' }),

  activity: (limit = 50, before?: number) =>
    request<ActivityItem[]>(`/activity?limit=${limit}${before ? `&before=${before}` : ''}`),
  clearActivity: () => request<{ deleted: { gestures: number; sessions: number } }>('/activity', { method: 'DELETE' }),
  recognitionSessions: (limit = 20) => request<SessionRecord[]>(`/recognition/sessions?limit=${limit}`),
  statsSummary: (days: number) =>
    request<StatsSummary>(`/stats/summary?days=${days}&utc_offset_minutes=${-new Date().getTimezoneOffset()}`),

  actionCatalog: () => request<ActionCatalog>('/actions'),
  gestures: () => request<Gesture[]>('/gestures'),
  profiles: () => request<Profile[]>('/profiles'),
  createProfile: (name: string) =>
    request<Profile>('/profiles', { method: 'POST', body: jsonBody({ name }) }),
  renameProfile: (id: string, name: string) =>
    request<Profile>(`/profiles/${enc(id)}`, { method: 'PATCH', body: jsonBody({ name }) }),
  activateProfile: (id: string) => request<Profile>(`/profiles/${enc(id)}/activate`, { method: 'POST' }),
  duplicateProfile: (id: string, name?: string) =>
    request<Profile>(`/profiles/${enc(id)}/duplicate`, { method: 'POST', body: jsonBody(name ? { name } : {}) }),
  deleteProfile: (id: string) =>
    request<{ deleted: string; active_profile_id: string }>(`/profiles/${enc(id)}`, { method: 'DELETE' }),
  importProfile: (data: unknown, name?: string) =>
    request<Profile>('/profiles/import', { method: 'POST', body: jsonBody(name ? { data, name } : { data }) }),
  exportProfile: (id: string) => download(`/profiles/${enc(id)}/export`, 'owlnyx-profile.json'),
  exportDesktopSettings: (id: string) => download(`/profiles/${enc(id)}/export/desktop`, 'settings.json'),

  profileGestures: (id: string) => request<Gesture[]>(`/profiles/${enc(id)}/gestures`),
  enrollGesture: (id: string, name: string, samples: LandmarkPayload[]) =>
    request<Gesture & { sample_count: number; samples_used?: number }>(`/profiles/${enc(id)}/gestures/enroll`, {
      method: 'POST',
      body: jsonBody({ name, samples }),
    }),
  updateGesture: (profileId: string, gestureId: string, update: { name?: string; enabled?: boolean }) =>
    request<Gesture>(`/profiles/${enc(profileId)}/gestures/${enc(gestureId)}`, {
      method: 'PATCH',
      body: jsonBody(update),
    }),
  deleteGesture: (profileId: string, gestureId: string) =>
    request<{ deleted: string }>(`/profiles/${enc(profileId)}/gestures/${enc(gestureId)}`, { method: 'DELETE' }),
  mappings: (profileId: string) => request<ActionMapping[]>(`/profiles/${enc(profileId)}/mappings`),
  saveMapping: (
    profileId: string,
    gestureId: string,
    mapping: { action_type: string; action_config: Record<string, unknown>; enabled: boolean },
  ) =>
    request<ActionMapping>(`/profiles/${enc(profileId)}/mappings/${enc(gestureId)}`, {
      method: 'PUT',
      body: jsonBody(mapping),
    }),
  deleteMapping: (profileId: string, gestureId: string) =>
    request<void>(`/profiles/${enc(profileId)}/mappings/${enc(gestureId)}`, { method: 'DELETE' }),
  profileSettings: (profileId: string) => request<ProfileSettings>(`/profiles/${enc(profileId)}/settings`),
  updateProfileSettings: (profileId: string, settings: Partial<ProfileSettings>) =>
    request<ProfileSettings>(`/profiles/${enc(profileId)}/settings`, {
      method: 'PATCH',
      body: jsonBody(settings),
    }),
};

export function cameraStreamUrl(attempt: number): string {
  return `${API_BASE_URL}/camera/stream?attempt=${attempt}`;
}
