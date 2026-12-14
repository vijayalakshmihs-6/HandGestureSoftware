import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { api } from '@/services/api';
import { destinationAfterSignIn } from '@/pages/Auth';
import { MockApiError, renderApp } from './mocks';

vi.mock('@/services/api', async () => (await import('./mocks')).apiModule());
vi.mock('@/context/RecognitionContext', async () => (await import('./mocks')).recognitionModule());

describe('authentication screens', () => {
  beforeEach(() => {
    vi.mocked(api.me).mockRejectedValue(new MockApiError('Sign in to continue.', 401));
  });

  it('protects the dashboard and redirects signed-out users to login', async () => {
    await renderApp('/dashboard');
    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument();
    expect(screen.getByLabelText('Email')).toBeInTheDocument();
  });

  it('validates matching passwords before account creation', async () => {
    await renderApp('/signup');
    await screen.findByRole('heading', { name: 'Create your account' });
    await userEvent.type(screen.getByLabelText('Name'), 'Person');
    await userEvent.type(screen.getByLabelText('Email'), 'person@example.test');
    await userEvent.type(screen.getByLabelText('Password'), 'correct horse battery');
    await userEvent.type(screen.getByLabelText('Confirm password'), 'different password');
    await userEvent.click(screen.getByRole('button', { name: 'Create account' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Passwords do not match.');
    expect(api.register).not.toHaveBeenCalled();
  });

  it('shows how strong a new password is and can reveal it', async () => {
    await renderApp('/signup');
    const password = await screen.findByLabelText('Password');
    await userEvent.type(password, 'short');
    expect(screen.getByText(/at least 12 characters/i)).toBeInTheDocument();
    await userEvent.type(password, ' but now Much longer 42');
    expect(screen.getByText(/password strength: strong/i)).toBeInTheDocument();
    expect(password).toHaveAttribute('type', 'password');
    await userEvent.click(screen.getByRole('button', { name: 'Show password' }));
    expect(password).toHaveAttribute('type', 'text');
  });

  it('says when the backend is not running', async () => {
    vi.mocked(api.health).mockRejectedValue(new MockApiError('offline', 0));
    await renderApp('/login');
    expect(await screen.findByText(/isn’t answering/)).toBeInTheDocument();
  });

  it('signs in with the entered credentials and returns to the private page that was asked for', async () => {
    await renderApp('/mappings');
    await screen.findByRole('heading', { name: 'Welcome back' });
    await userEvent.type(screen.getByLabelText('Email'), 'sam@example.test');
    await userEvent.type(screen.getByLabelText('Password'), 'correct horse battery');
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByRole('heading', { level: 1, name: 'Mappings' })).toBeInTheDocument();
    expect(api.login).toHaveBeenCalledWith('sam@example.test', 'correct horse battery');
  });

  it('shows the backend’s reason when the email or password is wrong, and stays on the login page', async () => {
    vi.mocked(api.login).mockRejectedValueOnce(new MockApiError('Email or password is incorrect.', 401));
    await renderApp('/login');
    await userEvent.type(await screen.findByLabelText('Email'), 'sam@example.test');
    await userEvent.type(screen.getByLabelText('Password'), 'not the password');
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Email or password is incorrect.');
    expect(screen.getByRole('heading', { name: 'Welcome back' })).toBeInTheDocument();
  });

  it('shows the backend’s reason when the email is already registered', async () => {
    vi.mocked(api.register).mockRejectedValueOnce(new MockApiError('An account with this email already exists.', 409));
    await renderApp('/signup');
    await userEvent.type(await screen.findByLabelText('Name'), 'Sam');
    await userEvent.type(screen.getByLabelText('Email'), 'sam@example.test');
    await userEvent.type(screen.getByLabelText('Password'), 'correct horse battery');
    await userEvent.type(screen.getByLabelText('Confirm password'), 'correct horse battery');
    await userEvent.click(screen.getByRole('button', { name: 'Create account' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('An account with this email already exists.');
  });
});

describe('where sign-in leads', () => {
  it('goes back to the page that was asked for', () => {
    expect(destinationAfterSignIn({ from: '/mappings' })).toBe('/mappings');
    expect(destinationAfterSignIn({ from: '/gestures?filter=custom' })).toBe('/gestures?filter=custom');
  });

  it('falls back to the dashboard for anything else', () => {
    expect(destinationAfterSignIn(null)).toBe('/dashboard');
    expect(destinationAfterSignIn({})).toBe('/dashboard');
    expect(destinationAfterSignIn({ from: 42 })).toBe('/dashboard');
  });

  it('never leaves the app or loops back to the sign-in pages', () => {
    expect(destinationAfterSignIn({ from: 'https://evil.example' })).toBe('/dashboard');
    expect(destinationAfterSignIn({ from: '//evil.example' })).toBe('/dashboard');
    expect(destinationAfterSignIn({ from: '/\\evil.example' })).toBe('/dashboard');
    expect(destinationAfterSignIn({ from: '/login' })).toBe('/dashboard');
    expect(destinationAfterSignIn({ from: '/signup?x=1' })).toBe('/dashboard');
  });
});
