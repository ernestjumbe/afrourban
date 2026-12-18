import type { DefaultSession } from 'next-auth';

declare module 'next-auth' {
    interface User {
        isStaff?: boolean;
        accessToken?: string;
        refreshToken?: string;
        accessTokenExpires?: number;
        termsNeedsAcceptance?: boolean;
    }

    interface Session {
        /** True when the user must accept the current Terms of Service. */
        termsNeedsAcceptance: boolean;
        user: {
            id: string;
            email: string;
            isStaff: boolean;
        } & DefaultSession['user'];
    }
}

declare module '@auth/core/jwt' {
    interface JWT {
        userId?: string;
        isStaff?: boolean;
        accessToken?: string;
        refreshToken?: string;
        accessTokenExpires?: number;
        termsNeedsAcceptance?: boolean;
    }
}
