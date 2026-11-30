import type { AuthMethod } from '@/components/auth/auth-method-tabs';

import type { RegisterSuccess } from './schemas';

// ---------------------------------------------------------------------------
// Registration form state
// ---------------------------------------------------------------------------

export type { AuthMethod };

export interface RegistrationFormState {
    /** Current value of the username input */
    username: string;
    /** Current value of the email input */
    email: string;
    /** Active authentication method tab */
    authMethod: AuthMethod;
    /** Terms checkbox state */
    acceptedTerms: boolean;
    /** Whether the form is currently submitting */
    isSubmitting: boolean;
    /** Field-level validation / server errors */
    fieldErrors: Record<string, string[]>;
    /** Form-level error (network, unexpected) */
    formError: string | null;
    /** Registration succeeded */
    isSuccess: boolean;
    /** Data returned from the API on success */
    createdUser: RegisterSuccess | null;
}

// ---------------------------------------------------------------------------
// Server Action result types
// ---------------------------------------------------------------------------

export type RegisterResult =
    | { success: true; data: RegisterSuccess }
    | { success: false; errors: Record<string, string[]> }
    | { success: false; error: string };

export type VerifyEmailResult =
    | { success: true }
    | { success: false; error: string };

// ---------------------------------------------------------------------------
// Confirmation page states
// ---------------------------------------------------------------------------

export type VerificationState =
    | { status: 'loading' }
    | { status: 'success' }
    | { status: 'error'; message: string }
    | { status: 'missing-token' };

// ---------------------------------------------------------------------------
// DRF API error envelope (RFC 9457 Problem Details style)
// ---------------------------------------------------------------------------

export interface ApiErrorResponse {
    detail?: string;
    [field: string]: string | string[] | undefined;
}
