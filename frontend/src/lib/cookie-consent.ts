export type OptionalCookies = 'analytics' | 'marketing';

type CookieConsentOptions = {
    /** False leaves marketing out of the banner and the settings. */
    offersMarketing: boolean;
    /** Allowed: now, or on an earlier visit. */
    onAllow: (cookies: OptionalCookies) => void;
    /** Refused: now, or on an earlier visit. */
    onRefuse: (cookies: OptionalCookies) => void;
};

let isMarketingOffered: boolean | undefined;

/** Show Silktide's cookie banner, or apply the choice made before. The choice is kept in this browser. */
export async function startCookieConsent({ offersMarketing, onAllow, onRefuse }: CookieConsentOptions): Promise<void> {
    // It writes to `window` as soon as it is read, so it can only be loaded in the browser.
    await import('@/vendor/silktide/silktide-consent-manager.js');

    if (document.getElementById('stcm-wrapper') && isMarketingOffered === offersMarketing) {
        return;
    }

    isMarketingOffered = offersMarketing;

    const acceptButton = () => document.querySelector('.stcm-accept-all');

    window.silktideConsentManager?.init({
        // The script moves the focus to "Accept all", and someone who is typing would accept with the
        // space bar. A disabled button cannot take the focus; it is enabled again below.
        onPromptOpen: () => acceptButton()?.setAttribute('disabled', ''),
        consentTypes: [
            {
                id: 'essential',
                label: 'Essential',
                description: '<p>Keep you logged in and remember your choices. The site does not work without them, so they are always on.</p>',
                required: true,
            },
            {
                id: 'analytics',
                label: 'Analytics',
                description: '<p>Show us how people use AfroUrban and what goes wrong, with tools from Google, PostHog and Sentry.</p>',
                // Consent only counts when people turn it on themselves.
                defaultValue: false,
                gtag: 'analytics_storage',
                onAccept: () => onAllow('analytics'),
                onReject: () => onRefuse('analytics'),
            },
            ...(offersMarketing
                ? [
                      {
                          id: 'marketing',
                          label: 'Marketing',
                          description:
                              '<p>Let Google and other ad services measure our ads and choose ads for you from what you do here.</p>',
                          defaultValue: false,
                          gtag: ['ad_storage', 'ad_user_data', 'ad_personalization'],
                          onAccept: () => onAllow('marketing'),
                          onReject: () => onRefuse('marketing'),
                      },
                  ]
                : []),
        ],
        text: {
            prompt: {
                accessibleLabel: 'Cookies',
                description: `<p>Can we use cookies to see how people use AfroUrban and what goes wrong${offersMarketing ? ', and for ads' : ''}? They stay off unless you accept. <a href="/legal/cookies">Read the Cookie Policy</a></p>`,
                acceptAllButtonText: 'Accept all',
                rejectNonEssentialButtonText: 'Reject all',
                preferencesButtonText: 'Cookie settings',
            },
            preferences: {
                title: 'Cookie settings',
                description: `<p>Choose what AfroUrban may store in this browser. You can change it at any time at the bottom of every page.${
                    offersMarketing ? '' : ' Marketing cookies are off for members under 18, or without a date of birth.'
                }</p>`,
                saveButtonText: 'Save settings',
                creditLinkText: 'Cookie banner by Silktide',
            },
        },
    });

    // The script leaves these controls without a name for screen readers.
    document.querySelector('.stcm-modal-close')?.setAttribute('aria-label', 'Close cookie settings');
    document.querySelectorAll('#stcm-modal fieldset').forEach((group) => {
        group.querySelector('input')?.setAttribute('aria-label', group.querySelector('legend')?.textContent ?? '');
    });
    acceptButton()?.removeAttribute('disabled');
}

/** Forget that marketing was accepted, so that it stays off after logging out too. */
export function forgetMarketing(): void {
    try {
        // Silktide's name for it.
        localStorage.removeItem('stcm.consent.marketing');
    } catch {
        // Storage is blocked: then nothing was kept.
    }
}

export function openCookieSettings(): void {
    window.silktideConsentManager?.getInstance()?.toggleModal(true);
}
