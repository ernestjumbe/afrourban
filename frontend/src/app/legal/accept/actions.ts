'use server';

import { redirect } from 'next/navigation';

import { TERMS_ACCEPTED_UPDATE, unstable_update } from '@/auth';
import { getSafeRedirectPath } from '@/app/login/_lib/redirect';
import { acceptTerms, TERMS_VERSION_OUTDATED } from '@/lib/auth/django';
import { getDjangoAccessToken } from '@/lib/auth/session-token';

export type AcceptTermsState = { error: string | null };

const LOGIN_REDIRECT = `/login?callbackUrl=${encodeURIComponent('/legal/accept')}`;

const MESSAGES = {
    unavailable: 'Unable to connect. Please check your connection and try again.',
    configuration: 'Server configuration error. Please try again later.',
    rate_limited: 'Too many attempts. Please wait a moment and try again.',
    rejected: 'We could not record your acceptance. Please try again.',
} as const;

/**
 * Record that the signed-in user accepts the current Terms of Service, clear
 * the `termsNeedsAcceptance` session flag, and continue to `callbackUrl`.
 */
export async function acceptTermsAction(_prev: AcceptTermsState, formData: FormData): Promise<AcceptTermsState> {
    const version = formData.get('version');
    const callbackUrl = getSafeRedirectPath(formData.get('callbackUrl'));

    if (typeof version !== 'string' || version.length === 0) {
        return { error: MESSAGES.rejected };
    }

    const accessToken = await getDjangoAccessToken();

    if (!accessToken) {
        redirect(LOGIN_REDIRECT);
    }

    const result = await acceptTerms(accessToken, version);

    if (!result.ok) {
        if (result.code === 'unauthorized') {
            redirect(LOGIN_REDIRECT);
        }

        if (result.code === 'rejected' && result.status === 409 && result.problem.code === TERMS_VERSION_OUTDATED) {
            // Reload the page so it shows the new version.
            redirect(`/legal/accept?callbackUrl=${encodeURIComponent(callbackUrl)}&outdated=1`);
        }

        return { error: MESSAGES[result.code] };
    }

    await unstable_update(TERMS_ACCEPTED_UPDATE);
    redirect(callbackUrl);
}
