import { redirect } from 'next/navigation';

/** `/account` has no content of its own; profile is the first section. */
export default function AccountPage() {
    redirect('/account/profile');
}
