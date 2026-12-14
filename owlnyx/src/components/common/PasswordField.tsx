import { useId, useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';

interface Props {
  label: string;
  value: string;
  onChange: (value: string) => void;
  autoComplete: string;
  minLength?: number;
  className?: string;
}

export function PasswordField({ label, value, onChange, autoComplete, minLength, className = '' }: Props) {
  const id = useId();
  const [visible, setVisible] = useState(false);
  const [capsLock, setCapsLock] = useState(false);
  return (
    <div className={className}>
      <label htmlFor={id} className="block text-sm font-medium text-ink">{label}</label>
      <div className="relative mt-1.5">
        <input
          id={id}
          className="input pr-11"
          type={visible ? 'text' : 'password'}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyUp={(event) => setCapsLock(event.getModifierState?.('CapsLock') ?? false)}
          onBlur={() => setCapsLock(false)}
          autoComplete={autoComplete}
          minLength={minLength}
          maxLength={128}
          required
        />
        <button
          type="button"
          className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded-md p-1.5 text-muted hover:bg-surface-2 hover:text-ink"
          onClick={() => setVisible((shown) => !shown)}
          aria-label={visible ? `Hide ${label.toLowerCase()}` : `Show ${label.toLowerCase()}`}
          aria-pressed={visible}
        >
          {visible ? <EyeOff size={16} aria-hidden /> : <Eye size={16} aria-hidden />}
        </button>
      </div>
      {capsLock && <p className="mt-1 text-xs text-warning" role="status">Caps Lock is on.</p>}
    </div>
  );
}

const COMMON = /^(password|qwerty|letmein|welcome|admin|iloveyou|12345|abc123|monkey|dragon)/i;

/** 0 (too short) to 4 (strong). A rough guide, not a guarantee. */
export function passwordScore(password: string): number {
  if (password.length < 12) return 0;
  let score = 1;
  if (password.length >= 16) score += 1;
  const classes = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((pattern) => pattern.test(password)).length;
  if (classes >= 3 || (classes >= 2 && password.includes(' '))) score += 1;
  if (new Set(password.toLowerCase()).size >= 8 && !COMMON.test(password) && !/(.)\1{3,}/.test(password)) score += 1;
  return Math.min(score, 4);
}

const LABELS = ['At least 12 characters', 'Weak', 'Fair', 'Good', 'Strong'];
const TONES = ['bg-line', 'bg-danger', 'bg-warning', 'bg-success', 'bg-success'];

export function PasswordStrength({ password }: { password: string }) {
  if (!password) return null;
  const score = passwordScore(password);
  return (
    <div className="mt-2" aria-live="polite">
      <div className="flex gap-1" aria-hidden>
        {[1, 2, 3, 4].map((step) => (
          <span key={step} className={`h-1 flex-1 rounded-full ${score >= step ? TONES[score] : 'bg-line'}`} />
        ))}
      </div>
      <p className="mt-1 text-xs text-muted">Password strength: {LABELS[score]}</p>
    </div>
  );
}
