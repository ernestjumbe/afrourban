// @vitest-environment node
import { describe, expect, it } from 'vitest';

import { GET } from '@/app/api/live/route';

describe('GET /api/live', () => {
    it('answers ok without touching config or the backend', async () => {
        const response = GET();

        expect(response.status).toBe(200);
        expect(response.headers.get('Cache-Control')).toBe('no-store');
        expect(await response.json()).toEqual({ status: 'ok' });
    });
});
