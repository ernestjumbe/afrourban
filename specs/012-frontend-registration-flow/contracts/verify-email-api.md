# API Contract: Email Verification

**Endpoint**: `POST /api/v1/auth/email-verification/verify/`  
**Version**: v1  
**Authentication**: None (public)  
**Source**: `users/views.py:VerifyEmailView`

## Request

### Headers

| Header | Value |
|--------|-------|
| `Content-Type` | `application/json` |

### Body (JSON)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `token` | `string` | Yes | Opaque verification token from email URL |

### Example Request

```json
{
  "token": "aB3xK9mW-q7Rf2Lp..."
}
```

## Response

### Success: 200 OK

```json
{
  "status": "ok"
}
```

### Error: 400 Bad Request

```json
{
  "detail": "Verification token is invalid."
}
```

```json
{
  "detail": "Verification token has expired."
}
```

## Behavior Notes

- **Token lifecycle**: On success, the user's `is_email_verified` is set to `True` and the token is deleted. On expiry detection, the token is deleted and an error is returned.
- **Idempotency**: Reusing a token (already used/deleted) returns `"token is invalid"` since the token no longer exists.
- **No user enumeration**: The endpoint only accepts a token — no email or user ID is required. A random string produces the same error as an expired token.

## Frontend Consumption

- **Server Action**: `verifyEmail` in `frontend/src/app/registration/email-verification/actions.ts`
- **Token source**: Extracted from `?token=<value>` URL search parameter on the confirmation page
- **Request construction**: `fetch("${DJANGO_API_BASE_URL}/api/v1/auth/email-verification/verify/", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token }) })`
- **Response validation**: Parsed with Zod `VerifyEmailSuccessSchema` on success, `VerifyEmailErrorSchema` on error
