/** AfroUrban's own Google Tag Manager container. Next.js puts the value into the code when it builds; empty turns it off. */
const containerId = process.env.NEXT_PUBLIC_GTM_ID?.trim() ?? '';

// Fails the build, rather than releasing a site that silently measures nothing.
if (containerId && !/^GTM-[A-Z0-9]+$/.test(containerId)) {
    throw new Error('NEXT_PUBLIC_GTM_ID must look like GTM-XXXXXXX.');
}

export const GTM_ID = containerId;

declare global {
    interface Window {
        dataLayer?: unknown[];
        gtag?: (...command: unknown[]) => void;
    }
}

/**
 * Whether an address holds a one-time token from an email (`?token=…`), also inside another
 * address such as `?callbackUrl=%2Faccount-deletion%2Fcancel%3Ftoken%3D…`.
 */
export function hasToken(address: string): boolean {
    return /token(?:=|%(?:25)*3D)/i.test(address);
}

/** Refuse everything until the cookie banner says otherwise. Sends nothing. */
export function refuseConsentByDefault(): void {
    if (window.gtag) {
        return;
    }

    window.dataLayer = window.dataLayer ?? [];
    // The cookie banner calls this too. Consent mode reads `arguments` objects and ignores arrays.
    window.gtag = function gtag() {
        window.dataLayer?.push(arguments);
    };
    window.gtag('consent', 'default', {
        ad_storage: 'denied',
        ad_user_data: 'denied',
        ad_personalization: 'denied',
        analytics_storage: 'denied',
    });
}

export function loadTagManager(id: string): void {
    window.dataLayer?.push({ 'gtm.start': Date.now(), event: 'gtm.js' });

    const script = document.createElement('script');

    script.async = true;
    script.src = `https://www.googletagmanager.com/gtm.js?id=${id}`;
    document.head.append(script);
}
