'use server';

import { redirect } from 'next/navigation';

import { TERMS_ACCEPTED_UPDATE, updateSession } from '@/auth';
import { acceptTerms } from '@/lib/auth/django';
import { getServerSessionToken } from '@/lib/auth/session-token';
import { getSafeRedirectPath } from '@/app/login/_lib/redirect';

export type AcceptTermsState = { error: string | null };

const MESSAGES: Record<string, string> = {
    terms_version_outdated: 'The Terms of Service changed while you were reading. Please review the latest version.',
    unauthorized: 'Your session has ended. Please log in again.',
    unavailable: 'Unable to connect. Please check your connection and try again.',
    configuration: 'Server configuration error. Please try again later.',
    rejected: 'We could not record your acceptance. Please try again.',
};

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

    const token = await getServerSessionToken();

    if (!token?.accessToken || !token.refreshToken) {
        redirect(`/login?callbackUrl=${encodeURIComponent('/legal/accept')}`);
    }

    const result = await acceptTerms(version, { accessToken: token.accessToken, refreshToken: token.refreshToken });

    if (!result.ok) {
        if (result.code === 'unauthorized') {
            redirect(`/login?callbackUrl=${encodeURIComponent('/legal/accept')}`);
        }

        if (result.code === 'terms_version_outdated') {
            // Reload the page so it shows the new version.
            redirect(`/legal/accept?callbackUrl=${encodeURIComponent(callbackUrl)}&outdated=1`);
        }

        return { error: MESSAGES[result.code] ?? MESSAGES.rejected };
    }

    await updateSession(TERMS_ACCEPTED_UPDATE);
    redirect(callbackUrl);
}
