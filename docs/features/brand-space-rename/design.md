# Brand Space Rename Design

**Feature directory**: `docs/features/brand-space-rename/`
**Status**: Built on 2026-12-28, not released. See the [task list](tasks.md).
**Last Updated**: 2026-12-28
**Scope**: visible text and page addresses in `frontend/src/`; messages, admin labels and sample text in
`backend/apps/{organizations,events,images,legal}/`; design guide and docs

## 1. Introduction / Overview

**Context.** The feature where people list a shop, salon, crew or community has two names today. People
read "business", while addresses such as `/account/organizations`, the Django admin and the code say
"organization". Neither suits everything on the list: a dance crew or an online community is not a
business. The product owner wants one name: **Brand Space**.

Nothing has been deployed to production, so page addresses can change now without redirects.

**Goal.** Everyone who uses the site, staff included, sees "Brand Space" as the name of this feature,
in the text and in the address bar. Nothing works differently.

### Decisions made with the product owner (2026-12-28)

| Question | Decision |
| --- | --- |
| How deep | Visible words and web addresses. The code, API and database keep "organization". |
| Capitals | Always "Brand Space" and "Brand Spaces", also in the middle of a sentence. |
| Plain word "business" | Stays in a few descriptions that explain who a Brand Space is for (FR-6). |
| Django admin | Renamed too. |

### Choices made in this design (say so if you disagree)

| Topic | Choice |
| --- | --- |
| Addresses | `/brand-spaces`, `/brand-spaces/[id]`, `/account/brand-spaces`, `/search?type=brand-spaces` |
| Old addresses | Give the normal "not found" page. No redirects. |
| "Kind of business" on the page of one item | Becomes "Kind", the word the filter form already uses |
| File, variable and component names | Keep `business` and `organization`, except the route folders, which decide the address |

## 2. Goals

1. No page, message, share image or admin screen uses "business" or "organization" as the name of the feature.
2. No page address contains `businesses` or `organizations`.
3. The API paths, API field names, API values and database tables are the same as before.
4. The change has no effect on what anyone can do or see.

## 3. User Stories

- As a **visitor**, I want one clear name in the menu, the page and the address, so that I know I am in the right place.
- As an **owner of a salon, crew or community**, I want a name that fits what I run, so that I feel the page is for me.
- As a **member who shares a link**, I want the preview to use the same name as the site.
- As a **staff member**, I want the admin to use the word members use, so that I understand their questions.

## 4. Functional Requirements

### The name

- **FR-1** The name is "Brand Space", plural "Brand Spaces". Both words always start with a capital.
- **FR-2** Possessives and articles are normal English: "your Brand Spaces", "a Brand Space", "this Brand Space".
- **FR-3** Never change the case of the name in code. Two places use `toLowerCase()` on `TYPE_NAMES`
  today: `search/page.tsx` ("No … found") and `search/_components/ResultSections.tsx` ("See all 5 …").
  They must give "No Brand Spaces found." and "See all 5 Brand Spaces", while the other types stay in
  lower case: "No events found."
- **FR-4** `describeSearch()` in `search/_lib/params.ts` prints the type **values** as words. With the new
  value it would say "Events and brand-spaces in Ghana". It must say "Events and Brand Spaces in Ghana",
  and "Brand Spaces in Ghana" when only that type is chosen.
- **FR-5** Keep the words of each type in one map next to `SEARCH_TYPES`: a name for headings, and a name for
  use inside a sentence. FR-3 and FR-4 both use it, instead of changing text with `toLowerCase()`.

### Where the plain word "business" stays

- **FR-6** Only these texts may say "business":

| Place | Text |
| --- | --- |
| `/brand-spaces` intro | "Brand Spaces for African-owned and African-inspired businesses, crews and communities, from A to Z in each row." |
| `/brand-spaces` with nothing listed | "No Brand Spaces are listed yet. If you run a business, crew or community, you can add it now." |
| Share text of the list | "Brand Spaces for African-owned and African-inspired businesses, wherever they are." |
| Share text of one, when it cannot be loaded | "The Brand Space of an African-owned or African-inspired business on AfroUrban." |
| Share text of the "add" page | "Give your business, crew or community a Brand Space on AfroUrban, from any country." |
| Homepage band | "Events and businesses from every country are welcome here, listed by the people who run them." (no change) |
| Event category | "Business and networking" (no change: it is a kind of event) |

### Text in the frontend

- **FR-7** Change these texts. Every other visible use of the old names follows the same pattern.

| Where | Now | New |
| --- | --- | --- |
| Main menu, homepage section, search type, list title | Businesses | Brand Spaces |
| Account menu, list title and its share text | Your businesses | Your Brand Spaces |
| Site description, homepage hero | …events to go to and businesses to visit… | …events to go to and Brand Spaces to visit… |
| Links and titles for adding | Add your business / Add a business | Add your Brand Space / Add a Brand Space |
| Button in the form | Add business | Add Brand Space |
| Back links | All businesses / All your businesses | All Brand Spaces / All your Brand Spaces |
| Page of one | Kind of business | Kind |
| Page of one, owner's button | Edit this business | Edit this Brand Space |
| After adding or saving | Business added. … / Business saved. | Brand Space added. … / Brand Space saved. |
| Not found, not the owner | This business could not be found. / Only the owner can change this business. | This Brand Space could not be found. / Only the owner can change this Brand Space. |
| Address missing | …or mark the business as online only. | …or mark the Brand Space as online only. |
| Filter with no result | No business matches "…" / There are no businesses in Shops yet. | No Brand Space matches "…" / There are no Brand Spaces in Shops yet. |
| Empty account list | You haven't added a business yet. | You haven't added a Brand Space yet. |
| Hosting | …for yourself or for a business you own. | …for yourself or for a Brand Space you own. |
| Deleting | Delete business / Type the business name / You still own businesses. | Delete Brand Space / Type the Brand Space name / You still own Brand Spaces. |
| Login, registration | …look after your business. / …add your own business. | …look after your Brand Space. / …add your own Brand Space. |
| Search | …events, businesses, quizzes and people… | …events, Brand Spaces, quizzes and people… |

- **FR-8** Text that only a screen reader announces changes too: `aria-label` on the filter form, the search
  form, the page links and the delete button.
- **FR-9** `lib/share/pages.ts`: titles, descriptions, `headline` and `action` use the new name. The words on
  the images come from here, so the images change with them.

### Addresses in the frontend

- **FR-10** Move the route folders. Next.js makes the address from the folder name.

| Folder now | New | Address |
| --- | --- | --- |
| `app/businesses/` | `app/brand-spaces/` | `/brand-spaces`, `/brand-spaces/12` |
| `app/account/organizations/` | `app/account/brand-spaces/` | `/account/brand-spaces`, `…/new`, `…/12/edit` |
| `app/og/businesses/` | `app/og/brand-spaces/` | `/og/brand-spaces/12.png` |

- **FR-11** Update every link, `redirect()`, `revalidatePath()`, `callbackUrl`, form `action` and import that
  names an old folder or address. A wrong `revalidatePath()` gives no error: the page just shows old data.
- **FR-12** Rename the keys in `SHARE_PAGES`, because each key is an image address (`/og/<key>.png`):
  `businesses` → `brand-spaces`, `business` → `brand-space`, `organizations` → `your-brand-spaces`,
  `new-organization` → `new-brand-space`, `edit-organization` → `edit-brand-space`.
- **FR-13** The search type value `businesses` becomes `brand-spaces`. The old value counts as "all types", as
  any unknown value does today.
- **FR-14** The link that asks an owner for a town ends in `#organization-edit-place`, which shows in the
  address bar. Change the ID prefix in `OrganizationForm.tsx` and the link in `TownPrompt.tsx` **together**,
  to `#brand-space-edit-place`.

### Text from Django

- **FR-15** These messages reach people through the frontend or admin, and must use the new name:
  - `organizations/services.py`: `DUPLICATE_NAME_ERROR`, `CONFIRM_NAME_MISMATCH_ERROR`,
    `PHYSICAL_ADDRESS_REQUIRED_ERROR`, and the same sentence in `Organization.clean()`: "Physical address is
    required for Brand Spaces with a physical presence."
  - `organizations/permissions.py`: both `message` texts
  - `events/services.py`: `ORGANIZATION_CREATE_PERMISSION_ERROR`, `ORGANIZATION_NOT_FOUND_ERROR`
- **FR-16** Error codes, such as `owns_organizations`, do not change.

### Django admin

- **FR-17** `Organization` is called "Brand Space" / "Brand Spaces" (`verbose_name`, `verbose_name_plural`),
  and the app heading is "Brand Spaces" (`OrganizationsConfig.verbose_name`).
- **FR-18** `organization_type` is labelled "type", and `Event.organization` is labelled "Brand Space". Help
  texts shown in the admin for these two models use the new name.
- **FR-19** The event list shows "organization" or "person" from `Event.organizer_type`. The API returns the
  same value, so do not change the property. Add a display method in `events/admin.py` that shows
  "Brand Space" or "Person".
- **FR-20** In `images/kinds.py`, "Business logo" and "Business cover" become "Brand Space logo" and
  "Brand Space cover". The stored values `organization_logo` and `organization_cover` stay.
- **FR-21** Commit the migrations these labels need, in `organizations`, `events` and `images`. They may not
  run any SQL on a table (section 7).

### Legal text

- **FR-22** The sample Terms and Privacy text in `legal/seeds.py` says "Brand Space" for "organization" and "business".
- **FR-23** The privacy texts waiting to be published say "business" too. Change them in
  `docs/features/address-search/launch.md` (section 4) and `docs/features/image-uploads/launch.md` (section 1).
  Leave the message to Geoapify in the first file: it is a record of what was written.

### Guides and docs

- **FR-24** `guide/FRONTEND_DESIGN_SYSTEM.md` says "Sentence case everywhere". Add the exception: "Brand Space"
  is a name and always has capitals. Update the uses in `COMPONENT_GUIDE.md` and `RECIPES.md`.
- **FR-25** Replace the "Words" rule in the account `implementation.md`: people see "Brand Space"; code and the
  API say "organization" (older frontend code also says "business"). Put the same line in `AGENTS.md` under "Key concepts".
- **FR-26** Update names, paths and addresses in the current docs: `docs/features.md`, `frontend/docs/`, the route
  docs, the backend app docs and `infra/docs/deployment.md`. Old designs, task lists and completion
  summaries are history and stay as they are.
- **FR-27** Regenerate the two OpenAPI files. Only description text may differ.

## 5. Non-Goals (Out of Scope)

- Renaming the Django app, models, tables, API paths, API fields, log events or CSS classes.
- Renaming variables, types, components or files that nobody sees.
- Redirects from the old addresses.
- New features, new fields, or changes to the list of kinds and types.
- Changing names or descriptions that people or the seed data wrote for a single Brand Space.
- Changing legal pages already published in a local database. Edit them in `/cms/` or start with a new database.

## 6. Design Considerations

- **Header.** "Brand Spaces" is a little wider than "Businesses", and header links never wrap. The menu
  replaces them below 900px, so check 900 to 1000px, signed in, where there are most links. If it does
  not fit, raise the breakpoint. Do not shorten the name.
- **Account menu and buttons.** "Your Brand Spaces" and "Add your Brand Space" are longer. Check them at 375px.
- **Share images.** Check that the longer titles still fit on the images.
- Both themes stay as they are: no colours or layout change.

## 7. Technical Considerations

- **Start point.** `feat/image-uploads` changes the same files and is not merged yet. Start from it, or from
  `main` after it is merged.
- **Use `git mv`** for the folders, so that the history of each file stays easy to follow.
- **Do not search and replace blindly.** `organization` is right in API paths (`/organizations/`), field names
  (`organization_type`) and `autoComplete="organization"`, which is a browser standard.
- **Migrations.** `verbose_name`, `help_text` and `choices` exist only in Django. Changing them needs a
  migration, because CI runs `makemigrations --check`, but no SQL. They are safe with the previous release.
- **Permission names.** Django writes "Can add organization" once, when it makes the table. A new database
  gets the new words; an existing local one keeps the old. Nothing depends on them.
- **Private rows in the admin.** `HidePrivateRelationsMixin` uses the names of bookmarks and notifications, not
  of organizations, so it still works. `common/tests/test_admin.py` has the old label in its example data.
- **Stale route types.** After moving folders, delete `frontend/.next` if TypeScript reports old routes.

### Critical files

| File | Why |
| --- | --- |
| `frontend/src/lib/site-config.ts`, `app/account/_lib/sections.ts` | Menus |
| `frontend/src/lib/share/pages.ts` | Share text and image addresses |
| `frontend/src/app/search/_lib/params.ts`, `_components/TypeFilter.tsx`, `_components/ResultSections.tsx`, `page.tsx` | Type value and the words of each type |
| `frontend/src/app/businesses/**`, `app/account/organizations/**`, `app/og/businesses/**` | Folders to move, and most of the text |
| `frontend/src/app/settings/account/_components/*`, `app/account/hosting/**` | Deleting and hosting |
| `backend/apps/organizations/{models,services,permissions,apps}.py`, `apps/events/{models,services,admin}.py`, `apps/images/kinds.py`, `apps/legal/seeds.py` | Messages, admin labels, sample text |

### Verification

1. **Search for leftovers.** Look for `business` and `organi[sz]ation`, ignoring case, in `frontend/src` and
   `backend/apps`. Every visible hit must be in the FR-6 table. Search for `/businesses` and
   `/account/organizations` in `frontend/`: no hits.
2. **Frontend checks**, from `frontend/`: `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`,
   `npm run test:e2e`. Change the expected text and addresses in existing tests. Add tests for:
   - "No Brand Spaces found." and "No events found." (FR-3)
   - "Events and Brand Spaces in Ghana" (FR-4)
   - `?type=businesses` shows all types (FR-13)
   - the town link matches an ID that is in the form (FR-14)
3. **Backend checks**: `task test:backend`, `task lint:backend`, `task typecheck:backend`, and
   `makemigrations --check --dry-run`. Run `sqlmigrate` for each new migration: it must show no SQL that changes a table.
4. **In the browser**, with the local stack: add a Brand Space, add a logo, find it in search, open it signed
   out, host an event for it, then delete it. Read every page and message on the way. Check both themes,
   375px, 900px and 1000px, one share image of each kind, and the Django admin.
5. **Old addresses**: `/businesses` and `/account/organizations` show "not found".

### Learned while planning and building (2026-12-28)

1. **The three migrations are made in one step.** `makemigrations events` also writes the waiting changes of the apps it depends on. `sqlmigrate` on PostgreSQL shows only `(no-op)`.
2. **Tests that repeat Django's messages pass with old text too.** Change them by hand.
3. **`TYPE_NAMES` moved to `search/_lib/params.ts`** and has two names for each type: `heading` and `inSentence` (FR-5).
4. **The header fits from 900px**, so the breakpoint in `shell.css` did not change.
5. **`legal.spec.ts` has a test that expects 404 for `/legal/privacy`.** It is written for a run without Django, as in CI, and fails against a backend that has legal pages. The rename did not cause it.
6. **Two uses of "organization" stay where only few people can see them:** the 404 answer of the API, which the frontend replaces with its own text, and the name of the database constraint, which the admin shows when staff save a second Brand Space with the same name for one owner. A new text for the constraint would make Django build it again on the table, which FR-21 forbids.

## 8. Success Metrics

- The search in verification step 1 finds no use outside the FR-6 table.
- All checks pass, and the only difference in the OpenAPI files is description text.
- The product owner reads through the main pages and finds no old name.

## 9. Open Questions

None block the work. Two to settle before release:

1. The privacy texts in FR-23 have not had a legal review. "Brand Space" may need a one-line explanation in the Terms.
2. Has anyone checked that "Brand Space" is free to use as a product name in the countries you launch in?
