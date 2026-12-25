import Link from 'next/link';

type TownPromptProps = {
    organization: { id: number; name: string };
};

/** Asks the owner for a missing town. Show it only when `needsTown` says so. */
export function TownPrompt({ organization }: TownPromptProps) {
    return (
        <p className="town-prompt">
            Add your town or city so people nearby can find you.{' '}
            <Link href={`/account/organizations/${organization.id}/edit#organization-edit-place`} className="text-link">
                Add it now
                <span className="sr-only"> for {organization.name}</span>
            </Link>
        </p>
    );
}
