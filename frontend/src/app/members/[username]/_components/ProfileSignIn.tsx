import { ListSignIn } from '@/components/list-page';

/** The same for every address, so that it never tells whether someone has an account. */
export function ProfileSignIn({ path }: { path: string }) {
    return <ListSignIn title="Log in to see this profile" body="Profiles are for people with an account." path={path} />;
}
