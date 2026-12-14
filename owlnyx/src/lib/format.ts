const numberFormat = new Intl.NumberFormat();
const compactFormat = new Intl.NumberFormat(undefined, { notation: 'compact', maximumFractionDigits: 1 });
const relative = new Intl.RelativeTimeFormat(undefined, { numeric: 'auto' });

export function formatCount(value: number | null | undefined): string {
  if (value == null) return '—';
  return value >= 10_000 ? compactFormat.format(value) : numberFormat.format(value);
}

export function formatPercent(value: number | null | undefined, digits = 0): string {
  return value == null ? '—' : `${(value * 100).toFixed(digits)}%`;
}

export function formatMs(value: number | null | undefined): string {
  return value == null ? '—' : `${value < 10 ? value.toFixed(1) : Math.round(value)} ms`;
}

export function formatFps(value: number | null | undefined): string {
  return value == null ? '—' : `${Math.round(value)} FPS`;
}

/** 0:42, 12:05, 1:02:33 for a live clock. */
export function formatClock(seconds: number): string {
  const total = Math.max(0, Math.floor(seconds));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = String(total % 60).padStart(2, '0');
  return h ? `${h}:${String(m).padStart(2, '0')}:${s}` : `${m}:${s}`;
}

/** 45 s, 12 min, 3 h 20 min for a total. */
export function formatDuration(seconds: number | null | undefined): string {
  if (seconds == null) return '—';
  if (seconds < 60) return `${Math.round(seconds)} s`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest ? `${hours} h ${rest} min` : `${hours} h`;
}

export function timeAgo(iso: string, now = Date.now()): string {
  const seconds = Math.round((new Date(iso).getTime() - now) / 1000);
  const abs = Math.abs(seconds);
  if (abs < 10) return 'just now';
  if (abs < 60) return relative.format(seconds, 'second');
  if (abs < 3600) return relative.format(Math.round(seconds / 60), 'minute');
  if (abs < 86_400) return relative.format(Math.round(seconds / 3600), 'hour');
  return relative.format(Math.round(seconds / 86_400), 'day');
}

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
}

export function formatTime(iso: string): string {
  return new Date(iso).toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit', second: '2-digit' });
}

export function shortDate(isoDate: string): string {
  // A YYYY-MM-DD date is a calendar day, so it is read as local midnight rather than UTC.
  const [year, month, day] = isoDate.split('-').map(Number);
  return new Date(year, month - 1, day).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}

export function greeting(date = new Date()): string {
  const hour = date.getHours();
  if (hour < 5) return 'Good evening';
  if (hour < 12) return 'Good morning';
  if (hour < 18) return 'Good afternoon';
  return 'Good evening';
}

export function prettyLabel(label: string): string {
  const clean = label.replace(/^pose:/, '').replace(/_/g, ' ').toLowerCase();
  return clean.charAt(0).toUpperCase() + clean.slice(1);
}

/** "Chrome on Windows" from a user-agent string, for the signed-in devices list. */
export function describeDevice(userAgent: string): string {
  if (!userAgent) return 'Unknown device';
  const ua = userAgent.toLowerCase();
  const browser = ua.includes('edg/') ? 'Edge'
    : ua.includes('opr/') || ua.includes('opera') ? 'Opera'
      : ua.includes('firefox/') ? 'Firefox'
        : ua.includes('chrome/') || ua.includes('crios/') ? 'Chrome'
          : ua.includes('safari/') ? 'Safari'
            : ua.includes('python') || ua.includes('curl') || ua.includes('httpx') || ua.includes('testclient')
              ? 'Script'
              : 'Browser';
  const system = ua.includes('windows') ? 'Windows'
    : ua.includes('android') ? 'Android'
      : ua.includes('iphone') || ua.includes('ipad') ? 'iOS'
        : ua.includes('mac os') || ua.includes('macintosh') ? 'macOS'
          : ua.includes('cros') ? 'ChromeOS'
            : ua.includes('linux') ? 'Linux'
              : '';
  return system ? `${browser} on ${system}` : browser;
}
