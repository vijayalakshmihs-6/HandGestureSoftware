const tones = {
  success: 'bg-success/15 text-success',
  neutral: 'bg-surface-2 text-muted',
  warning: 'bg-warning/15 text-warning',
  danger: 'bg-danger/15 text-danger',
};
export function StatusBadge({ tone = 'neutral', children }: { tone?: keyof typeof tones; children: React.ReactNode }) {
  return <span className={`inline-flex items-center rounded-md px-2.5 py-0.5 text-xs font-medium ${tones[tone]}`}>{children}</span>;
}
