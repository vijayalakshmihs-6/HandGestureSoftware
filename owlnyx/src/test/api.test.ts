import { ApiError, api } from '@/services/api';

afterEach(() => {
  vi.unstubAllGlobals();
});

function json(body: unknown, status = 200, headers: Record<string, string> = {}) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json', ...headers } });
}

describe('backend API client', () => {
  it('sends authenticated registration requests and maps the returned user', async () => {
    const fetchMock = vi.fn().mockResolvedValue(json(
      { user: { id: 'user-1', email: 'person@example.test', name: 'Person', created_at: '2026-02-01T00:00:00Z' } },
      201,
    ));
    vi.stubGlobal('fetch', fetchMock);

    const user = await api.register('Person', 'person@example.test', 'correct horse battery');

    expect(user).toEqual({ id: 'user-1', email: 'person@example.test', name: 'Person', createdAt: '2026-02-01T00:00:00Z' });
    expect(fetchMock).toHaveBeenCalledWith(
      'http://localhost:8000/api/auth/register',
      expect.objectContaining({ credentials: 'include', method: 'POST' }),
    );
    expect(JSON.parse(fetchMock.mock.calls[0][1].body as string)).toEqual({
      name: 'Person',
      email: 'person@example.test',
      password: 'correct horse battery',
    });
  });

  it('surfaces backend validation errors', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json({ detail: 'At least 20 landmark samples are required.' }, 422)));
    await expect(api.enrollGesture('profile-1', 'Pose', [])).rejects.toMatchObject({
      name: 'ApiError',
      message: 'At least 20 landmark samples are required.',
      status: 422,
    } satisfies Partial<ApiError>);
  });

  it('reports the first of several field errors in plain words', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json(
      { detail: [{ loc: ['body', 'password'], msg: 'String should have at least 12 characters' }] },
      422,
    )));
    await expect(api.login('a@b.test', 'x')).rejects.toThrow('String should have at least 12 characters');
  });

  it('explains when the backend cannot be reached', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));
    await expect(api.health()).rejects.toMatchObject({ status: 0, message: expect.stringContaining('Check that it is running') });
  });

  it('sends the camera source only when one is chosen', async () => {
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(json({ state: 'starting' })));
    vi.stubGlobal('fetch', fetchMock);
    await api.startRecognition('demo');
    await api.startRecognition();
    expect(JSON.parse(fetchMock.mock.calls[0][1].body as string)).toEqual({ source: 'demo' });
    expect(fetchMock.mock.calls[1][1].body).toBeUndefined();
  });

  it('downloads exports with the name the backend gives them', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json({ format: 'owlnyx-profile' }, 200, {
      'Content-Disposition': 'attachment; filename="owlnyx-work.json"',
    })));
    const file = await api.exportProfile('profile-1');
    expect(file.filename).toBe('owlnyx-work.json');
    expect(JSON.parse(await file.blob.text())).toEqual({ format: 'owlnyx-profile' });
  });

  it('asks for statistics in the viewer’s time zone', async () => {
    const fetchMock = vi.fn().mockResolvedValue(json({}));
    vi.stubGlobal('fetch', fetchMock);
    await api.statsSummary(14);
    expect(fetchMock.mock.calls[0][0]).toContain(`utc_offset_minutes=${-new Date().getTimezoneOffset()}`);
  });
});
