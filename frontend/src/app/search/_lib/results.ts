import { z } from 'zod';

import { OrganizationListSchema, type OrganizationList } from '@/app/account/brand-spaces/_lib/schemas';
import { EventListSchema } from '@/app/events/_lib/schemas';
import { QuizListSchema } from '@/app/quizzes/_lib/schemas';
import { djangoGet, type ApiResult } from '@/lib/api/django-client';
import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';
import { MemberListSchema } from '@/lib/members/schemas';

import { chosenType, searchableTypes, searchRequest, type SearchDates, type SearchParams, type SearchType } from './params';

/** Results of the types that were asked for. */
export type SearchResults = {
    events?: ApiResult<z.infer<typeof EventListSchema>>;
    'brand-spaces'?: ApiResult<OrganizationList>;
    quizzes?: ApiResult<z.infer<typeof QuizListSchema>>;
    people?: ApiResult<z.infer<typeof MemberListSchema>>;
};

/** Items of each type when all are shown. */
const SOME = 4;
const FULL_PAGE = 20;

/** Ask for every type that can match, at the same time. With one type chosen, the others are only counted. */
export async function loadResults(params: SearchParams, dates: SearchDates | null): Promise<SearchResults> {
    const { types } = searchableTypes(params);
    const chosen = chosenType(params);

    function request<T>(type: SearchType, schema: z.ZodType<T>): Promise<ApiResult<T>> | undefined {
        if (!types.includes(type)) {
            return undefined;
        }

        const isChosen = type === chosen;

        return djangoGet(
            searchRequest(type, params, {
                page: isChosen ? params.page : 1,
                pageSize: isChosen ? FULL_PAGE : chosen ? 1 : SOME,
                dates,
            }),
            schema,
        );
    }

    const [events, businesses, quizzes, people] = await Promise.all([
        request('events', EventListSchema),
        request('brand-spaces', OrganizationListSchema),
        request('quizzes', QuizListSchema),
        request('people', MemberListSchema),
    ]);

    return { events, 'brand-spaces': businesses, quizzes, people };
}

/** Whether Django does not know the place. Every type gives the same answer. */
export function isUnknownPlace(results: SearchResults): boolean {
    return Object.values(results).some((result) => result && !result.ok && Boolean(result.fieldErrors.place));
}

const PlacesSchema = z.object({ results: z.array(z.object({ country: z.string(), city: z.string() })) });

/** Places with events or businesses now, to suggest while typing. Without them the search still works. */
export async function loadPlaces(): Promise<string[]> {
    if (!EVENTS_AND_BRAND_SPACES_ENABLED) {
        return [];
    }

    const answers = await Promise.all([djangoGet('/events/places/', PlacesSchema), djangoGet('/organizations/places/', PlacesSchema)]);
    const places = answers.flatMap((answer) => (answer.ok ? answer.data.results : []));
    const names = new Set(places.flatMap(({ country, city }) => [country, [city, country].filter(Boolean).join(', ')]));

    return ['Online', ...[...names].filter(Boolean).sort((a, b) => a.localeCompare(b, 'en'))];
}
