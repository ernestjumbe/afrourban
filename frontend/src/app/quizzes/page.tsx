import Link from 'next/link';

import { CollapsibleForm } from '@/components/collapsible-form';
import { EmptyPage } from '@/components/empty-page';
import { ListPage, ListSignIn } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { pageHref, parsePage } from '@/lib/pagination';
import { pageMetadata } from '@/lib/share/metadata';

import { DailyQuestion } from './_components/DailyQuestion';
import { QuizBlocks } from './_components/QuizBlocks';
import { QuizFilterForm } from './_components/QuizFilterForm';
import { getDailyQuestion } from './_lib/daily-question';
import { filtersLabel, hasFilters, parseQuizFilters, placesWithin, quizFiltersHref, quizFilterValues, quizListQuery, QUIZZES_PATH, type QuizFilters } from './_lib/filters';
import { QuizFilterOptionsSchema, QuizListSchema } from './_lib/schemas';

export const metadata = pageMetadata('quizzes', {
    // The list needs an account, so there is nothing here for a search engine.
    robots: { index: false },
});

type QuizzesPageProps = {
    searchParams: Promise<Partial<Record<keyof QuizFilters | 'page', string | string[]>>>;
};

/**
 * `/quizzes`: published quizzes, newest first, for signed-in users, and one question for everyone else.
 * The address narrows them (`_lib/filters.ts`).
 */
export default async function QuizzesPage({ searchParams }: QuizzesPageProps) {
    const params = await searchParams;
    const page = parsePage(params.page);
    const filters = parseQuizFilters(params);

    if (!(await readAccessToken())) {
        const daily = await getDailyQuestion();
        // Only members can load the choices, so the names come from the address.
        const wanted = hasFilters(filters) ? `Log in to see quizzes filtered by ${filtersLabel(filters, null)}.` : null;
        const body = daily
            ? `Anyone can answer the question of the day. ${wanted ?? 'Log in for all the quizzes.'}`
            : (wanted ?? 'Log in to see the quizzes.');

        return (
            <ListSignIn
                title="Quizzes"
                body={body}
                path={pageHref(QUIZZES_PATH, page, quizFilterValues(filters))}
            >
                {daily ? <DailyQuestion data={daily} /> : null}
            </ListSignIn>
        );
    }

    const [result, choices] = await Promise.all([
        djangoGet(`/quizzes/?${quizListQuery(filters, page)}`, QuizListSchema),
        djangoGet('/quizzes/filters/', QuizFilterOptionsSchema),
    ]);
    // Without the choices the list and the other filters still work.
    const options = choices.ok ? choices.data : null;
    const isFiltered = hasFilters(filters);
    const chosen = filtersLabel(filters, options);
    const filterForm = <QuizFilterForm filters={filters} options={options} />;

    if (result.ok && result.data.count === 0 && isFiltered) {
        return (
            <EmptyPage title="Quizzes" body={`Nothing matches ${chosen}. Try removing a filter.`}>
                {filterForm}
            </EmptyPage>
        );
    }

    if (result.ok && result.data.count === 0) {
        return (
            <EmptyPage title="Quizzes" body="No quizzes are published yet.">
                <Link href="/" className="btn btn-line">
                    Back to the homepage
                </Link>
            </EmptyPage>
        );
    }

    return (
        <ListPage
            title={isFiltered && result.ok ? `${result.data.count} ${result.data.count === 1 ? 'quiz' : 'quizzes'}` : 'Quizzes'}
            body={
                isFiltered
                    ? `Filtered by ${chosen}.`
                    : 'Short quizzes about Africa and African lives around the world. The bigger the block, the more questions it has.'
            }
            path={QUIZZES_PATH}
            page={page}
            filters={quizFilterValues(filters)}
            result={result}
            aside={
                <>
                    <Link href="/quizzes/join" className="btn btn-line">
                        Join with a code
                    </Link>
                    {/* On a phone the quizzes come first. */}
                    {result.ok ? (
                        <CollapsibleForm search={quizFiltersHref(filters)} label={isFiltered ? 'Change filters' : 'Filter quizzes'}>
                            {filterForm}
                        </CollapsibleForm>
                    ) : (
                        filterForm
                    )}
                </>
            }
            renderItems={(quizzes) => <QuizBlocks quizzes={quizzes} chosenPlaces={placesWithin(filters.place, options)} />}
        />
    );
}
