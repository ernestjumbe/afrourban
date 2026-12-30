import type { DefaultSession } from 'next-auth';

declare module 'next-auth' {
    interface User {
        username?: string;
        isStaff?: boolean;
        accessToken?: string;
        refreshToken?: string;
        accessTokenExpires?: number;
        termsNeedsAcceptance?: boolean;
        isAdult?: boolean;
        mayChooseAnalytics?: boolean;
    }

    interface Session {
        /** True when the user must accept the current Terms of Service. */
        termsNeedsAcceptance: boolean;
        user: {
            id: string;
            email: string;
            username: string;
            isStaff: boolean;
            /** False for members under 18, and for those without a date of birth. */
            isAdult: boolean;
            /** False for members under 15, and for those without a date of birth. */
            mayChooseAnalytics: boolean;
        } & DefaultSession['user'];
    }
}

declare module '@auth/core/jwt' {
    interface JWT {
        userId?: string;
        username?: string;
        isStaff?: boolean;
        accessToken?: string;
        refreshToken?: string;
        accessTokenExpires?: number;
        termsNeedsAcceptance?: boolean;
        isAdult?: boolean;
        mayChooseAnalytics?: boolean;
    }
}
