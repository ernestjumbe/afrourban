import type { Metadata } from 'next';
import { redirect } from 'next/navigation';

import { auth, isAuthConfigured } from '@/auth';

import { LoginForm } from './_components/LoginForm';
import { LoginIntro } from './_components/LoginIntro';
import { getSafeRedirectPath } from './_lib/redirect';

export const metadata: Metadata = {
    title: 'Log in',
    description: 'Log in to AfroUrban with your passkey or your email and password.',
};

type LoginPageProps = {
    searchParams: Promise<{ callbackUrl?: string | string[] }>;
};

/**
 * Login page — `/login`
 *
 * Shares its layout and form styles with `/registration` (sign-up and login
 * recipe in `guide/RECIPES.md`). The header and footer come from PageShell.
 */
export default async function LoginPage({ searchParams }: LoginPageProps) {
    const redirectTo = getSafeRedirectPath((await searchParams).callbackUrl);

    if (isAuthConfigured() && (await auth())?.user) {
        redirect(redirectTo);
    }

    return (
        <div className="registration-page">
            <LoginIntro />
            <LoginForm callbackUrl={redirectTo} />
        </div>
    );
}
