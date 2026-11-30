# API Contract: User Registration

**Endpoint**: `POST /api/v1/auth/register/`  
**Version**: v1  
**Authentication**: None (public)  
**Source**: `users/views.py:RegisterView`

## Request

### Headers

| Header | Value |
|--------|-------|
| `Content-Type` | `application/json` |

### Body (JSON)

| Field | Type | Required | Constraints | Description |
|-------|------|----------|-------------|-------------|
| `email` | `string` | Yes | Valid email, max 255 chars, unique among verified users | User's email address (login identifier) |
| `password` | `string` | Yes | Min 8 chars, validated by Django `AUTH_PASSWORD_VALIDATORS` | Authentication secret |
| `password_confirm` | `string` | Yes | Must match `password` | Password confirmation |
| `username` | `string` | Yes | 3–30 chars, at least one letter, not start with `.`, only `[A-Za-z0-9_.]` | Account username |
| `display_name` | `string` | No | Max 100 chars | Optional public display name |

### Example Request

```json
{
  "email": "kwame@example.com",
  "password": "secure-password-123",
  "password_confirm": "secure-password-123",
  "username": "kwame-mensah",
  "display_name": "Kwame"
}
```

## Response

### Success: 201 Created

```json
{
  "id": 42,
  "email": "kwame@example.com",
  "profile": {
    "display_name": "Kwame",
    "avatar_url": null
  },
  "created_at": "2026-05-03T12:00:00Z"
}
```

| Field | Type | Description |
|-------|------|-------------|
| `id` | `integer` | User ID |
| `email` | `string` | Registered email address |
| `profile.display_name` | `string` | Public display name (empty string if not provided) |
| `profile.avatar_url` | `string\|null` | Avatar URL (null for new accounts) |
| `created_at` | `string` (ISO 8601) | Account creation timestamp |

### Error: 400 Bad Request

```json
{
  "email": ["This email is already in use."],
  "username": ["This username is already in use."],
  "password": ["This password is too short. It must contain at least 8 characters."],
  "password_confirm": ["Passwords do not match."]
}
```

Error keys are field names. Values are arrays of error message strings.

Non-field errors use key `"non_field_errors"` or `"detail"` (DRF convention).

## Behavior Notes

- **Unverified email superseding**: If an unverified account exists for the given email, it is deleted and replaced. A new verification email is sent.
- **Verified email blocking**: If a verified account exists for the given email, registration is rejected with `"This email is already in use."`
- **Username case-insensitive**: Username uniqueness check is case-insensitive.
- **Email normalization**: Email is lowercased before storage and comparison.
- **Side effects**: Creates `CustomUser` + `Profile` + `EmailVerificationToken`. Sends verification email via `send_mail`.

## Frontend Consumption

- **Server Action**: `registerUser` in `frontend/src/app/registration/actions.ts`
- **Request construction**: `fetch("${DJANGO_API_BASE_URL}/api/v1/auth/register/", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(input) })`
- **Response validation**: Parsed with Zod `RegisterSuccessSchema` on success, `RegisterErrorSchema` on error
- **Passkey flow**: Random 32-byte password generated server-side in the Server Action; user never sees it
