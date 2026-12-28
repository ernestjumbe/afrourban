import Link from 'next/link';

import { FormMessage } from '@/components/account/form-message';
import { ListIntro, PageLinks } from '@/components/list-page';
import { djangoGet } from '@/lib/api/django-client';
import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';
import { parsePage } from '@/lib/pagination';
import { pageMetadata } from '@/lib/share/metadata';

import { MarkRead } from './_components/MarkRead';
import { NotificationRows } from './_components/NotificationRows';
import { NotificationListSchema } from './_lib/schemas';

export const metadata = pageMetadata('notifications', { robots: { index: false } });

const PATH = '/notifications';

/** `/notifications`: invites, follow requests, followers and changed events, the newest first. The proxy asks for a login. */
export default async function NotificationsPage({ searchParams }: { searchParams: Promise<{ page?: string | string[] }> }) {
    const page = parsePage((await searchParams).page);
    const result = await djangoGet(`/notifications/?page=${page}`, NotificationListSchema);
    const shown = result.ok ? result.data.results : [];
    // eslint-disable-next-line react-hooks/purity -- a server component draws once for each request
    const now = Date.now();
    const hasUnread = shown.some((item) => !item.is_read);

    return (
        <div className="list-page">
            <ListIntro
                title="Notifications"
                body={`Invites to games, follow requests${EVENTS_AND_BRAND_SPACES_ENABLED ? ', new followers and changes to events you bookmarked' : ' and new followers'}. They are deleted after 90 days.`}
            />
            {result.ok ? (
                // Not `ListPage`: the list has to stay when its last request is answered, to say what happened.
                <>
                    <NotificationRows
                        notifications={shown}
                        now={now}
                        empty={
                            page > 1 ? (
                                <p className="reading">
                                    There is nothing on this page.{' '}
                                    <Link href={PATH} className="text-link">
                                        Back to the first page
                                    </Link>
                                </p>
                            ) : (
                                <p className="reading">You have no notifications.</p>
                            )
                        }
                    />
                    <PageLinks path={PATH} page={page} result={result.data} />
                    {hasUnread ? <MarkRead upToId={Math.max(...shown.map(({ id }) => id))} /> : null}
                </>
            ) : (
                <FormMessage status="error" message={result.message} />
            )}
        </div>
    );
}
