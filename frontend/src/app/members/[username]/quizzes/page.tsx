import Link from 'next/link';
import { notFound } from 'next/navigation';

import { ListPage } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { memberPath, parseUsername } from '@/lib/members/paths';
import { QuizRowListSchema } from '@/lib/members/schemas';
import { parsePage } from '@/lib/pagination';
import { pageMetadata } from '@/lib/share/metadata';

import type { MemberListPageProps } from '../_components/MemberPeoplePage';
import { ProfileSignIn } from '../_components/ProfileSignIn';
import { QuizRows } from '../_components/QuizRows';

export const metadata = pageMetadata('member-list', { title: 'Quizzes played', robots: { index: false } });

/** `/members/[username]/quizzes?kind=solo` or `together`. A list the viewer may not see is a 404. */
export default async function MemberQuizzesPage({ params, searchParams }: MemberListPageProps) {
    const username = parseUsername((await params).username);
    const query = await searchParams;
    const kind = query.kind === 'together' ? 'together' : 'solo';

    if (!(await readAccessToken())) {
        return <ProfileSignIn path={`${memberPath(username ?? '', 'quizzes')}?kind=${kind}`} />;
    }

    if (!username) {
        notFound();
    }

    const page = parsePage(query.page);
    const result = await djangoGet(`/members/${encodeURIComponent(username)}/quizzes/?kind=${kind}&page=${page}`, QuizRowListSchema);

    if (!result.ok && result.status === 404) {
        notFound();
    }

    return (
        <div className="detail">
            <Link href={memberPath(username)} className="text-link detail__back">
                Back to the profile
            </Link>
            <ListPage
                title={kind === 'solo' ? 'Quizzes played alone' : 'Quizzes played with others'}
                body={`The best results of ${username}, the latest quiz first.`}
                path={memberPath(username, 'quizzes')}
                page={page}
                filters={{ kind }}
                result={result}
                empty={<p className="reading">No quizzes yet.</p>}
                renderItems={(quizzes) => <QuizRows quizzes={quizzes} />}
            />
        </div>
    );
}
