# Component orientation

This directory contains shared editorial chrome and the homepage's content-only presentation modules.

## Quick reference

- Stack: React 19, Next.js Link/Image, Tailwind CSS 4, CSS tokens, lucide-react.
- Entrypoints: [PageShell](../page-shell.tsx), [SiteNavigation](../site-navigation.tsx), [SearchModal](../search-modal.tsx).
- Patterns: props for content/theme data, client state for interactions, server-composed route children.

## Structure

- `page-shell.tsx`: theme state, decorative framing, skip link, main landmark, and private footer.
- `site-navigation.tsx`: category links, mobile menu, search controls, and login links (Account link and logout buttons when signed in).
- `account/`: shared building blocks for `/account` pages: `IdentityHeader` (RECIPES §5 cover + overlapping avatar/logo), `AccountSection`, `ImageUploadField` (client; preview, validate, upload, confirm-remove), `SubmitButton` (client; `useFormStatus`), `FormMessage`, `FieldError`. Import from `@/components/account`. Images use plain `<img>` because media comes from the Django host and previews are `blob:` URLs.
- `auth/auth-method-tabs.tsx`: Passkey/Password tab switcher shared by registration and login.
- `search-modal.tsx`: local query state and dismissible search-entry overlay.
- `home-hero.tsx` and `home-empty-state.tsx`: homepage-specific presentation accepting content props.

## Documentation

- [Frontend architecture](../../../docs/architecture.md)
- [App composition](../../app/docs/architecture.md)
- [Design system](../../../../guide/FRONTEND_DESIGN_SYSTEM.md)
- [Component guide](../../../../guide/COMPONENT_GUIDE.md)
- [Page recipes](../../../../guide/RECIPES.md)

## Key concepts

- PageShell is installed once by the root layout; routes supply its children. It reads `useSession()` and must render inside `SessionProvider`.
- Theme starts dark and toggles in component state; it has no persistence.
- Shared theme classes and navigation originate in [site-config.ts](../../lib/site-config.ts), while homepage copy belongs to its route.
- Search accepts text and closes by button, backdrop, or Escape in its input; it performs no search request.
- Newsletter submission has no service integration, social URLs are placeholders, and category links point at routes that 404 until built (a deliberate deviation from spec 011 FR-008).
- The gold trim (`data-testid="page-shell-trim"`) is pinned inside the fixed header in `site-navigation.tsx`; the theme toggle floats bottom-right.
