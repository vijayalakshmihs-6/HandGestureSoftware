export function OwlLogo({ size = 44 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M14 10l10 8h16l10-8v24c0 12-8 20-18 20S14 46 14 34z" />
      <circle cx="24" cy="30" r="5" /><circle cx="40" cy="30" r="5" /><path d="M30 38l2 4 2-4" />
    </svg>
  );
}
