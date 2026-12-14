import { useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Activity } from 'lucide-react';
import { ChartCard, ChartTooltip, DataTable, useChartColors } from '@/components/charts/ChartKit';
import { EmptyState } from '@/components/common/EmptyState';
import { PageHeader } from '@/components/common/PageHeader';
import { StartCameraButtons } from '@/components/live/LiveViewport';
import { useRecognition } from '@/context/RecognitionContext';
import {
  formatCount, formatDateTime, formatDuration, formatFps, formatMs, formatPercent, shortDate,
} from '@/lib/format';
import { api, type SessionRecord, type StatsSummary } from '@/services/api';

const RANGES = [7, 14, 30, 90];
const END_REASONS: Record<string, string> = {
  stopped: 'Stopped', signed_out: 'Signed out', shutdown: 'Backend stopped', interrupted: 'Interrupted',
  error: 'Error', running: 'Running', account_deleted: 'Account deleted',
};
const axisTick = (color: string) => ({ fill: color, fontSize: 12 });

function Kpi({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="px-5 py-4">
      <p className="text-2xl font-semibold tracking-tight tabular-nums text-ink">{value}</p>
      <p className="mt-0.5 text-sm text-muted">{label}</p>
      {hint && <p className="mt-0.5 text-xs text-subtle">{hint}</p>}
    </div>
  );
}

function LiveCharts() {
  const { metricsHistory, running } = useRecognition();
  const colors = useChartColors();
  if (!running) return null;
  const start = metricsHistory[0]?.at ?? Date.now();
  const data = metricsHistory.map((sample) => ({
    t: Math.round((sample.at - start) / 100) / 10,
    fps: sample.fps,
    latency: sample.latency_ms ?? 0,
  }));
  const charts = [
    { key: 'fps', title: 'Frame rate right now', unit: (v: number) => formatFps(v) },
    { key: 'latency', title: 'Detector time right now', unit: (v: number) => formatMs(v) },
  ] as const;
  return (
    <div className="mb-5 grid gap-5 lg:grid-cols-2">
      {charts.map((chart) => (
        <ChartCard
          key={chart.key}
          title={chart.title}
          description="The last two minutes of this session, updated every second."
          empty={data.length < 2}
          emptyText="Collecting the first few seconds…"
          table={<DataTable head={['Seconds in', chart.key === 'fps' ? 'FPS' : 'ms']} rows={data.slice(-30).reverse().map((row) => [Math.round(row.t), row[chart.key].toFixed(1)])} />}
        >
          <div className="h-40">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data} margin={{ top: 6, right: 8, bottom: 0, left: -12 }}>
                <CartesianGrid vertical={false} stroke={colors.grid} strokeWidth={1} />
                <XAxis dataKey="t" type="number" domain={['dataMin', 'dataMax']} allowDecimals={false} tick={axisTick(colors.axis)} tickLine={false} axisLine={{ stroke: colors.grid }} tickFormatter={(v: number) => `${v}s`} minTickGap={32} />
                <YAxis tick={axisTick(colors.axis)} tickLine={false} axisLine={false} width={44} allowDecimals={false} domain={[0, 'auto']} />
                <Tooltip
                  cursor={{ stroke: colors.axis, strokeWidth: 1 }}
                  content={<ChartTooltip format={chart.unit} labelFormat={(label) => `${label} s into the session`} />}
                />
                <Line type="monotone" dataKey={chart.key} stroke={colors.series} strokeWidth={2} dot={false} isAnimationActive={false}
                  activeDot={{ r: 4, fill: colors.series, stroke: colors.surface, strokeWidth: 2 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      ))}
    </div>
  );
}

function SessionsTable({ sessions }: { sessions: SessionRecord[] }) {
  return (
    <section className="card mt-5 overflow-hidden" aria-labelledby="sessions-heading">
      <div className="border-b border-line px-5 py-4">
        <h2 id="sessions-heading" className="font-medium text-ink">Recent sessions</h2>
        <p className="mt-0.5 text-sm text-muted">Each time the camera ran, with how well the recognizer kept up.</p>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[44rem] text-left text-sm">
          <thead className="bg-surface-2/60 text-xs text-muted">
            <tr>
              <th className="px-5 py-2 font-medium">Started</th>
              <th className="px-3 py-2 font-medium">Profile</th>
              <th className="px-3 py-2 text-right font-medium">Length</th>
              <th className="px-3 py-2 text-right font-medium">Gestures</th>
              <th className="px-3 py-2 text-right font-medium">Frame rate</th>
              <th className="px-3 py-2 text-right font-medium">Detector</th>
              <th className="px-3 py-2 text-right font-medium">Hand in view</th>
              <th className="px-5 py-2 font-medium">Ended</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {sessions.map((session) => (
              <tr key={session.id}>
                <td className="whitespace-nowrap px-5 py-2.5 text-ink">
                  {formatDateTime(session.started_at)}
                  {session.source === 'demo' && <span className="ml-2 rounded bg-surface-2 px-1.5 py-0.5 text-xs text-muted">Demo</span>}
                </td>
                <td className="px-3 py-2.5 text-muted">{session.profile_name}</td>
                <td className="px-3 py-2.5 text-right tabular-nums text-ink">{formatDuration(session.duration_s)}</td>
                <td className="px-3 py-2.5 text-right tabular-nums text-ink">{formatCount(session.gestures)}</td>
                <td className="px-3 py-2.5 text-right tabular-nums text-ink">{formatFps(session.avg_fps)}</td>
                <td className="px-3 py-2.5 text-right tabular-nums text-ink" title={session.p95_latency_ms != null ? `95% of frames within ${formatMs(session.p95_latency_ms)}` : undefined}>{formatMs(session.avg_latency_ms)}</td>
                <td className="px-3 py-2.5 text-right tabular-nums text-ink">{formatPercent(session.detection_rate)}</td>
                <td className={`px-5 py-2.5 ${session.end_reason === 'error' ? 'text-danger' : 'text-muted'}`} title={session.error ?? undefined}>
                  {END_REASONS[session.end_reason] ?? session.end_reason}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default function PerformancePage() {
  const colors = useChartColors();
  const { recognition } = useRecognition();
  const [days, setDays] = useState(14);
  const [summary, setSummary] = useState<StatsSummary | null>(null);
  const [sessions, setSessions] = useState<SessionRecord[]>([]);
  const [error, setError] = useState<string | null>(null);
  const sessionId = recognition?.session_id ?? null;

  useEffect(() => {
    let active = true;
    Promise.all([api.statsSummary(days), api.recognitionSessions(15)])
      .then(([nextSummary, nextSessions]) => {
        if (!active) return;
        setSummary(nextSummary);
        setSessions(nextSessions);
        setError(null);
      })
      .catch((cause: unknown) => active && setError(cause instanceof Error ? cause.message : 'Statistics could not be loaded.'));
    return () => { active = false; };
  }, [days, sessionId]);

  const hasData = Boolean(summary && (summary.sessions > 0 || summary.gestures > 0));
  const maxTop = Math.max(1, ...(summary?.top_gestures.map((item) => item.count) ?? [1]));
  const hours = (summary?.by_hour ?? []).map((count, hour) => ({ hour, count }));
  const hourLabel = (hour: number) => new Date(2000, 0, 1, hour).toLocaleTimeString(undefined, { hour: 'numeric' });

  return (
    <>
      <PageHeader title="Performance" description="How often you use gestures, and how well recognition keeps up on this computer." />
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <div className="flex rounded-lg border border-line bg-surface p-0.5" role="group" aria-label="Time range">
          {RANGES.map((range) => (
            <button
              key={range}
              type="button"
              aria-pressed={days === range}
              onClick={() => setDays(range)}
              className={`rounded-md px-3 py-1.5 text-sm font-medium ${days === range ? 'bg-accent-soft text-accent' : 'text-muted hover:text-ink'}`}
            >
              {range} days
            </button>
          ))}
        </div>
        {summary?.retention_days && <p className="text-xs text-muted">History is kept for {summary.retention_days} days.</p>}
      </div>
      {error && <p className="mb-4 text-sm text-danger" role="alert">{error}</p>}

      <LiveCharts />

      {summary && !hasData ? (
        <div className="card">
          <EmptyState
            icon={Activity}
            title="Nothing to show yet"
            description="Statistics build up as you use the camera. Start it, or try the demo camera to see how this page fills in."
            action={<StartCameraButtons />}
          />
        </div>
      ) : (
        <>
          <section className="card mb-5 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 lg:divide-x lg:divide-line" aria-label={`Last ${days} days`}>
            <Kpi label="Gestures recognized" value={summary ? formatCount(summary.gestures) : '…'} />
            <Kpi label="Time with camera on" value={summary ? formatDuration(summary.active_s) : '…'} />
            <Kpi label="Sessions" value={summary ? formatCount(summary.sessions) : '…'} />
            <Kpi label="Average frame rate" value={summary ? formatFps(summary.avg_fps) : '…'} />
            <Kpi label="Average detector time" value={summary ? formatMs(summary.avg_latency_ms) : '…'} hint={summary?.worst_p95_latency_ms != null ? `Slowest 5%: ${formatMs(summary.worst_p95_latency_ms)}` : undefined} />
            <Kpi label="Hand in view" value={summary ? formatPercent(summary.detection_rate) : '…'} hint="Of frames checked" />
          </section>

          <div className="grid gap-5 lg:grid-cols-12">
            <ChartCard
              className="lg:col-span-8"
              title="Gestures per day"
              table={<DataTable head={['Day', 'Gestures', 'Sessions']} rows={(summary?.daily ?? []).map((day) => [shortDate(day.date), day.gestures, day.sessions])} />}
            >
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={summary?.daily ?? []} margin={{ top: 6, right: 4, bottom: 0, left: -16 }} barCategoryGap={2}>
                    <CartesianGrid vertical={false} stroke={colors.grid} strokeWidth={1} />
                    <XAxis dataKey="date" tickFormatter={shortDate} tick={axisTick(colors.axis)} tickLine={false} axisLine={{ stroke: colors.grid }} minTickGap={24} />
                    <YAxis tick={axisTick(colors.axis)} tickLine={false} axisLine={false} allowDecimals={false} width={44} />
                    <Tooltip cursor={{ fill: colors.cursor }} content={<ChartTooltip format={(v) => `${formatCount(v)} gestures`} labelFormat={shortDate} />} />
                    <Bar dataKey="gestures" fill={colors.series} radius={[4, 4, 0, 0]} maxBarSize={24} isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              className="lg:col-span-4"
              title="Most used"
              empty={!summary?.top_gestures.length}
              emptyText="No gestures in this range."
              table={<DataTable head={['Gesture', 'Times']} rows={(summary?.top_gestures ?? []).map((item) => [item.name, item.count])} />}
            >
              <ol className="space-y-3">
                {summary?.top_gestures.map((item) => (
                  <li key={item.gesture_id}>
                    <div className="flex items-baseline justify-between gap-3 text-sm">
                      <span className="truncate text-ink">{item.name}</span>
                      <span className="tabular-nums text-muted">{formatCount(item.count)}</span>
                    </div>
                    <div className="mt-1 h-2 rounded-full bg-surface-2" aria-hidden>
                      <div className="h-full rounded-full" style={{ width: `${(item.count / maxTop) * 100}%`, background: colors.series }} />
                    </div>
                  </li>
                ))}
              </ol>
            </ChartCard>

            <ChartCard
              className="lg:col-span-12"
              title="Time of day"
              description="When you make gestures, in your time zone."
              table={<DataTable head={['Hour', 'Gestures']} rows={hours.map((item) => [hourLabel(item.hour), item.count])} />}
            >
              <div className="h-40">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={hours} margin={{ top: 6, right: 4, bottom: 0, left: -16 }} barCategoryGap={2}>
                    <CartesianGrid vertical={false} stroke={colors.grid} strokeWidth={1} />
                    <XAxis dataKey="hour" tickFormatter={hourLabel} tick={axisTick(colors.axis)} tickLine={false} axisLine={{ stroke: colors.grid }} interval={2} />
                    <YAxis tick={axisTick(colors.axis)} tickLine={false} axisLine={false} allowDecimals={false} width={44} />
                    <Tooltip cursor={{ fill: colors.cursor }} content={<ChartTooltip format={(v) => `${formatCount(v)} gestures`} labelFormat={(label) => hourLabel(Number(label))} />} />
                    <Bar dataKey="count" fill={colors.series} radius={[4, 4, 0, 0]} maxBarSize={24} isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          </div>
          {sessions.length > 0 && <SessionsTable sessions={sessions} />}
        </>
      )}
    </>
  );
}
