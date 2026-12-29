'use client';

import { useEffect } from 'react';
import { useSession } from 'next-auth/react';

import { forgetMarketing, startCookieConsent, type OptionalCookies } from '@/lib/cookie-consent';
import { GTM_ID, hasToken, loadTagManager, refuseConsentByDefault } from '@/lib/tag-manager';

let mayLoad: boolean | undefined;
let isLoaded = false;
const allowed = new Set<OptionalCookies>();

function allow(cookies: OptionalCookies) {
    allowed.add(cookies);

    // A moment later, so that the banner first tells consent mode about the choice.
    queueMicrotask(() => {
        if (mayLoad && !isLoaded) {
            isLoaded = true;
            loadTagManager(GTM_ID);
        }
    });
}

function refuse(cookies: OptionalCookies) {
    // Tags that already run can only be stopped by loading the page again.
    if (allowed.delete(cookies) && isLoaded) {
        window.location.reload();
    }
}

/**
 * The cookie banner, and Google Tag Manager once the visitor accepts
 * analytics or marketing. Consent mode tells the tags in the container which of the two.
 *
 * Members under 18, or without a date of birth, are never offered marketing. If it was accepted
 * in this browser before, it is switched off.
 *
 * Tags send the page's address to Google, so nothing loads when the visitor arrived with a
 * one-time token. That is decided once for each full page load: otherwise the Back button
 * could return to the token with the tags running.
 */
export function TagManager() {
    const { data: session, status } = useSession();
    const isLoading = status === 'loading';
    // Of a visitor who is not logged in, we do not know the age.
    const offersMarketing = !session || session.user.isAdult === true;

    useEffect(() => {
        if (!GTM_ID) {
            return;
        }

        // At once: while we wait for the session, someone can already open another page.
        mayLoad ??= !hasToken(window.location.href) && !hasToken(document.referrer);

        // Nothing starts before we know who this is.
        if (isLoading) {
            return;
        }

        refuseConsentByDefault();

        // Also when someone logs in or out in another tab.
        if (!offersMarketing) {
            forgetMarketing();
            refuse('marketing');
        }

        void startCookieConsent({ offersMarketing, onAllow: allow, onRefuse: refuse });
    }, [isLoading, offersMarketing]);

    return null;
}
