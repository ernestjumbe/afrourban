import Link from 'next/link';

type TownPromptProps = {
    organization: { id: number; name: string };
};

/** Asks the owner for a missing town. Show it only when `needsTown` says so. */
export function TownPrompt({ organization }: TownPromptProps) {
    return (
        <p className="town-prompt">
            Choose your town from the list so people can find you in search.
            <Link href={`/account/brand-spaces/${organization.id}/edit#brand-space-edit-place`} className="text-link text-link--tall">
                Choose town
                <span className="sr-only"> for {organization.name}</span>
            </Link>
        </p>
    );
}
