// @vitest-environment node
import { readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';

import { afterEach, describe, expect, it, vi } from 'vitest';

import { eventShare } from '@/app/events/_lib/share';
import { NIGHT } from '@/app/og/_lib/palette';
import { generateStaticParams, GET as getPageImage } from '@/app/og/[card]/route';
import { GET as getEventImage } from '@/app/og/events/[file]/route';
import { GET as getQuizImage } from '@/app/og/quizzes/[file]/route';
import { generateMetadata as quizMetadata } from '@/app/quizzes/[quizId]/page';
import { djangoPublicGet } from '@/lib/api/django-client';
import { itemMetadata, pageMetadata, shortText } from '@/lib/share/metadata';
import { SHARE_PAGES, type SharePageKey } from '@/lib/share/pages';

vi.mock('@/auth', () => ({ auth: vi.fn() }));
vi.mock('@/lib/api/access-token', () => ({ readAccessToken: vi.fn() }));
vi.mock('@/lib/api/django-client', () => ({ djangoGet: vi.fn(), djangoPublicGet: vi.fn(), djangoSend: vi.fn() }));

const APP = path.join(process.cwd(), 'src/app');
const quiz = { id: 1, title: 'Capitals', difficulty: 'easy', question_count: 2, tags: [{ id: 2, name: 'Food' }] };
const failure = (status: number) => ({ ok: false as const, status, message: '', fieldErrors: {} });

/** PNG signature, then width and height from the header. */
async function pngSize(response: Response) {
    const bytes = Buffer.from(await response.arrayBuffer());

    expect(bytes.subarray(1, 4).toString()).toBe('PNG');

    return [bytes.readUInt32BE(16), bytes.readUInt32BE(20)];
}

afterEach(() => {
    vi.mocked(djangoPublicGet).mockReset();
});

describe('share tags', () => {
    it('are set by every page', () => {
        const pages = readdirSync(APP, { recursive: true, encoding: 'utf8' }).filter((file) => /(^|\/)page\.tsx$/.test(file));
        // The homepage uses the root layout's tags, and /account only redirects.
        const missing = pages.filter(
            (file) => !['page.tsx', 'account/page.tsx'].includes(file) && !readFileSync(path.join(APP, file), 'utf8').includes('pageMetadata('),
        );

        expect(pages.length).toBeGreaterThan(20);
        expect(missing).toEqual([]);
        expect(readFileSync(path.join(APP, 'layout.tsx'), 'utf8')).toContain("pageMetadata('home'");
    });

    it('call the feature "Brand Space", and use the plain word only to explain it', () => {
        const withWord = (word: RegExp) => Object.entries(SHARE_PAGES).filter((entry) => word.test(JSON.stringify(entry))).map(([key]) => key);

        expect(withWord(/organi[sz]ation/i)).toEqual([]);
        expect(withWord(/business/i)).toEqual(['brand-spaces', 'brand-space', 'new-brand-space']);
    });

    it.each(Object.keys(SHARE_PAGES) as SharePageKey[])('%s has a title, description, image and call to action', (key) => {
        const { openGraph, twitter } = pageMetadata(key);
        const { title, description, action } = SHARE_PAGES[key];
        const image = expect.objectContaining({ url: `/og/${key}.png`, width: 1200, height: 630, alt: expect.stringContaining(action) });

        expect(action).not.toBe('');
        expect(openGraph).toMatchObject({ title, description, siteName: 'AfroUrban', images: [image] });
        expect(twitter).toMatchObject({ card: 'summary_large_image', images: [image] });
        expect(JSON.stringify(openGraph)).not.toContain('?token');
    });

    it('name the item on its own page', async () => {
        vi.mocked(djangoPublicGet).mockResolvedValue({ ok: true, status: 200, data: quiz });

        expect(await quizMetadata({ params: Promise.resolve({ quizId: '1' }) })).toMatchObject({
            title: 'Capitals',
            description: 'Food quiz, easy, 2 questions',
            robots: { index: false },
            openGraph: { url: '/quizzes/1', images: [{ url: '/og/quizzes/1.png' }] },
        });
    });

    it('stay general when the item cannot be loaded', async () => {
        vi.mocked(djangoPublicGet).mockResolvedValue(failure(503));

        expect(await quizMetadata({ params: Promise.resolve({ quizId: '1' }) })).toMatchObject({
            title: 'Quiz',
            openGraph: { images: [{ url: '/og/quiz.png' }] },
        });
    });

    it('keep the call to action in the words for the image', () => {
        const { openGraph } = itemMetadata({ title: 'Book night', text: 'Online', action: 'See this event' }, '/events/1');

        expect(openGraph).toMatchObject({ images: [{ alt: 'Book night. Online. See this event.' }] });
    });

    it('do not double the punctuation, and say when an event is over', () => {
        const summary = { id: 1, title: 'Who said it?', category: 'music', start_at: '2020-01-01T19:00:00Z', end_at: '2020-01-01T20:00:00Z', timezone: 'Africa/Lagos', location_type: 'web', country: null, city: null };
        const share = eventShare(summary);

        expect(share.text).toMatch(/^Wednesday 1 January 2020, 20:00 to 21:00 Lagos time\. Online\. This event has ended$/);
        expect(itemMetadata(share, '/events/1').openGraph).toMatchObject({
            images: [{ alt: expect.stringMatching(/^Who said it\? .* This event has ended\. See this event\.$/) }],
        });
    });

    it('cut long texts between words', () => {
        expect(shortText('One\n two')).toBe('One two');
        expect(shortText('Hair, food and music', 12)).toBe('Hair, food…');
    });
});

describe('share images', () => {
    it('use the colours of the night theme', () => {
        const night = readFileSync(path.join(APP, 'styles/tokens.css'), 'utf8').split("[data-theme='light']")[0]!;

        for (const [name, colour] of Object.entries(NIGHT)) {
            expect(night).toContain(`--${name}: ${colour};`);
        }
    });

    it('exist for every page', async () => {
        expect(generateStaticParams()).toHaveLength(Object.keys(SHARE_PAGES).length);

        const response = await getPageImage(new Request('http://localhost'), { params: Promise.resolve({ card: 'home.png' }) });

        expect(await pngSize(response)).toEqual([1200, 630]);
    });

    it('are drawn for one item from its public details', async () => {
        vi.mocked(djangoPublicGet).mockResolvedValue({ ok: true, status: 200, data: quiz });

        const response = await getQuizImage(new Request('http://localhost'), { params: Promise.resolve({ file: '1.png' }) });

        expect(vi.mocked(djangoPublicGet).mock.calls[0]?.[0]).toBe('/quizzes/1/');
        expect(response.headers.get('cache-control')).toBe('public, max-age=3600');
        expect(await pngSize(response)).toEqual([1200, 630]);
    });

    it('are a 404 for an item that does not exist, and never kept when Django is down', async () => {
        const image = (file: string) => getEventImage(new Request('http://localhost'), { params: Promise.resolve({ file }) });

        expect((await image('abc.png')).status).toBe(404);

        vi.mocked(djangoPublicGet).mockResolvedValue(failure(404));
        expect((await image('9.png')).status).toBe(404);

        vi.mocked(djangoPublicGet).mockResolvedValue(failure(503));
        const response = await image('9.png');

        expect(response.status).toBe(200);
        expect(response.headers.get('cache-control')).toBe('no-store');
    });
});
