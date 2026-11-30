import type { DjangoAuthFailureCode } from '@/lib/auth/django';

export type LoginFailureCode = DjangoAuthFailureCode;

export type LoginResult =
    | { success: true; redirectTo: string }
    | { success: false; errors: Record<string, string[]> }
    | { success: false; error: string; code: LoginFailureCode };

export type PasskeyOptionsResult =
    | { success: true; challengeId: string; options: Record<string, unknown> }
    | { success: false; error: string; code: LoginFailureCode };
