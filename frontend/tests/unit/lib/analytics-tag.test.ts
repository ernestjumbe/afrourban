import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

/* The tag that is pasted into Google Tag Manager: it is not part of the site's code, so nothing else checks it. */
const html = readFileSync(resolve(process.cwd(), '../docs/features/google-tag-manager/analytics-tag.html'), 'utf8');
const code = html.replace(/^<script>|<\/script>\s*$/g, '');

const ID = 'G-7DSB0CJF80';
const STOPPED = `ga-disable-${ID}`;

type Settings = Record<string, unknown>;
type Tagged = Window & { analyticsLayer: { push: (command: IArguments) => void }; [STOPPED]?: boolean };

const page = window as unknown as Tagged;
const { pushState, replaceState } = window.history;
const listeners = new AbortController();

let settings: Settings;
let visits: Settings[];

/** What Google's script does with the commands: it keeps the settings, and drops events while the property is stopped. */
function google(command: IArguments) {
    const [name, first, second] = Array.from(command) as [string, unknown, Settings | undefined];

    if (name === 'set') {
        Object.assign(settings, first);
    }

    if (name === 'event') {
        if (!page[STOPPED]) {
            visits.push({ event: first, ...settings, ...second });
        }

        (second?.event_callback as (() => void) | undefined)?.();
    }
}

function start() {
    new Function(code)();

    const waiting = page.analyticsLayer as unknown as IArguments[];

    page.analyticsLayer = { push: google };
    waiting.forEach(google);
    vi.runAllTimers();
}

describe('the Google Analytics tag for Google Tag Manager', () => {
    beforeEach(() => {
        vi.useFakeTimers();
        settings = {};
        visits = [];

        // So that one test's listeners do not hear the next test's page.
        for (const target of [window, document]) {
            const add = target.addEventListener.bind(target);

            vi.spyOn(target, 'addEventListener').mockImplementation(((type: string, listener: EventListener, capture?: boolean) =>
                add(type, listener, { capture, signal: listeners.signal })) as typeof target.addEventListener);
        }
    });

    afterEach(() => {
        document.querySelector('script[src*="gtag/js"]')?.remove();
        Object.assign(window.history, { pushState, replaceState });
        window.history.replaceState({}, '', '/');
        delete page[STOPPED];
        vi.restoreAllMocks();
        vi.useRealTimers();
    });

    it('stays stopped once someone switched analytics off, also while the page loads again', () => {
        start();
        expect(visits).toHaveLength(1);

        localStorage.setItem('stcm.consent.analytics', 'false');
        window.history.pushState({}, '', '/quizzes');
        window.dispatchEvent(new Event('pagehide'));

        expect(visits).toHaveLength(1);
        expect(page[STOPPED]).toBe(true);
        localStorage.clear();
    });

    it('has nothing that Tag Manager reads as a variable', () => {
        expect(html).not.toContain('{{');
    });

    it("loads Google's script for our property, apart from Tag Manager's own list of commands", () => {
        start();

        expect(document.querySelector<HTMLScriptElement>('script[src*="gtag/js"]')?.src).toBe(
            `https://www.googletagmanager.com/gtag/js?id=${ID}&l=analyticsLayer`,
        );
    });

    it('sends the first visit without what someone looked for, and keeps the campaign', () => {
        window.history.replaceState({}, '', '/search?q=secret&utm_source=news+letter&utm_content=ama@example.com&gclid=1#top');
        document.title = 'Ama Mensah | AfroUrban';
        start();

        expect(visits).toEqual([
            {
                event: 'page_view',
                send_to: ID,
                page_location: `${window.location.origin}/search?utm_source=news%20letter&utm_content=%5Bemail%5D`,
                page_referrer: '',
                page_title: '/search',
                allow_google_signals: false,
                allow_ad_personalization_signals: false,
                traffic_type: 'internal',
                debug_mode: true,
            },
        ]);
    });

    it('sends the quizzes page without its filters', () => {
        window.history.replaceState({}, '', '/quizzes?q=secret&topic=music&page=2');
        start();

        expect(visits).toEqual([expect.objectContaining({ page_location: `${window.location.origin}/quizzes`, page_title: '/quizzes' })]);
    });

    it('sends a visit when Next.js changes the page, without usernames and game codes', () => {
        start();
        window.history.pushState({}, '', '/members/ama/followers?tab=games');
        window.history.pushState({}, '', '/quizzes/games/ABC123');
        window.history.replaceState({}, '', '/quizzes/games/ABC123?again=1');

        const { origin } = window.location;

        expect(visits.slice(1)).toMatchObject([
            {
                page_location: `${origin}/members/[username]/followers`,
                page_referrer: `${origin}/`,
                page_title: '/members/[username]/followers',
            },
            {
                page_location: `${origin}/quizzes/games/[code]`,
                page_referrer: `${origin}/members/[username]/followers`,
                page_title: '/quizzes/games/[code]',
            },
        ]);
    });

    it("stops everything that Google's script sends by itself", () => {
        start();
        window.history.pushState({}, '', '/members/ama');

        expect(page[STOPPED]).toBe(true);
    });

    it('lets Analytics send the time spent when someone leaves, and only then', () => {
        start();
        window.dispatchEvent(new Event('pagehide'));

        expect(page[STOPPED]).toBe(false);

        vi.runAllTimers();

        expect(page[STOPPED]).toBe(true);
    });
});
