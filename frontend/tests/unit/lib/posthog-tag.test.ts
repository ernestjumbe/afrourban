import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { afterEach, describe, expect, it, vi } from 'vitest';

/* The tag that is pasted into Google Tag Manager: it is not part of the site's code, so nothing else checks it. */
const html = readFileSync(resolve(process.cwd(), '../docs/features/google-tag-manager/posthog-tag.html'), 'utf8');
const code = html.replace(/^<script>|<\/script>\s*$/g, '');

type Visit = { event: string; properties: Record<string, unknown>; $set?: unknown; $set_once?: unknown };
type Options = Record<string, unknown> & { before_send: (event: Visit | null) => Visit | null };

const init = vi.fn<(token: string, options: Options) => void>();
const library = () => document.querySelector<HTMLScriptElement>('script[src*="posthog"]');

function run(token: string) {
    new Function(code.replace(/var TOKEN = '[^']*'/, `var TOKEN = '${token}'`))();
}

function start(): Options {
    run('phc_test');
    vi.stubGlobal('posthog', { init });
    library()?.dispatchEvent(new Event('load'));

    return init.mock.calls[0]![1];
}

describe('the PostHog tag for Google Tag Manager', () => {
    afterEach(() => {
        library()?.remove();
        vi.unstubAllGlobals();
        vi.clearAllMocks();
    });

    it('has nothing that Tag Manager reads as a variable', () => {
        expect(html).not.toContain('{{');
    });

    it('holds a public project token, never a personal API key', () => {
        expect(html).toMatch(/var TOKEN = 'phc_\w+';/);
        expect(html).not.toContain('phx_');
    });

    it('loads nothing until the project token is filled in', () => {
        run('PASTE_THE_PROJECT_TOKEN_HERE');

        expect(library()).toBeNull();
    });

    it('loads one fixed version from the EU, checked by the browser', () => {
        start();

        expect(library()?.src).toMatch(/^https:\/\/eu-assets\.i\.posthog\.com\/static\/\d+\.\d+\.\d+\/array\.js$/);
        expect(library()?.integrity).toMatch(/^sha384-.{64}$/);
        expect(library()?.crossOrigin).toBe('anonymous');
        expect(init).toHaveBeenCalledExactlyOnceWith('phc_test', expect.objectContaining({ api_host: 'https://eu.i.posthog.com' }));
    });

    it('counts visits, without profiles, cookies, clicks or replays', () => {
        expect(start()).toMatchObject({
            capture_pageview: 'history_change',
            person_profiles: 'never',
            persistence: 'localStorage',
            autocapture: false,
            capture_heatmaps: false,
            capture_exceptions: false,
            disable_session_recording: true,
            disable_surveys: true,
            advanced_disable_flags: true,
            disable_external_dependency_loading: true,
        });
    });

    it('sends nothing once someone switched analytics off, not even that they left the page', () => {
        const { before_send } = start();

        localStorage.setItem('stcm.consent.analytics', 'false');
        expect(before_send({ event: '$pageleave', properties: {} })).toBeNull();
        localStorage.clear();
    });

    it('keeps out who someone is and what they looked for', () => {
        const sent = start().before_send({
            event: '$pageview',
            properties: {
                title: 'Ama Mensah | AfroUrban',
                ph_keyword: 'secret',
                $current_url: 'https://afrourban.co/members/ama?tab=games#top',
                $pathname: '/members/ama/followers',
                $referrer: 'https://afrourban.co/search?gclid=<masked>&q=a(secret)',
                $session_entry_url: 'https://afrourban.co/quizzes/games/ABC123',
                $prev_pageview_pathname: '/quizzes/attempts/42',
                $session_entry_pathname: '/quizzes/7',
                $prev_pageview_url: '/account/brand-spaces/9/edit',
                $session_entry_referrer: 'https://afrourban.co/quizzes?q=secret&topic=music',
                utm_source: 'newsletter',
                utm_content: 'ama@example.com',
                $screen_width: 390,
            },
            $set: { name: 'Ama' },
            $set_once: { $initial_current_url: 'https://afrourban.co/members/ama' },
        });

        expect(sent).toEqual({
            event: '$pageview',
            properties: {
                $current_url: 'https://afrourban.co/members/[username]',
                $pathname: '/members/[username]/followers',
                $referrer: 'https://afrourban.co/search',
                $session_entry_url: 'https://afrourban.co/quizzes/games/[code]',
                $prev_pageview_pathname: '/quizzes/attempts/[attemptId]',
                $session_entry_pathname: '/quizzes/7',
                $prev_pageview_url: '/account/brand-spaces/[id]/edit',
                $session_entry_referrer: 'https://afrourban.co/quizzes',
                utm_source: 'newsletter',
                utm_content: '[email]',
                $screen_width: 390,
                environment: 'development',
            },
        });
    });
});
