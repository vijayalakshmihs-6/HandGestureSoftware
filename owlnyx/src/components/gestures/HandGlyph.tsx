import { ArrowLeft, ArrowRight, Hand } from 'lucide-react';
import { FINGERTIPS, HAND_CONNECTIONS } from '@/lib/hand';
import type { Gesture } from '@/services/api';

interface Props {
  gesture?: Pick<Gesture, 'id' | 'kind' | 'outline' | 'name'>;
  outline?: number[][];
  size?: number;
  active?: boolean;
}

/** A small drawing of a pose, from its 21 landmarks. */
export function HandGlyph({ gesture, outline, size = 56, active = false }: Props) {
  const points = outline ?? gesture?.outline ?? [];
  const tone = active ? 'text-accent' : 'text-muted';
  const frame = `relative flex shrink-0 items-center justify-center rounded-xl border ${active ? 'border-accent/50 bg-accent-soft' : 'border-line bg-surface-2'}`;
  if (points.length !== 21) {
    return (
      <span className={`${frame} ${tone}`} style={{ width: size, height: size }} aria-hidden>
        <Hand size={size * 0.45} strokeWidth={1.5} />
      </span>
    );
  }
  const pad = 0.14;
  const scale = 1 - pad * 2;
  const p = points.map(([x, y]) => [pad + x * scale, pad + y * scale]);
  const motion = gesture?.id === 'SWIPE_RIGHT' ? ArrowRight : gesture?.id === 'SWIPE_LEFT' ? ArrowLeft : null;
  const Motion = motion;
  return (
    <span className={`${frame} ${tone}`} style={{ width: size, height: size }} aria-hidden>
      <svg viewBox="0 0 1 1" width={size} height={size} fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round">
        <polygon
          points={[0, 1, 5, 9, 13, 17].map((i) => p[i].join(',')).join(' ')}
          fill="currentColor"
          fillOpacity={0.12}
          stroke="none"
        />
        {HAND_CONNECTIONS.map(([a, b]) => (
          <line key={`${a}-${b}`} x1={p[a][0]} y1={p[a][1]} x2={p[b][0]} y2={p[b][1]} strokeWidth={0.035} />
        ))}
        {FINGERTIPS.map((i) => <circle key={i} cx={p[i][0]} cy={p[i][1]} r={0.03} fill="currentColor" stroke="none" />)}
      </svg>
      {Motion && (
        <span className="absolute -bottom-1.5 -right-1.5 flex h-5 w-5 items-center justify-center rounded-full border border-line bg-surface text-ink">
          <Motion size={12} />
        </span>
      )}
    </span>
  );
}
