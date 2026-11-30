# Data Model: Frontend Registration Flow

**Feature**: 012-frontend-registration-flow  
**Date**: 2026-05-03

## Overview

This feature introduces no new database models or migrations. It consumes existing backend models and defines frontend-only data structures for form state, API communication, and UI rendering.

## Existing Backend Models (Read-Only from Frontend Perspective)

### CustomUser (`users.CustomUser`)

Relevant fields consumed by this feature:

| Field | Type | Role in Registration |
|-------|------|---------------------|
| `email` | `EmailField(unique, max_length=255)` | Primary identifier; submitted by user; validated for uniqueness |
| `username` | `CharField(max_length=255, db_index=True)` | Account username; submitted by user; validated for format and uniqueness |
| `password` | `CharField` (hashed) | Authentication secret; for passkey flow, a server-generated random value; for password flow, user-chosen |
| `is_email_verified` | `BooleanField(default=False)` | Set to `True` after token verification; gates login access |
| `is_active` | `BooleanField(default=True)` | Account enabled status |
| `date_joined` | `DateTimeField` | Account creation timestamp; returned in API response |

**State transitions**:
```
[not exists] --registration--> is_email_verified=False, is_active=True
is_email_verified=False --token verification--> is_email_verified=True
is_email_verified=False (unverified) --re-register with same email--> [deleted + new account created] (superseded)
```

### EmailVerificationToken (`users.EmailVerificationToken`)

| Field | Type | Role |
|-------|------|------|
| `user` | `ForeignKey(CustomUser, CASCADE)` | Owner; deleted when user is superseded |
| `token` | `CharField` (URL-safe, 32 bytes) | Opaque token embedded in email URL |
| `expires_at` | `DateTimeField` | Auto-deleted when expired; default 7 days from creation |

**Lifecycle**:
1. Created in `user_create()` transaction
2. Embedded in verification email as `?token=<value>`
3. Deleted on successful verification (`email_verification_verify`)
4. Auto-deleted on expiry detection
5. Cascade-deleted when unverified user is superseded

### Profile (`profiles.Profile`)

| Field | Type | Role |
|-------|------|------|
| `user` | `OneToOneField(CustomUser)` | Auto-created with empty profile on registration |
| `display_name` | `CharField` | Set from optional `display_name` input; defaults to empty string |

### WebAuthnCredential (`users.WebAuthnCredential`)

| Field | Type | Role |
|-------|------|------|
| `user` | `ForeignKey(CustomUser)` | Owner |
| `credential_id` | `BinaryField` | WebAuthn credential identifier |
| `public_key` | `BinaryField` | Public key for signature verification |

Created during passkey registration flow via `PasskeyRegisterCompleteView`.

---

## Frontend Data Structures (Not Persisted to Database)

### Registration Form State

```typescript
interface RegistrationFormState {
  username: string;
  email: string;
  password: string;           // Only used in password mode; server-generated for passkey
  passwordConfirm: string;    // Only used in password mode
  authMethod: "passkey" | "password";
  acceptedTerms: boolean;
  // UI state
  isSubmitting: boolean;
  fieldErrors: Record<string, string[]>;
  formError: string | null;
  isSuccess: boolean;
}
```

### Server Action Results

```typescript
type RegisterResult =
  | { success: true; data: RegisterSuccessData }
  | { success: false; errors: Record<string, string[]> }
  | { success: false; error: string };  // Network/unexpected errors

type VerifyEmailResult =
  | { success: true }
  | { success: false; error: string };
```

### Confirmation Page States

```typescript
type VerificationState =
  | { status: "loading" }
  | { status: "success" }
  | { status: "error"; message: string }
  | { status: "missing-token" };
```

---

## Validation Rules (Frontend Zod Schemas)

### Username

- Minimum 3 characters, maximum 30
- Must contain at least one letter (a-z, A-Z)
- Must not start with a dot (`.`)
- Allowed characters: letters, digits, underscores (`_`), dots (`.`)
- Regex: `^(?!\.)(?=.*[A-Za-z])[A-Za-z0-9_.]+$`

### Email

- Valid email format (RFC 5322 compliant per Zod's `email()`)
- Maximum 255 characters
- Normalized to lowercase before sending to API

### Password (Password Mode Only)

- Minimum 8 characters
- No complexity requirements enforced client-side
- Backend may apply additional validators configured in Django's `AUTH_PASSWORD_VALIDATORS`

### Terms Acceptance

- Checkbox must be checked (`accepted_terms === true`) before submission

---

## Relationships Diagram

```mermaid
erDiagram
    CustomUser ||--o| Profile : "has one"
    CustomUser ||--o{ EmailVerificationToken : "generates"
    CustomUser ||--o{ WebAuthnCredential : "owns"
    CustomUser {
        int id PK
        string email UK
        string username
        string password
        bool is_email_verified
        bool is_active
        datetime date_joined
    }
    EmailVerificationToken {
        int id PK
        int user_id FK
        string token
        datetime expires_at
    }
    Profile {
        int id PK
        int user_id FK
        string display_name
        string avatar
    }
    WebAuthnCredential {
        int id PK
        int user_id FK
        bytes credential_id
        bytes public_key
    }
```
