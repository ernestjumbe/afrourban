import { AccountSection, FormMessage } from '@/components/account';
import type { ApiFailure } from '@/lib/api/django-client';

/** Instead of a page about the member's profile: staff have none, or it could not be loaded. */
export function NoProfile({ title, failure }: { title: string; failure: ApiFailure }) {
    return failure.code === 'no_member_profile' ? (
        <AccountSection title={title} description="Staff accounts have no profile page, so there is nothing to set here.">
            {null}
        </AccountSection>
    ) : (
        <AccountSection title={title}>
            <FormMessage status="error" message={failure.message} />
        </AccountSection>
    );
}
