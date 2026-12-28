// @vitest-environment node
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({ peekDjangoAccessToken: vi.fn() }));
vi.mock('@/lib/auth/session-token', () => mocks);
// Next.js needs this for its own request handling, not the route.
vi.mock('@/auth', () => ({ auth: vi.fn(() => vi.fn()), isAuthConfigured: vi.fn() }));

import { POST } from '@/app/api/uploads/images/[id]/route';
import { resetRuntimeConfigForTests } from '@/lib/env';
import { config } from '@/proxy';

const ID = '9aaa7b59-eb8f-47b5-a986-fd3a5fddee33';
const fetchMock = vi.fn();

function send(content: BlobPart = 'png', id = ID) {
    const body = new FormData();
    body.append('file', new File([content], 'a.png', { type: 'image/png' }));

    return POST(new Request(`http://localhost/api/uploads/images/${id}`, { method: 'POST', body }), { params: Promise.resolve({ id }) });
}

beforeEach(() => {
    vi.stubEnv('API_URL', 'http://api.test/api/v1');
    vi.stubEnv('FRONTEND_PORT', '3030');
    vi.stubEnv('SITE_URL', 'http://localhost:3030');
    vi.stubGlobal('fetch', fetchMock);
    fetchMock.mockReset().mockResolvedValue(new Response(null, { status: 204 }));
    mocks.peekDjangoAccessToken.mockReset().mockResolvedValue('access');
    resetRuntimeConfigForTests();
});

afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    resetRuntimeConfigForTests();
});

it('passes a whole 10 MB file to Django', async () => {
    const content = new Uint8Array(10_485_760).fill(7);

    expect((await send(content)).status).toBe(204);

    const [url, init] = fetchMock.mock.calls[0]!;
    const file = init.body.get('file') as File;

    expect(url).toBe(`http://api.test/api/v1/images/uploads/${ID}/file/`);
    expect(init.headers.Authorization).toBe('Bearer access');
    expect(file.type).toBe('image/png');
    expect(Buffer.compare(Buffer.from(await file.arrayBuffer()), Buffer.from(content))).toBe(0);
});

it('is not there in production', async () => {
    vi.stubEnv('NODE_ENV', 'production');

    expect((await send()).status).toBe(404);
    expect(fetchMock).not.toHaveBeenCalled();
});

it('needs a session and a real upload ID', async () => {
    expect((await send('png', '..%2Fprofiles')).status).toBe(404);

    mocks.peekDjangoAccessToken.mockResolvedValue(null);
    expect((await send()).status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
});

it('passes on a refusal, and says when Django is away', async () => {
    fetchMock.mockResolvedValueOnce(Response.json({ detail: 'secret' }, { status: 400 }));
    const refused = await send();
    expect([refused.status, await refused.text()]).toEqual([400, '']);

    fetchMock.mockRejectedValueOnce(new Error('offline'));
    expect((await send()).status).toBe(502);
});

it('is not behind the proxy, which would cut off a large file', () => {
    const matches = (path: string) => new RegExp(`^${config.matcher[0]}$`).test(path);

    expect(matches(`/api/uploads/images/${ID}`)).toBe(false);
    expect(matches('/account/profile')).toBe(true);
});
