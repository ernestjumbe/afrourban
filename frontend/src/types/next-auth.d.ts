import type { DefaultSession } from 'next-auth';

declare module 'next-auth' {
    interface User {
        username?: string;
        isStaff?: boolean;
        accessToken?: string;
        refreshToken?: string;
        accessTokenExpires?: number;
    }

    interface Session {
        user: {
            id: string;
            email: string;
            username: string;
            isStaff: boolean;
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
    }
}
