import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderApp } from './mocks';

vi.mock('@/services/api', async () => (await import('./mocks')).apiModule());
vi.mock('@/context/RecognitionContext', async () => (await import('./mocks')).recognitionModule());

describe('routing', () => {
  it('redirects / to the authenticated dashboard', async () => {
    await renderApp('/');
    expect(await screen.findByRole('heading', { level: 1, name: /sam/i })).toBeInTheDocument();
  });

  it('navigates via the sidebar', async () => {
    await renderApp('/dashboard');
    await userEvent.click(await screen.findByRole('link', { name: 'About' }));
    expect(screen.getByRole('heading', { level: 1, name: 'About' })).toBeInTheDocument();
  });

  it('shows Python-owned camera controls without opening a browser camera', async () => {
    await renderApp('/dashboard');
    expect(await screen.findByRole('button', { name: /start camera/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /use demo camera/i })).toBeInTheDocument();
    expect(screen.getByText('Camera is off')).toBeInTheDocument();
    expect(screen.queryByRole('video')).not.toBeInTheDocument();
  });

  it('opens the command menu with Ctrl+K and jumps to a page', async () => {
    await renderApp('/dashboard');
    await screen.findByRole('heading', { level: 1, name: /sam/i });
    await userEvent.keyboard('{Control>}k{/Control}');
    const search = await screen.findByRole('textbox', { name: 'Search commands' });
    await userEvent.type(search, 'perf');
    expect(screen.getAllByRole('option')).toHaveLength(1);
    await userEvent.keyboard('{Enter}');
    expect(await screen.findByRole('heading', { level: 1, name: 'Performance' }, { timeout: 8000 })).toBeInTheDocument();
    expect(screen.queryByRole('dialog', { name: 'Command menu' })).not.toBeInTheDocument();
  });
});
