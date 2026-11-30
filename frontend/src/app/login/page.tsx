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
 * Renders the Auth Page recipe from `guide/RECIPES.md` (Section 3), sharing
 * the split-panel layout and form styles with `/registration`. The shell
 * (gold trim, nav, footer) comes from PageShell in the root layout.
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
