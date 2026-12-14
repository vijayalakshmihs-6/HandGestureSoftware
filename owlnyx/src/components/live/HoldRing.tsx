/** How far a pose is towards being confirmed by holding it. */
export function HoldRing({ progress, size = 40, label }: { progress: number; size?: number; label?: string }) {
  const radius = 15;
  const circumference = 2 * Math.PI * radius;
  const clamped = Math.min(Math.max(progress, 0), 1);
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 36 36"
      role="progressbar"
      aria-label={label ?? 'Hold to confirm'}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(clamped * 100)}
    >
      <circle cx="18" cy="18" r={radius} fill="none" stroke="currentColor" strokeOpacity="0.18" strokeWidth="3" />
      <circle
        cx="18"
        cy="18"
        r={radius}
        fill="none"
        stroke="currentColor"
        strokeWidth="3"
        strokeLinecap="round"
        strokeDasharray={circumference}
        strokeDashoffset={circumference * (1 - clamped)}
        transform="rotate(-90 18 18)"
        style={{ transition: 'stroke-dashoffset 90ms linear' }}
      />
    </svg>
  );
}
