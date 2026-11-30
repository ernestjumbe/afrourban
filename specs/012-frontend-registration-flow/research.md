# Research: Frontend Registration Flow with Email Verification

**Feature**: 012-frontend-registration-flow  
**Date**: 2026-05-03

## Research Tasks

### 1. Django Registration API Contract

**Decision**: Consume `POST /api/v1/auth/register/` as-is. No backend changes.

**Request shape** (from `RegisterInputSerializer`):
```json
{
  "email": "user@example.com",
  "password": "min-8-chars",
  "password_confirm": "min-8-chars",
  "username": "kwame-mensah",
  "display_name": "Optional Name"
}
```

**Success response** (201 Created, `UserOutputSerializer`):
```json
{
  "id": 42,
  "email": "user@example.com",
  "profile": { "display_name": "...", "avatar_url": null },
  "created_at": "2026-05-03T12:00:00Z"
}
```

**Error response** (400 Bad Request, DRF default):
```json
{
  "email": ["This email is already in use."],
  "username": ["This username is already in use."],
  "password_confirm": ["Passwords do not match."]
}
```

**Key findings**:
- `password_confirm` field is required and must match `password`. For passkey flow, the server-generated random password is sent for both fields.
- Username validation happens in the serializer's `validate()` method (format + uniqueness check).
- `display_name` is optional. We omit it from the initial registration form (user can set it later in profile settings).

**Rationale**: No new backend work required. The existing endpoint handles all validation including email uniqueness (blocks verified emails, supersedes unverified ones), username format/availability, and password strength via Django's `validate_password`.

**Alternatives considered**: Modifying the register endpoint to make password optional when passkey is being registered. Rejected — adds backend complexity when the simpler server-generated-password bridge achieves the same user experience with zero backend changes.

---

### 2. Django Email Verification API Contract

**Decision**: Consume `POST /api/v1/auth/email-verification/verify/` as-is.

**Request shape** (from `VerifyEmailInputSerializer`):
```json
{
  "token": "opaque-token-from-url-param"
}
```

**Success response** (200 OK):
```json
{
  "status": "ok"
}
```

**Error response** (400 Bad Request):
```json
{
  "detail": "Verification token is invalid."
}
```
Or:
```json
{
  "detail": "Verification token has expired."
}
```

**Key findings**:
- Token is passed as JSON body, not URL parameter, to the backend. The frontend extracts `?token=...` from the URL and sends it in the POST body.
- Error codes are `token_invalid` and `token_expired` (in the DRF exception code, not the response body). The response body uses `detail` for non-field errors.
- Success returns 200, not 201 — the resource (verification) is an update to the existing user, not a creation.

**Rationale**: The endpoint is already production-ready and handles all edge cases (expired tokens auto-deleted, used tokens already deleted).

---

### 3. Passkey Registration Endpoints (WebAuthn Flow)

**Decision**: Call existing public passkey registration endpoints after user creation.

**Endpoints**:
- `POST /api/v1/auth/passkey/register/options/` — returns WebAuthn `PublicKeyCredentialCreationOptions`
- `POST /api/v1/auth/passkey/register/complete/` — submits the `AuthenticatorAttestationResponse`

**Key findings**:
- These endpoints are in `public_auth_urlpatterns` (no authentication required), which is correct for the registration flow — the user doesn't have an account yet when they start registering.
- The WebAuthn ceremony is: (1) call options endpoint to get creation options, (2) call `navigator.credentials.create()` in the browser, (3) call complete endpoint with the attestation response.
- The frontend's `PasskeyTab` component orchestrates this 3-step flow after the user account is created.

**Sequence for passkey registration flow**:
1. User fills in username + email on the form
2. User clicks "Create account" (passkey tab active)
3. Server Action: `POST /api/v1/auth/register/` with username, email, server-random-password, server-random-password-confirm
4. On success: frontend calls `POST /api/v1/auth/passkey/register/options/`
5. Browser: `navigator.credentials.create(publicKey)` → user authenticates with biometric/PIN
6. Frontend: `POST /api/v1/auth/passkey/register/complete/` with attestation
7. On success: display confirmation message

**Rationale**: Uses all existing endpoints. No backend modifications. The passkey is registered immediately after account creation, so the user's only credential is the passkey.

**Alternatives considered**: Registering the passkey BEFORE creating the user account. Rejected — the passkey endpoints need a user to associate the credential with, even if the endpoint itself is public.

---

### 4. Email Template Redesign (Design 4 Branding)

**Decision**: Update existing `users/templates/users/emails/email_verification.html` and `.txt` to match AfroUrban Design 4 visual language. Keep the same template variables (`user`, `verification_url`, `base_url`, `site_name`, `expiry_days`).

**Design 4 email requirements**:
- Dark background: `#1a1a1a` (matches `--color-dark-bg`)
- Gold CTA button: `#d4a017` background, `#1a1a1a` text for contrast
- Serif heading: `font-family: Georgia, 'Times New Roman', serif`
- AfroUrban wordmark at top
- Single-column layout, centered, max-width 600px
- Body text: sans-serif, `#cccccc` for readability on dark
- Footer: subdued `#757575` text

**HTML template changes**:
- Replace generic purple button (`#4f46e5`) with gold (`#d4a017`)
- Replace white card on gray background with dark theme
- Add AfroUrban wordmark (text-based, not image, for email client compatibility)
- Change greeting from `{{ user.email }}` to `{{ user.username }}` (per spec: the email should address the user by username)
- Keep responsive design for mobile email clients
- Use inline styles exclusively (no `<style>` blocks in some email clients; but `<style>` in `<head>` is widely supported in modern clients and keeps markup cleaner)

**Plain text template changes**:
- Add wordmark header
- Structured with clear sections
- Keep all dynamic variables identical

**Rationale**: The email is the user's first branded touchpoint after registration. A generic SaaS-looking email undermines trust. Dark-first matches the site's default theme and feels editorial rather than transactional.

**Email client testing scope**: Gmail (web + mobile), Apple Mail (desktop + iOS), Outlook (desktop web). These cover ~85% of expected audience per the spec's success criteria.

**Alternatives considered**: Using a transactional email service (SendGrid, Postmark) with Design 4 templates. Rejected for initial launch — Django's `send_mail` with HTML templates is sufficient and avoids adding a new service dependency.

---

### 5. Zod Schema Design for Registration Form

**Decision**: Zod schemas on the frontend must validate form input before submission AND validate API responses before rendering.

**Registration input schema**:
```typescript
const RegistrationInputSchema = z.object({
  username: z.string()
    .min(3, "Username must be at least 3 characters")
    .max(30, "Username must be at most 30 characters")
    .regex(/^(?!\.)(?=.*[A-Za-z])[A-Za-z0-9_.]+$/, "Username must contain at least one letter and use only letters, numbers, underscores, or dots"),
  email: z.string().email("Please enter a valid email address").max(255),
  password: z.string().min(8, "Password must be at least 8 characters"),
  password_confirm: z.string(),
  auth_method: z.enum(["passkey", "password"]),
  accepted_terms: z.literal(true, { errorMap: () => ({ message: "You must accept the community guidelines and privacy policy" }) }),
}).refine(data => data.password === data.password_confirm, {
  message: "Passwords do not match",
  path: ["password_confirm"],
});
```

**API success response schema** (from `UserOutputSerializer`):
```typescript
const RegisterSuccessSchema = z.object({
  id: z.number(),
  email: z.string().email(),
  profile: z.object({
    display_name: z.string(),
    avatar_url: z.string().nullable(),
  }),
  created_at: z.string().datetime(),
});
```

**API error response schema** (DRF field errors):
```typescript
const RegisterErrorSchema = z.record(z.string(), z.array(z.string()));
```

**Verification API schemas**:
```typescript
const VerifyEmailInputSchema = z.object({
  token: z.string().min(1, "Token is required"),
});

const VerifyEmailSuccessSchema = z.object({
  status: z.literal("ok"),
});

const VerifyEmailErrorSchema = z.object({
  detail: z.string(),
});
```

**Rationale**: Zod validates at the boundary between the untyped network and the typed application. All Django API responses are parsed through these schemas before the UI renders, ensuring the frontend never displays malformed or unexpected data.

---

### 6. Server Action Design

**Decision**: Two Server Actions handle all backend communication.

**`registerUser` Server Action** (`frontend/src/app/registration/actions.ts`):
- Accepts: `{ username, email, password, passwordConfirm, authMethod }`
- If `authMethod === "password"`: calls `POST /api/v1/auth/register/` with the user's password
- If `authMethod === "passkey"`: generates a cryptographically random 32-char password server-side, calls `POST /api/v1/auth/register/` with it, then returns success (passkey registration is handled client-side via WebAuthn API)
- Returns: structured result `{ success: boolean, data?: RegisterSuccess, errors?: Record<string, string[]> }`
- Runs on the server — the random password never reaches the client for passkey flow
- Uses `crypto.randomBytes(32).toString('base64url')` for random password generation

**`verifyEmail` Server Action** (`frontend/src/app/registration/email-verification/actions.ts`):
- Accepts: `{ token: string }`
- Calls `POST /api/v1/auth/email-verification/verify/`
- Returns: `{ success: boolean, error?: string }`
- Parses response with Zod before returning

**Rationale**: Server Actions keep the Django API URL and credentials on the server. The client only sees typed, validated results. The random password for passkey flow is generated and consumed entirely server-side.

**Alternatives considered**: Route Handlers (`/api/register`, `/api/verify-email`). Rejected — Server Actions provide better type safety and are the recommended approach for mutations in Next.js App Router per Principle VIII.

---

### 7. Component Architecture & Client Boundaries

**Decision**: `'use client'` boundaries are isolated to form-interactive components only.

| Component | Boundary | Justification |
|-----------|----------|---------------|
| `page.tsx` (registration) | RSC | Server Component shell — no interactivity |
| `RegistrationForm.tsx` | `'use client'` | Form state (`useActionState`), tab switching, validation display, form submission |
| `AuthMethodTabs.tsx` | `'use client'` | Tab click handlers, active state tracking |
| `PasskeyTab.tsx` | `'use client'` | `navigator.credentials.create()` — browser API |
| `PasswordTab.tsx` | `'use client'` | Show/hide password toggle, input state |
| `RegistrationIntro.tsx` | RSC | Static editorial content — no client state |
| `RegistrationSuccess.tsx` | RSC | Static confirmation message — no client state |
| `page.tsx` (email-verification) | RSC → `'use client'` child | Shell is RSC; token extraction from `useSearchParams()` requires client component |
| `VerificationSuccess/Error/Instructions` | RSC | Static content based on server result |

**Rationale**: Minimizing `'use client'` boundaries maximizes server rendering and reduces JavaScript bundle size. Only components that genuinely need browser APIs or React state are marked client.

---

### 8. Error Handling Strategy

**Decision**: Three-layer error handling.

1. **Client-side validation (Zod)**: Catches format errors before submission. Inline field messages.
2. **Server Action response parsing (Zod)**: Catches unexpected API response shapes. Falls back to generic "Something went wrong" message.
3. **Backend validation errors (DRF)**: Field-level errors from Django are mapped back to form fields by the Server Action and displayed inline. Non-field errors (e.g., `detail`) are displayed as a form-level banner.

**Network errors**: Caught in the Server Action's `try/catch`. Returned as `{ success: false, error: "Unable to connect. Please try again." }`.

**Passkey-specific errors**:
- User cancels WebAuthn prompt → `DOMException: NotAllowedError` → "Passkey registration was cancelled. You can try again or switch to password."
- Browser doesn't support WebAuthn → feature detection at page load → automatically switch to password tab with a note.
- Passkey registration succeeds but account creation fails → unlikely (account is created first), but handled by the Server Action returning user creation errors before passkey flow begins.

**Rationale**: Each layer handles errors at the appropriate boundary. Users always see a meaningful message, never a raw stack trace or JSON error object.