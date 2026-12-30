# Component orientation

This directory contains shared editorial chrome and the homepage's content-only presentation modules.

## Quick reference

- Stack: React 19, Next.js Link/Image, Tailwind CSS 4, CSS tokens, lucide-react.
- Entrypoints: [PageShell](../page-shell.tsx), [SiteNavigation](../site-navigation.tsx), [SearchModal](../search-modal.tsx).
- Patterns: props for content/theme data, client state for interactions, server-composed route children.

## Structure

- `page-shell.tsx`: skip link, header, main landmark, and private footer.
- `site-navigation.tsx`: main menu, phone menu, search and theme buttons, and login links (Account link and log out buttons when signed in).
- `notification-bell.tsx`: link to `/notifications` with the number of unread ones ([how it asks](../../app/notifications/docs/implementation.md)).
- `account/`: shared building blocks for `/account` pages: `IdentityHeader` (cover, avatar or logo, name), `AccountSection`, `ImageUploadField` (client; preview, check, upload straight to the storage with progress, confirm-remove; it needs the image `kind` and shows the size limit itself, see [the account notes](../../app/account/docs/implementation.md)), `SubmitButton` (client; `useFormStatus`), `FormMessage`, `FieldError`, `FormField` (label, hint and error around one field, with `describedBy`). Import from `@/components/account`. Images use plain `<img>` because media comes from the Django host and previews are `blob:` URLs.
- `address/`: `PlacePicker` (a town from the standard list), `AddressPicker` ("Find the address"), `AddressFields` (the search with the fields that a choice fills in, for Brand Spaces and events), their schemas and the server actions `searchPlaces` and `searchAddresses`. Both fields get their keyboard, timing and late-answer rules from `useCombobox`. Change those rules only there.
- `members/`: `MemberRow`, `FollowButton`, `CopyLink` and `PeopleSection` ([how they work](../../app/members/docs/implementation.md)).
- `bookmark-button.tsx`: `BookmarkToggle` (client), everything the event and quiz bookmark buttons do. Use the wrappers `BookmarkButton` and `QuizBookmarkButton` of the routes, which pass the server actions and the name of the list.
- `auth/auth-method-tabs.tsx`: Passkey/Password tab switcher shared by registration and login.
- `search-modal.tsx`: full-screen `<dialog>` with the search fields. It is a GET form to [`/search`](../../app/search/docs/AGENTS.MD) and closes when it is sent.
- `search-fields.tsx`: "Search for", place, When and the from and to dates, shared by the dialog and the results page. The dates show only for "Choose dates", with CSS alone.
- `collapsible-form.tsx`: `CollapsibleForm` (client) makes the form above results one button on a phone, for `/search` and `/quizzes`. Its styles are in `styles/list.css`.
- `use-theme.ts` and `logo.tsx`: current theme and switch, and the logo in both themes.
- `home-hero.tsx`, `topic-cloth.tsx`, `home-events.tsx`, `home-sections.tsx`, `home-band.tsx` and `home-notice.tsx`: homepage-specific presentation accepting content props.
- `list-page.tsx`: `ListPage`, `ListIntro` and `ListSignIn` for the quizzes, events and Brand Spaces lists and the search results. `empty` replaces the text shown when nothing matches, and `action` is a link beside the heading. `PageLinks` is the previous and next part on its own. Each route has its own cloth in `_components/`; topic colours come from [topics.ts](../../lib/topics.ts).
- `empty-page.tsx`: sections with nothing published yet, and the 404 page.

## Documentation

- [Frontend architecture](../../../docs/architecture.md)
- [App composition](../../app/docs/architecture.md)
- [Design system](../../../../guide/FRONTEND_DESIGN_SYSTEM.md)
- [Component guide](../../../../guide/COMPONENT_GUIDE.md)
- [Page recipes](../../../../guide/RECIPES.md)

## Key concepts

- PageShell is installed once by the root layout; routes supply its children. It reads `useSession()` and must render inside `SessionProvider`.
- The theme is `data-theme` on `<html>`. Dark is the default; the choice is kept in `localStorage`. Colours come from CSS tokens, so components do not need to know the theme.
- Menu items, tagline and footer links originate in [site-config.ts](../../lib/site-config.ts), while homepage copy belongs to its route.
- The search dialog sends nothing to Django itself: it opens `/search`, and that page asks on the server. Escape and the close button close it.
- `AddressPicker` only suggests. Forms must work when it says that search is not available, so keep every address field visible. The browser never calls the address service, and the typed text is never logged or sent with the form.
- The credits under `AddressPicker` and in the footer are required by Geoapify and by the licence of OpenStreetMap. The list opens below the credits, so they stay in sight.
- The footer credits GeoNames for the place names, with a link to the licence. CC BY 4.0 requires it, so keep it.
- The footer links to our social media profiles (`socialLinks` in site-config.ts) in words, not icons, like every other link in it. Add a network only when there is a real profile.
- The footer has no newsletter form until there is a mailing list. There is no stories section yet (a deliberate deviation from spec 011 FR-008).
- The gold trim (`data-testid="page-shell-trim"`) is pinned inside the fixed header in `site-navigation.tsx`; the theme toggle floats bottom-right.
