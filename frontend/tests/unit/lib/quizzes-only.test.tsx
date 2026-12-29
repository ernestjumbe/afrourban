import type { ReactNode } from 'react';
import { cleanup, render, screen } from '@testing-library/react';
import { NextRequest } from 'next/server';
import { afterAll, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';

/* The site as it launches: events and Brand Spaces are switched off. */

const { auth, djangoGet, readAccessToken } = vi.hoisted(() => ({ auth: vi.fn(), djangoGet: vi.fn(), readAccessToken: vi.fn() }));

vi.mock('@/auth', () => ({ auth, isAuthConfigured: () => true }));
vi.mock('@/lib/api/access-token', () => ({ readAccessToken }));
vi.mock('@/lib/api/django-client', () => ({ djangoGet, djangoPublicGet: vi.fn(async () => ({ ok: false, status: 404 })) }));
vi.mock('@/app/quizzes/actions', () => ({ checkDailyAnswerAction: vi.fn(), bookmarkQuizAction: vi.fn(), removeQuizBookmarkAction: vi.fn() }));
vi.mock('@/app/members/actions', () => ({ followAction: vi.fn(), unfollowAction: vi.fn() }));
vi.mock('next/navigation', () => ({ usePathname: () => '/', useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock('next/form', () => ({ default: (props: React.FormHTMLAttributes<HTMLFormElement>) => <form {...props} /> }));

const CLOSED = /\bevents?\b|brand space|business/i;
const emptyList = { ok: true, status: 200, data: { count: 0, next: null, previous: null, results: [] } };

beforeAll(() => {
    vi.stubEnv('NEXT_PUBLIC_EVENTS_AND_BRAND_SPACES_ENABLED', '');
    vi.resetModules();
    // `auth(handler)` makes the proxy; the request carries the session.
    auth.mockImplementation((handler: (request: NextRequest) => Response) => (request: NextRequest) => handler(request));
});

afterAll(() => {
    vi.unstubAllEnvs();
    vi.resetModules();
});

beforeEach(() => {
    djangoGet.mockReset().mockResolvedValue(emptyList);
    readAccessToken.mockReset().mockResolvedValue('token');
});

function expectNothingClosed(page: ReactNode) {
    const { container } = render(page);

    expect(container.textContent).not.toMatch(CLOSED);

    const links = [...container.querySelectorAll('a')].map((link) => link.getAttribute('href'));

    expect(links.filter((href) => /event|hosting|brand-space/.test(href ?? ''))).toEqual([]);
}

describe('proxy', () => {
    it.each(['/events', '/events/4', '/brand-spaces', '/brand-spaces/2', '/account/events', '/account/hosting/new', '/account/brand-spaces/1/edit'])(
        'answers %s with a page that does not exist, without asking for a login',
        async (path) => {
            const { proxy } = await import('@/proxy');
            const response = await proxy(new NextRequest(`http://localhost${path}`));

            expect(response?.headers.get('x-middleware-rewrite')).toBe('http://localhost/not-open');
        },
    );

    it.each(['/quizzes', '/eventsandmore'])('lets %s through', async (path) => {
        const { proxy } = await import('@/proxy');

        expect((await proxy(new NextRequest(`http://localhost${path}`)))?.headers.get('x-middleware-next')).toBe('1');
    });

    it('still asks for a login on open account pages', async () => {
        const { proxy } = await import('@/proxy');

        expect((await proxy(new NextRequest('http://localhost/account/profile')))?.headers.get('location')).toContain('/login?callbackUrl=');
    });
});

describe('texts and links', () => {
    it('leaves both features out of the menus', async () => {
        const { getVisibleNavigationItems, siteShell } = await import('@/lib/site-config');
        const { accountSections } = await import('@/app/account/_lib/sections');

        expect(getVisibleNavigationItems().map(({ label }) => label)).toEqual(['Quizzes']);
        expect(accountSections.map(({ label }) => label)).toEqual(['Profile', 'Followers', 'Privacy', 'Saved quizzes', 'Settings']);
        expect(siteShell.description).not.toMatch(CLOSED);
    });

    it.each([['signed-in', 'token'], ['signed-out', null]])('leaves them out of the homepage for %s visitors', async (_who, token) => {
        readAccessToken.mockResolvedValue(token);

        const { default: HomePage } = await import('@/app/page');

        expectNothingClosed(await HomePage({ searchParams: Promise.resolve({}) }));
        expect(djangoGet.mock.calls.flat().filter((argument) => String(argument).startsWith('/events'))).toEqual([]);
    });

    it('leaves them out of the login, registration, notification and footer texts', async () => {
        const { LoginIntro } = await import('@/app/login/_components/LoginIntro');
        const { RegistrationIntro } = await import('@/app/registration/_components/RegistrationIntro');
        const { default: CancelPage } = await import('@/app/account-deletion/cancel/page');
        const { default: NotificationsPage } = await import('@/app/notifications/page');

        for (const page of [
            <LoginIntro key="login" />,
            <RegistrationIntro key="registration" />,
            await CancelPage({ searchParams: Promise.resolve({}) }),
            await NotificationsPage({ searchParams: Promise.resolve({}) }),
        ]) {
            expectNothingClosed(page);
            cleanup();
        }
    });

    it('keeps saved quizzes, on one\'s own profile and in the account', async () => {
        const { profile } = await import('../members/fixtures');
        const { default: MemberPage } = await import('@/app/members/[username]/page');
        const { default: AccountQuizzesPage } = await import('@/app/account/quizzes/page');
        const { isSharePageKey } = await import('@/lib/share/pages');
        djangoGet.mockImplementation(async (path: string) =>
            path.startsWith('/members/') ? { ok: true, status: 200, data: profile({ follow_state: 'self' }) } : emptyList,
        );

        expectNothingClosed(await MemberPage({ params: Promise.resolve({ username: 'amara' }) }));
        expect(screen.getByRole('region', { name: 'Saved quizzes' })).toBeInTheDocument();
        expect(djangoGet.mock.calls.map(([path]) => path)).toEqual(['/members/amara/', '/quizzes/bookmarks/?page_size=5']);
        cleanup();

        expectNothingClosed(await AccountQuizzesPage({ searchParams: Promise.resolve({}) }));
        expect(isSharePageKey('account-quizzes')).toBe(true);
    });

    it('has no share image or text about them', async () => {
        const { generateStaticParams } = await import('@/app/og/[card]/route');
        const { sharePage, isSharePageKey } = await import('@/lib/share/pages');
        const keys = generateStaticParams().map(({ card }) => card.replace('.png', ''));

        expect(keys).toContain('quizzes');
        expect(isSharePageKey('events')).toBe(false);

        for (const key of keys) {
            expect(isSharePageKey(key) && JSON.stringify(sharePage(key)), key).not.toMatch(CLOSED);
        }

        for (const { GET } of [await import('@/app/og/events/[file]/route'), await import('@/app/og/brand-spaces/[file]/route')]) {
            expect((await GET(new Request('http://localhost/'), { params: Promise.resolve({ file: '1.png' }) })).status).toBe(404);
        }
    });
});

describe('search', () => {
    async function openSearch(params: Record<string, string>) {
        const { default: SearchPage } = await import('@/app/search/page');

        return SearchPage({ searchParams: Promise.resolve(params) });
    }

    it('has only words', async () => {
        expectNothingClosed(await openSearch({}));
        expect(screen.getByLabelText('Search for')).toBeInTheDocument();
        expect(screen.queryByLabelText('Town, city or country')).toBeNull();
        expect(screen.queryByLabelText('When')).toBeNull();
        expect(djangoGet).not.toHaveBeenCalled();
    });

    it('asks only for quizzes and people, and ignores a place, a date and a closed type in an old link', async () => {
        expectNothingClosed(await openSearch({ q: 'jollof', place: 'Leeds', date: 'today', type: 'events' }));

        expect(djangoGet.mock.calls.map(([path]) => path)).toEqual([
            '/quizzes/?search=jollof&page=1&page_size=4',
            '/members/?search=jollof&page=1&page_size=4',
        ]);
    });

    it('is no search with only a place', async () => {
        await openSearch({ place: 'Leeds' });
        expect(djangoGet).not.toHaveBeenCalled();
    });
});
