import { useEffect, useState, type FormEvent } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Hand, Lock, ShieldCheck } from 'lucide-react';
import { OwlLogo } from '@/components/layout/OwlLogo';
import { PasswordField, PasswordStrength } from '@/components/common/PasswordField';
import { useAuth } from '@/context/AuthContext';
import { api } from '@/services/api';

const POINTS = [
  { icon: Hand, text: 'Your camera and the hand recognizer run on this computer.' },
  { icon: Lock, text: 'Camera pictures are never saved. Recorded gestures are kept as numbers.' },
  { icon: ShieldCheck, text: 'Nothing is sent anywhere else.' },
];

/** Where to go after signing in: the private page that sent the person here, or the dashboard. */
export function destinationAfterSignIn(state: unknown): string {
  const from = typeof state === 'object' && state !== null ? (state as { from?: unknown }).from : undefined;
  // Only paths inside the app are honoured, so a crafted link can't send someone to another site.
  const inApp = typeof from === 'string' && from.startsWith('/') && !from.startsWith('//') && !from.includes('\\');
  if (inApp && !/^\/(login|signup)(?:[/?#]|$)/.test(from)) return from;
  return '/dashboard';
}

export default function AuthPage({ registering = false }: { registering?: boolean }) {
  const { user, loading, error: backendError, login, register } = useAuth();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [offline, setOffline] = useState(false);
  const navigate = useNavigate();
  const destination = destinationAfterSignIn(useLocation().state);

  useEffect(() => {
    if (loading || user) return;
    let active = true;
    api.health?.().then(() => active && setOffline(false)).catch(() => active && setOffline(true));
    return () => { active = false; };
  }, [loading, user]);

  if (loading) {
    return <main className="grid min-h-full place-items-center text-sm text-muted" role="status">Checking your session…</main>;
  }
  if (user) return <Navigate to={destination} replace />;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    if (registering && password !== confirmation) {
      setError('Passwords do not match.');
      return;
    }
    setSubmitting(true);
    try {
      if (registering) await register(name.trim(), email.trim(), password);
      else await login(email.trim(), password);
      navigate(destination, { replace: true });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Authentication failed.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="flex min-h-full items-center justify-center bg-bg px-4 py-10">
      <div className="grid w-full max-w-4xl overflow-hidden rounded-2xl border border-line bg-surface lg:grid-cols-[1fr_1.1fr]">
        <aside className="viewport relative hidden flex-col justify-between p-9 text-[#dbe5f0] lg:flex" aria-hidden>
          <div className="flex items-center gap-3">
            <span className="text-hud"><OwlLogo size={40} /></span>
            <div>
              <p className="text-xl font-semibold tracking-tight text-white">Owlnyx</p>
              <p className="text-sm text-[#9baabe]">Adaptive Gesture Access</p>
            </div>
          </div>
          <div>
            <p className="text-2xl font-semibold leading-snug tracking-tight text-white">Hand gestures, recognized live on your own computer.</p>
            <ul className="mt-6 space-y-3 text-sm text-[#b7c4d4]">
              {POINTS.map(({ icon: Icon, text }) => (
                <li key={text} className="flex gap-3"><Icon size={18} className="mt-0.5 shrink-0 text-hud" />{text}</li>
              ))}
            </ul>
          </div>
        </aside>

        <section className="p-7 sm:p-10" aria-labelledby="auth-title">
          <div className="mb-7 flex items-center gap-3 lg:hidden">
            <span className="text-accent"><OwlLogo size={40} /></span>
            <div>
              <p className="text-xl font-semibold tracking-tight text-ink">Owlnyx</p>
              <p className="text-sm text-muted">Adaptive Gesture Access</p>
            </div>
          </div>
          <h1 id="auth-title" className="text-2xl font-semibold tracking-tight text-ink">
            {registering ? 'Create your account' : 'Welcome back'}
          </h1>
          <p className="mt-1 text-sm text-muted">
            {registering ? 'Your gestures and settings stay in your account, on this computer.' : 'Sign in to continue to your gesture workspace.'}
          </p>
          {(offline || backendError) && (
            <p className="mt-5 rounded-lg border border-warning/30 bg-warning/10 p-3 text-sm text-ink" role="status">
              {backendError ?? 'The Owlnyx backend isn’t answering.'} Start it from the project folder with{' '}
              <code className="whitespace-nowrap rounded bg-surface px-1 text-xs">python -m uvicorn backend.app:app --port 8000</code>.
            </p>
          )}
          {error && <p className="mt-5 rounded-lg border border-danger/30 bg-danger/10 p-3 text-sm text-ink" role="alert">{error}</p>}
          <form className="mt-6 space-y-4" onSubmit={submit}>
            {registering && (
              <label className="block text-sm font-medium text-ink">
                Name
                <input autoComplete="name" className="input mt-1.5" maxLength={64} minLength={1} onChange={(event) => setName(event.target.value)} required value={name} />
              </label>
            )}
            <label className="block text-sm font-medium text-ink">
              Email
              <input autoComplete="email" className="input mt-1.5" onChange={(event) => setEmail(event.target.value)} required type="email" value={email} />
            </label>
            <div>
              <PasswordField
                label="Password"
                value={password}
                onChange={setPassword}
                autoComplete={registering ? 'new-password' : 'current-password'}
                minLength={registering ? 12 : 1}
              />
              {registering && <PasswordStrength password={password} />}
            </div>
            {registering && (
              <PasswordField label="Confirm password" value={confirmation} onChange={setConfirmation} autoComplete="new-password" minLength={12} />
            )}
            <button className="btn-primary w-full py-2.5" disabled={submitting} type="submit">
              {submitting ? 'Please wait…' : registering ? 'Create account' : 'Sign in'}
            </button>
          </form>
          <p className="mt-6 text-center text-sm text-muted">
            {registering ? 'Already have an account? ' : 'New to Owlnyx? '}
            <Link className="font-medium text-accent hover:underline" to={registering ? '/login' : '/signup'}>
              {registering ? 'Sign in' : 'Create an account'}
            </Link>
          </p>
        </section>
      </div>
    </main>
  );
}
