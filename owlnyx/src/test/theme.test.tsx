import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderApp } from './mocks';

vi.mock('@/services/api', async () => (await import('./mocks')).apiModule());
vi.mock('@/context/RecognitionContext', async () => (await import('./mocks')).recognitionModule());

afterEach(() => { document.documentElement.removeAttribute('data-theme'); localStorage.clear(); });

describe('theme', () => {
  it('switches between light and dark and remembers the choice', async () => {
    await renderApp('/dashboard');
    expect(await screen.findByRole('heading', { level: 1, name: /sam/i })).toBeInTheDocument();
    expect(document.documentElement.dataset.theme).toBe('light');
    await userEvent.click(screen.getByRole('button', { name: /switch to dark mode/i }));
    expect(document.documentElement.dataset.theme).toBe('dark');
    expect(localStorage.getItem('owlnyx-theme')).toBe('dark');
    await userEvent.click(screen.getByRole('button', { name: /switch to light mode/i }));
    expect(document.documentElement.dataset.theme).toBe('light');
  });
});
