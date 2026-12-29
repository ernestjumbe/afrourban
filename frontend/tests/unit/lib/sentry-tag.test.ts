import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

/* The tag that is pasted into Google Tag Manager: it is not part of the site's code, so nothing else checks it. */
const html = readFileSync(resolve(process.cwd(), '../docs/features/google-tag-manager/sentry-tag.html'), 'utf8');
const code = html.replace(/^<script>|<\/script>\s*$/g, '');

type Options = {
    environment: string;
    release?: string;
    allowUrls: string[];
    dataCollection: unknown;
    integrations: (defaults: { name: string }[]) => { name: string }[];
    beforeSend: (event: Record<string, unknown>) => Record<string, unknown>;
};

const init = vi.fn<(options: Options) => void>();
const breadcrumbsIntegration = vi.fn(() => ({ name: 'Breadcrumbs' }));
const sdk = () => document.querySelector<HTMLScriptElement>('script[src*="sentry-cdn"]');

function start(): Options {
    new Function(code)();
    vi.stubGlobal('Sentry', { init, breadcrumbsIntegration });
    sdk()?.dispatchEvent(new Event('load'));

    return init.mock.calls[0]![0];
}

describe('the Sentry tag for Google Tag Manager', () => {
    beforeEach(() => {
        document.documentElement.dataset.release = 'v1.2.3';
    });

    afterEach(() => {
        sdk()?.remove();
        delete document.documentElement.dataset.release;
        vi.unstubAllGlobals();
        vi.clearAllMocks();
    });

    it('has nothing that Tag Manager reads as a variable', () => {
        expect(html).not.toContain('{{');
    });

    it('loads one fixed version, checked by the browser', () => {
        start();

        expect(sdk()?.src).toMatch(/^https:\/\/browser\.sentry-cdn\.com\/\d+\.\d+\.\d+\/bundle\.min\.js$/);
        expect(sdk()?.integrity).toMatch(/^sha384-.{64}$/);
        expect(sdk()?.crossOrigin).toBe('anonymous');
    });

    it('reports only errors of our own code, with the release', () => {
        const options = start();

        expect(options).toMatchObject({
            release: 'v1.2.3',
            environment: 'development',
            allowUrls: [window.location.origin],
            dataCollection: { userInfo: false, cookies: false, httpBodies: [] },
        });
        expect(options).not.toHaveProperty('tracesSampleRate');
        expect(
            options.integrations(['GlobalHandlers', 'BrowserSession', 'Breadcrumbs', 'Console'].map((name) => ({ name }))),
        ).toEqual([{ name: 'GlobalHandlers' }, { name: 'Breadcrumbs' }]);
        expect(breadcrumbsIntegration).toHaveBeenCalledWith({ dom: false });
    });

    it('passes on the IDs of the source maps, also of files that load later', () => {
        const page = window as unknown as Record<string, Record<string, string>>;

        page._debugIds = { first: 'id-1' };
        start();
        page._debugIds.later = 'id-2';

        expect(page._sentryDebugIds).toEqual({ first: 'id-1', later: 'id-2' });
        delete page._debugIds;
        delete page._sentryDebugIds;
    });

    it('sends nothing once someone switched analytics off', () => {
        const { beforeSend } = start();

        expect(beforeSend({ message: 'before' })).not.toBeNull();
        localStorage.setItem('stcm.consent.analytics', 'false');
        expect(beforeSend({ message: 'after' })).toBeNull();
        localStorage.clear();
    });

    it('keeps out who someone is and what they looked for', () => {
        const sent = start().beforeSend({
            user: { ip_address: '192.0.2.1' },
            request: {
                url: 'https://afrourban.co/members/ama?tab=games#top',
                headers: { Referer: 'https://afrourban.co/search?q=secret', 'User-Agent': 'Test' },
            },
            transaction: '/quizzes/games/ABC123',
            breadcrumbs: [
                { category: 'fetch', data: { url: '/api/uploads/images/9?name=secret.png' } },
                { category: 'navigation', data: { from: '/search?q=a(secret)', to: '/members/kwame/followers' } },
                { category: 'navigation', data: { from: '/quizzes/attempts/42', to: '/account/hosting/7/edit' } },
                { category: 'navigation', data: { from: '/quizzes?q=secret', to: '/quizzes?q=secret&topic=music&page=2' } },
            ],
            exception: {
                values: [
                    {
                        value: 'No answer for ama@example.com at https://afrourban.co/password-reset/confirm?token=secret',
                        stacktrace: { frames: [{ filename: 'https://afrourban.co/_next/static/chunks/a.js', lineno: 1, colno: 9 }] },
                    },
                ],
            },
        });

        expect(sent).toEqual({
            request: { url: 'https://afrourban.co/members/[username]', headers: { 'User-Agent': 'Test' } },
            transaction: '/quizzes/games/[code]',
            breadcrumbs: [
                { category: 'fetch', data: { url: '/api/uploads/images/9' } },
                { category: 'navigation', data: { from: '/search', to: '/members/[username]/followers' } },
                { category: 'navigation', data: { from: '/quizzes/attempts/[attemptId]', to: '/account/hosting/[id]/edit' } },
                { category: 'navigation', data: { from: '/quizzes', to: '/quizzes' } },
            ],
            exception: {
                values: [
                    {
                        value: 'No answer for [email] at https://afrourban.co/password-reset/confirm',
                        stacktrace: { frames: [{ filename: 'https://afrourban.co/_next/static/chunks/a.js', lineno: 1, colno: 9 }] },
                    },
                ],
            },
        });
    });
});
