'use server';

import { readAccessToken } from '@/lib/api/access-token';

import { loadPlaces } from './_lib/results';

/** Places to suggest in the search dialog. None for visitors who are not signed in, because the lists need an account. */
export async function suggestPlaces(): Promise<string[]> {
    return (await readAccessToken()) ? loadPlaces() : [];
}
