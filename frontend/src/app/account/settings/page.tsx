import { auth } from '@/auth';
import { AccountSection } from '@/components/account';
import { pageMetadata } from '@/lib/share/metadata';

import { PasswordForm } from './_components/PasswordForm';
import { UsernameForm } from './_components/UsernameForm';

export const metadata = pageMetadata('settings');

/**
 * Account settings — `/account/settings`
 *
 * Username and password changes (FR-19..21). The account layout guarantees a
 * session; the username comes from the Auth.js session, which the username
 * action updates after a change.
 */
export default async function AccountSettingsPage() {
    const session = await auth();
    const currentUsername = session?.user?.username ?? '';

    return (
        <div className="flex flex-col gap-8">
            <AccountSection
                title="Username"
                description="After you change your username you will need to wait before changing it again. We will show you the date."
            >
                <UsernameForm currentUsername={currentUsername} />
            </AccountSection>

            <AccountSection
                title="Password"
                description="Enter your current password, then choose a new one. You will stay signed in."
            >
                <PasswordForm />
            </AccountSection>
        </div>
    );
}
