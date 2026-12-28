import { afterEach, beforeEach, expect, it, vi } from 'vitest';

import { sendImage } from '@/lib/images/send';

/** Stands in for the browser's request. The test says what happens to it. */
class FakeRequest extends EventTarget {
    static last: FakeRequest;
    upload = new EventTarget();
    status = 0;
    withCredentials = false;
    open = vi.fn();
    send = vi.fn();
    setRequestHeader = vi.fn();
    abort = vi.fn(() => this.end(0));

    constructor() {
        super();
        FakeRequest.last = this;
    }

    progress(loaded: number, total: number) {
        this.upload.dispatchEvent(new ProgressEvent('progress', { lengthComputable: true, loaded, total }));
    }

    end(status: number) {
        this.status = status;
        this.dispatchEvent(new Event('loadend'));
    }
}

const file = new File(['png'], 'a.png', { type: 'image/png' });
const target = { url: 'https://bucket.test/', fields: { key: 'tmp/uploads/1', policy: 'p' } };
const MESSAGE = 'The upload did not finish. Try again.';

beforeEach(() => {
    vi.useFakeTimers();
    vi.stubGlobal('XMLHttpRequest', FakeRequest);
});

afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
});

it('sends the signed fields, then the file, without cookies or headers of its own', async () => {
    const onProgress = vi.fn();
    const sent = sendImage(file, target, onProgress);
    const request = FakeRequest.last;
    const body = request.send.mock.calls[0]![0] as FormData;

    expect(request.open).toHaveBeenCalledWith('POST', 'https://bucket.test/');
    expect([...body.keys()]).toEqual(['key', 'policy', 'file']);
    expect(body.get('file')).toBeInstanceOf(File);
    expect(request.withCredentials).toBe(false);
    expect(request.setRequestHeader).not.toHaveBeenCalled();

    request.progress(4, 10);
    request.progress(10, 10);
    request.end(204);

    await expect(sent).resolves.toBeUndefined();
    expect(onProgress.mock.calls).toEqual([[40], [100]]);
});

it.each([400, 403, 404, 500, 0])('fails with one message for status %i', async (status) => {
    const sent = sendImage(file, target, vi.fn());
    FakeRequest.last.end(status);

    await expect(sent).rejects.toThrow(MESSAGE);
});

it('gives up after 2 minutes without progress, not after 2 minutes in all', async () => {
    const sent = sendImage(file, target, vi.fn());
    const request = FakeRequest.last;
    const refused = expect(sent).rejects.toThrow(MESSAGE);

    vi.advanceTimersByTime(119_000);
    request.progress(1, 10);
    vi.advanceTimersByTime(119_000);
    expect(request.abort).not.toHaveBeenCalled();

    vi.advanceTimersByTime(1_000);
    expect(request.abort).toHaveBeenCalledOnce();
    await refused;
});
