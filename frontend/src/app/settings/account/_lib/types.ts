/** State returned by the account and organization deletion Server Actions. */
export type DeletionActionState =
    | { status: 'idle' }
    | { status: 'success' }
    /** Deletion is scheduled; the client must sign out and go to `redirectTo`. */
    | { status: 'scheduled'; redirectTo: string }
    | { status: 'error'; fieldErrors: Record<string, string[]>; formError: string | null };

export const IDLE_STATE: DeletionActionState = { status: 'idle' };

/** Where the user lands after scheduling deletion; the homepage shows a notice. */
export const ACCOUNT_DELETION_SCHEDULED_REDIRECT = '/?notice=account-deletion-scheduled';
