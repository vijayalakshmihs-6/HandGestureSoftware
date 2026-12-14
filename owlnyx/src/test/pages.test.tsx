import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { api } from '@/services/api';
import { MockApiError, PROFILE, renderApp } from './mocks';

vi.mock('@/services/api', async () => (await import('./mocks')).apiModule());
vi.mock('@/context/RecognitionContext', async () => (await import('./mocks')).recognitionModule());

beforeEach(() => vi.clearAllMocks());

describe('gestures page', () => {
  it('lists the profile’s gestures and filters them', async () => {
    await renderApp('/gestures');
    expect(await screen.findByRole('heading', { name: 'Fist' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Wave' })).toBeInTheDocument();
    expect(screen.getByText('Desktop app: Play / pause')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('tab', { name: /yours/i }));
    expect(screen.queryByRole('heading', { name: 'Fist' })).not.toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Wave' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('tab', { name: /all/i }));
    await userEvent.type(screen.getByRole('textbox', { name: 'Search gestures' }), 'peace');
    expect(screen.getAllByRole('heading', { level: 3 })).toHaveLength(1);
  });

  it('turns a built-in gesture on', async () => {
    await renderApp('/gestures');
    await userEvent.click(await screen.findByRole('switch', { name: 'Peace sign on' }));
    expect(api.updateGesture).toHaveBeenCalledWith(PROFILE.id, 'PEACE', { enabled: true });
    expect(await screen.findByText('Peace sign is on.')).toBeInTheDocument();
  });

  it('only lets your own gestures be renamed or deleted', async () => {
    await renderApp('/gestures');
    await screen.findByRole('heading', { name: 'Wave' });
    expect(screen.queryByRole('button', { name: 'Delete Fist' })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Delete Wave' }));
    const dialog = screen.getByRole('dialog', { name: /delete “wave”/i });
    expect(within(dialog).getByText(/can’t be undone/)).toBeInTheDocument();
  });
});

describe('mappings page', () => {
  it('opens the editor for a gesture from the address and saves a website', async () => {
    await renderApp('/mappings?gesture=FIST');
    const dialog = await screen.findByRole('dialog', { name: 'What should Fist do?' });
    await userEvent.click(within(dialog).getByText('Open a website'));
    await userEvent.type(within(dialog).getByLabelText('Web address'), 'https://example.test');
    await userEvent.click(within(dialog).getByRole('button', { name: 'Save action' }));
    expect(api.saveMapping).toHaveBeenCalledWith(PROFILE.id, 'FIST', {
      action_type: 'open_url', action_config: { url: 'https://example.test' }, enabled: true,
    });
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  });

  it('keeps the editor open with the backend’s reason when saving fails', async () => {
    vi.mocked(api.saveMapping).mockRejectedValueOnce(new MockApiError("Unknown key 'banana'. Example: ctrl+shift+s", 422));
    await renderApp('/mappings?gesture=FIST');
    const dialog = await screen.findByRole('dialog');
    await userEvent.click(within(dialog).getByText('Press a shortcut'));
    await userEvent.type(within(dialog).getByLabelText('Shortcut'), 'ctrl+banana');
    await userEvent.click(within(dialog).getByRole('button', { name: 'Save action' }));
    expect(await within(dialog).findByRole('alert')).toHaveTextContent("Unknown key 'banana'");
  });

  it('records a shortcut by pressing it', async () => {
    await renderApp('/mappings?gesture=FIST');
    const dialog = await screen.findByRole('dialog');
    await userEvent.click(within(dialog).getByText('Press a shortcut'));
    await userEvent.click(within(dialog).getByRole('button', { name: 'Record' }));
    await userEvent.keyboard('{Control>}{Shift>}z{/Shift}{/Control}');
    expect(within(dialog).getByLabelText('Shortcut')).toHaveValue('ctrl+shift+z');
  });
});

describe('dashboard', () => {
  it('shows this week’s numbers and an empty activity feed', async () => {
    await renderApp('/dashboard');
    expect(await screen.findByText('Sessions this week')).toBeInTheDocument();
    expect(await screen.findByText('30 min')).toBeInTheDocument();
    expect(screen.getByText('No gestures yet')).toBeInTheDocument();
    expect(screen.getByText('Nothing yet')).toBeInTheDocument();
  });

  it('warns when the hand model is missing', async () => {
    vi.mocked(api.health).mockResolvedValueOnce({ status: 'ok', model_available: false });
    await renderApp('/dashboard');
    expect(await screen.findByText(/hand model isn’t installed/)).toBeInTheDocument();
  });
});
