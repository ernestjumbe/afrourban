import { expect, it, vi } from 'vitest';

import { markReadAction } from '@/app/notifications/actions';
import { djangoSend } from '@/lib/api/django-client';

vi.mock('@/lib/api/django-client', () => ({ djangoSend: vi.fn() }));

it('marks up to a notification, and refuses anything that is not an ID', async () => {
    vi.mocked(djangoSend).mockResolvedValue({ ok: true, status: 204, data: null });

    expect(await markReadAction(9)).toEqual({ ok: true });
    expect(djangoSend).toHaveBeenCalledExactlyOnceWith('POST', '/notifications/read/', { up_to_id: 9 });
    expect(await markReadAction('9; drop' as never)).toEqual({ ok: false });
    expect(djangoSend).toHaveBeenCalledTimes(1);
});
