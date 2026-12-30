import { StrictMode } from 'react';
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

/* With Silktide's real script, so that an update that breaks the banner fails here. */

vi.mock('next/navigation', () => ({ usePathname: () => '/' }));
const { useSession } = vi.hoisted(() => ({ useSession: vi.fn() }));

vi.mock('next-auth/react', () => ({ useSession, signOut: vi.fn() }));

const VISITOR = { data: null, status: 'unauthenticated' };
const member = (isAdult?: boolean, mayChooseAnalytics = isAdult) => ({
    data: { user: { username: 'ama', isAdult, mayChooseAnalytics } },
    status: 'authenticated',
});
const TEENAGER = member(false, true);
const UNDER_15 = member(false, false);

const LOADED = ['https://www.googletagmanager.com/gtm.js?id=GTM-TEST123'];
const scripts = () => [...document.querySelectorAll<HTMLScriptElement>('script[src*="googletagmanager"]')].map(({ src }) => src);
const banner = () => screen.queryByRole('dialog', { name: 'Cookies' });
const commands = () =>
    (window.dataLayer ?? []).map((entry) => (Object.prototype.toString.call(entry) === '[object Arguments]' ? [...(entry as IArguments)] : entry));

function leave() {
    cleanup();
    document.querySelectorAll('script, #stcm-wrapper').forEach((element) => element.remove());
    delete window.dataLayer;
    delete window.gtag;
    delete window.silktideConsentManager;
}

/** A full page load: fresh modules at this address. Stored choices stay. */
async function open(address: string, { id = 'GTM-TEST123', referrer = '', session = VISITOR as object } = {}) {
    leave();
    useSession.mockReturnValue(session);
    vi.resetModules();
    vi.stubEnv('NEXT_PUBLIC_GTM_ID', id);
    vi.spyOn(document, 'referrer', 'get').mockReturnValue(referrer);
    window.history.replaceState(null, '', address);

    const { TagManager } = await import('@/components/tag-manager');
    const { PageShell } = await import('@/components/page-shell');

    const page = (
        <>
            <PageShell>content</PageShell>
            <TagManager key="tags" />
        </>
    );
    const { rerender } = render(page, { wrapper: StrictMode });

    if (id && (session as { status: string }).status !== 'loading') {
        await waitFor(() => expect(document.getElementById('stcm-wrapper')).not.toBeNull());
    }

    /** Someone logs in or out in another tab, or the session arrives. */
    return async (next: object) => {
        useSession.mockReturnValue(next);
        await act(async () => rerender(<div>{page}</div>));
    };
}

const choose = (name: string) => userEvent.click(within(banner()!).getByRole('button', { name }));

beforeEach(() => {
    vi.stubGlobal(
        'ResizeObserver',
        class {
            observe() {}
            disconnect() {}
        },
    );
});

afterEach(() => {
    leave();
    localStorage.clear();
    window.history.replaceState(null, '', '/');
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
});

describe('cookie banner and Tag Manager', () => {
    it('asks first and loads nothing from Google', async () => {
        await open('/quizzes?page=2');

        expect(document.querySelectorAll('#stcm-wrapper')).toHaveLength(1);
        expect(banner()).not.toBeNull();
        expect(scripts()).toEqual([]);
        expect(commands()).toEqual([
            [
                'consent',
                'default',
                { ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied', analytics_storage: 'denied' },
            ],
        ]);
    });

    it('does not take the focus, or typing a space would accept', async () => {
        await open('/login');

        const accept = within(banner()!).getByRole('button', { name: 'Accept all' });

        expect(accept).not.toHaveFocus();
        expect(accept).toBeEnabled();
    });

    it('loads the container after "Accept all", once consent mode knows, and again on the next visit', async () => {
        await open('/');
        await choose('Accept all');

        await waitFor(() => expect(scripts()).toEqual(LOADED));
        expect(banner()).toBeNull();

        const said = commands();
        const update = said.findIndex((entry) => Array.isArray(entry) && entry[1] === 'update');

        expect(said[update]).toEqual(['consent', 'update', { analytics_storage: 'granted', ad_storage: 'granted', ad_user_data: 'granted', ad_personalization: 'granted' }]);
        expect(said.findIndex((entry) => !Array.isArray(entry) && (entry as { event: string }).event === 'gtm.js')).toBeGreaterThan(update);

        await open('/quizzes');
        await waitFor(() => expect(scripts()).toEqual(LOADED));
        expect(banner()).toBeNull();
    });

    it('loads nothing after "Reject all", and does not ask again', async () => {
        await open('/');
        await choose('Reject all');
        await open('/quizzes');

        expect(banner()).toBeNull();
        expect(scripts()).toEqual([]);
        expect(commands()).toContainEqual(['consent', 'update', { analytics_storage: 'denied', ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied' }]);
    });

    it('opens the settings from the footer, with both switches off and every control named', async () => {
        await open('/');
        await userEvent.click(within(document.querySelector<HTMLElement>('.site-footer')!).getByRole('button', { name: 'Cookie settings' }));

        const settings = within(document.getElementById('stcm-modal')!);

        expect(settings.getByRole('checkbox', { name: 'Analytics' })).not.toBeChecked();
        expect(settings.getByRole('checkbox', { name: 'Marketing' })).not.toBeChecked();
        expect(settings.getByRole('checkbox', { name: 'Essential' })).toBeDisabled();
        expect(settings.getByRole('button', { name: 'Close cookie settings' })).toHaveFocus();

        await userEvent.click(settings.getByRole('checkbox', { name: 'Analytics' }));
        await userEvent.click(settings.getByRole('button', { name: 'Save settings' }));
        await waitFor(() => expect(scripts()).toEqual(LOADED));
    });

    it.each([
        ['Analytics', { analytics_storage: 'granted', ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied' }],
        ['Marketing', { analytics_storage: 'denied', ad_storage: 'granted', ad_user_data: 'granted', ad_personalization: 'granted' }],
    ])('allows only %s when only that is switched on, now and on the next visit', async (name, consent) => {
        await open('/');
        await choose('Cookie settings');

        const settings = within(document.getElementById('stcm-modal')!);

        await userEvent.click(settings.getByRole('checkbox', { name }));
        await userEvent.click(settings.getByRole('button', { name: 'Save settings' }));
        await waitFor(() => expect(scripts()).toEqual(LOADED));
        expect(commands()).toContainEqual(['consent', 'update', consent]);

        await open('/quizzes');
        await waitFor(() => expect(scripts()).toEqual(LOADED));
        expect(commands()).toContainEqual(['consent', 'update', consent]);
    });

    it('never offers marketing to a member under 18', async () => {
        await open('/', { session: TEENAGER });

        expect(banner()).not.toHaveTextContent('ads');
        expect(screen.queryByRole('checkbox', { name: 'Marketing' })).toBeNull();
        expect(document.getElementById('stcm-modal')).toHaveTextContent('off for members under 18');

        await choose('Accept all');
        await waitFor(() => expect(scripts()).toEqual(LOADED));
        expect(commands()).toContainEqual(['consent', 'update', { analytics_storage: 'granted' }]);
        expect(JSON.stringify(commands())).not.toMatch(/"ad_\w+":"granted"/);
    });

    it('switches marketing off that was accepted before logging in, also after logging out', async () => {
        await open('/');
        await choose('Accept all');
        expect(localStorage.getItem('stcm.consent.marketing')).toBe('true');

        await open('/', { session: TEENAGER });
        await waitFor(() => expect(scripts()).toEqual(LOADED));
        expect(JSON.stringify(commands())).not.toMatch(/"ad_\w+":"granted"/);

        await open('/');
        await waitFor(() => expect(scripts()).toEqual(LOADED));
        expect(JSON.stringify(commands())).not.toMatch(/"ad_\w+":"granted"/);
    });

    it('offers marketing to an adult member', async () => {
        await open('/', { session: member(true) });

        expect(screen.getByRole('checkbox', { name: 'Marketing' })).toBeInTheDocument();
    });

    it('starts nothing until it knows who this is', async () => {
        localStorage.setItem('stcm.hasConsented', '1');
        localStorage.setItem('stcm.consent.marketing', 'true');

        const change = await open('/', { session: { data: undefined, status: 'loading' } });

        await new Promise((resolve) => setTimeout(resolve, 50));
        expect(document.getElementById('stcm-wrapper')).toBeNull();
        expect(scripts()).toEqual([]);

        await change(TEENAGER);
        await waitFor(() => expect(document.getElementById('stcm-wrapper')).not.toBeNull());
        expect(scripts()).toEqual([]);
        expect(localStorage.getItem('stcm.consent.marketing')).toBeNull();
    });

    it('takes marketing away when a member under 18 logs in in another tab', async () => {
        const change = await open('/');

        await change(TEENAGER);
        await waitFor(() => expect(screen.queryByRole('checkbox', { name: 'Marketing' })).toBeNull());
        expect(document.querySelectorAll('#stcm-wrapper')).toHaveLength(1);
    });

    it.each([
        ['under 15', UNDER_15],
        ['whose session is from before the check', member(undefined)],
    ])('asks a member %s nothing, and says why in the settings', async (_who, session) => {
        await open('/', { session });

        expect(banner()).toBeNull();

        await userEvent.click(within(document.querySelector<HTMLElement>('.site-footer')!).getByRole('button', { name: 'Cookie settings' }));

        const settings = within(document.getElementById('stcm-modal')!);

        expect(document.getElementById('stcm-modal')).toHaveTextContent('off for members under 15');
        expect(settings.getAllByRole('checkbox')).toEqual([settings.getByRole('checkbox', { name: 'Essential' })]);
        expect(settings.queryByRole('button', { name: 'Save settings' })).toBeNull();
        expect(settings.queryByRole('button', { name: 'Reject all' })).toBeNull();

        await userEvent.click(settings.getByRole('button', { name: 'Close cookie settings' }));
        expect(scripts()).toEqual([]);

        // The next person in this browser is still asked.
        await open('/');
        expect(banner()).not.toBeNull();
    });

    it('switches analytics off that was accepted before a member under 15 logged in, also after logging out', async () => {
        await open('/');
        await choose('Accept all');
        await waitFor(() => expect(scripts()).toEqual(LOADED));

        await open('/', { session: UNDER_15 });
        await new Promise((resolve) => setTimeout(resolve, 50));
        expect(scripts()).toEqual([]);
        // Our tags read this before they send anything.
        expect(localStorage.getItem('stcm.consent.analytics')).toBe('false');

        await open('/');
        await new Promise((resolve) => setTimeout(resolve, 50));
        expect(scripts()).toEqual([]);
    });

    it('takes the banner away when a member under 15 logs in in another tab', async () => {
        const change = await open('/');

        await change(UNDER_15);
        await waitFor(() => expect(banner()).toBeNull());
        expect(document.querySelectorAll('#stcm-wrapper')).toHaveLength(1);
    });

    it('shows no banner and no settings without a container ID', async () => {
        await open('/', { id: '' });

        expect(document.getElementById('stcm-wrapper')).toBeNull();
        expect(screen.queryByRole('button', { name: 'Cookie settings' })).toBeNull();
        expect(window.dataLayer).toBeUndefined();
    });

    it.each([
        ['/password-reset/confirm?token=secret', ''],
        ['/account-deletion/cancel?token=secret', ''],
        ['/registration/email-verification?token=secret', ''],
        ['/legal/accept?callbackUrl=%2Faccount-deletion%2Fcancel%3Ftoken%3Dsecret', ''],
        ['/login', 'http://localhost/account-deletion/cancel?token=secret'],
    ])('stays off at %s (from "%s"), also after "Accept all" on the next page', async (address, referrer) => {
        await open(address, { referrer });
        // A link inside the site: same modules, new address.
        window.history.pushState(null, '', '/login');
        await choose('Accept all');

        expect(localStorage.getItem('stcm.consent.analytics')).toBe('true');
        expect(scripts()).toEqual([]);
    });

    it('stays off when someone leaves the page with the token before we know who they are', async () => {
        localStorage.setItem('stcm.hasConsented', '1');
        localStorage.setItem('stcm.consent.analytics', 'true');

        const change = await open('/password-reset/confirm?token=secret', { session: { data: undefined, status: 'loading' } });

        window.history.pushState(null, '', '/login');
        await change(VISITOR);
        await waitFor(() => expect(document.getElementById('stcm-wrapper')).not.toBeNull());
        await new Promise((resolve) => setTimeout(resolve, 50));
        expect(scripts()).toEqual([]);
    });

    it.each(['G-ABC123', "GTM-1');alert(1)"])('refuses %s as a container ID', async (id) => {
        await expect(open('/', { id })).rejects.toThrow('NEXT_PUBLIC_GTM_ID');
    });
});
