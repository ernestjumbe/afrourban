# Account area implementation

## Routes and Django endpoints

| Route | Reads | Writes (server actions) |
|---|---|---|
| `/account` | — | redirects to `/account/profile` |
| `/account/profile` | `GET /profiles/me/` | `updateProfile` → `PATCH /profiles/me/`; `uploadAvatar` / `removeAvatar` → `POST` (`{upload_id}`) / `DELETE /profiles/me/avatar/` |
| `/account/followers` | `GET /members/me/privacy/`, `/members/me/requests/`, and the member's own `followers/` and `following/` | the shared [member actions](../../members/actions.ts) |
| `/account/privacy` | `GET /members/me/privacy/`, `/members/me/blocked/` | `updatePrivacy` → `PATCH /members/me/privacy/`; unblock |
| `/account/quizzes` | `GET /quizzes/bookmarks/?page=N` | the [quiz actions](../../quizzes/actions.ts): `bookmarkQuizAction` / `removeQuizBookmarkAction` → `POST` / `DELETE /quizzes/{id}/bookmark/` |
| `/account/events` | `GET /events/bookmarks/?when=upcoming&page=N` and `?when=past&page=N` | the [bookmark actions](../../events/actions.ts): `bookmarkAction` / `removeBookmarkAction` → `POST` / `DELETE /events/{id}/bookmark/` |
| `/account/hosting` | `GET /events/mine/?when=upcoming&page=N` and `?when=past&page=N` | — |
| `/account/hosting/new` | `GET /events/addresses/`, `GET /organizations/?owner_scope=mine` (every page), and the two searches as the host types | `createEvent` → `POST /events/`, then redirect to the edit page with `?created=1` |
| `/account/hosting/[eventId]/edit` | `GET /events/{id}/`, `GET /events/addresses/` | `updateEvent` → `PATCH /events/{id}/`; `uploadCover` / `removeCover` → `/events/{id}/cover/` (`{upload_id}`) |
| `/account/brand-spaces` | `GET /organizations/?owner_scope=mine&page=N` | — |
| `/account/brand-spaces/new` | `GET /places/?search=` and `POST /places/addresses/` as the owner types | `createOrganization` → `POST /organizations/`, then redirect to the edit page with `?created=1` |
| `/account/brand-spaces/[id]/edit` | `GET /organizations/{id}/`, `GET /places/?search=`, `POST /places/addresses/` | `updateOrganization` → `PATCH`; `uploadLogo` / `removeLogo` → `/logo/` (`{upload_id}`); `uploadCover` / `removeCover` → `/cover/` (`{upload_id}`) |
| `/account/settings` | session username | `changeUsername` → `PATCH /auth/username/`; `changePassword` → `POST /auth/password/change/` |

Paths are relative to `API_URL`, which ends in `/api/v1`.

## Behaviour worth knowing

- **Profile 404:** a user without a profile sees "Your profile isn't set up yet" rather than an error page.
- **Date of birth:** set once. When Django has one, the form shows it as text and does not send the field. Without one, the field says that the profile stays private until then; an empty field is not sent. The rules, 13 years included, are in [date-of-birth.ts](../../../lib/date-of-birth.ts).
- **Privacy form:** saved with `onSubmit` and a transition instead of `action`, because React would clear the checkboxes after an action. The private switch is locked under 18, with the reason beside it.
- **Own username:** the followers and privacy pages take it from the privacy endpoint. The session can hold an old one after a change in another browser.
- **Saved events:** each list has its own page number (`upcoming`, `past`), and one can fail while the other shows. The bookmark actions do not call `revalidatePath`, and `BookmarkButton` gets no `refreshes` here, because either would take a removed row away before a wrong press can be undone. When an action also renews the session cookie, Next.js may load the page again and the row goes at once. That is rare and accepted. The page also says that changes are told in the notifications, and links to [`/notifications`](../../notifications/docs/implementation.md).
- **Saved quizzes:** one list, with the member's best score or "not finished" in each row. It follows the same rules as saved events: no `revalidatePath` and no `refreshes`, so that a removed row stays until the page is loaded again. A quiz that staff unpublish leaves the list, and comes back when it is published again.
- **Event form:** [`EventForm`](../hosting/_components/EventForm.tsx) creates and edits. `parseEventForm` checks details and location apart and joins the errors, so that everything wrong shows at once. `eventFieldErrors` puts Django's field names, such as `location.street`, under the fields of the form.
- **Host:** asked only when the user owns a Brand Space, and final. When the Brand Spaces cannot all be loaded the page says so, because the event would otherwise belong to the person for good.
- **Event times:** the fields hold the clock at the event. At a place that is the time of the town. For an online event the host picks a zone, and a new event starts with that of the browser, which is known only after the page has loaded. A zone the browser uses but the server does not list is added to the choices.
- **Saving an event:** `changesOf` leaves the times out when neither they nor the zone changed: a time that occurs twice when the clocks go back would otherwise move. It also sends the saved `state` back, which the form does not show, or the location would count as changed and people would be told. With a new town or zone it sends both local times, so 18:00 stays 18:00.
- **Result of a form:** the event and Brand Space forms are long, so `FormMessage` stands just above the button. `useFormResult` (`src/components/account/use-form-result.ts`) moves the focus to the first field with `aria-invalid`, or back to the button, which loses it while it is disabled.
- **Words:** people see "Brand Space", always with both capitals, also inside a sentence. Code and the API say "organization", and older frontend code also says "business". Addresses say `brand-spaces`. The plain word "business" stays only in the texts listed in the [design](../../../../../docs/features/brand-space-rename/design.md) (FR-6).
- **Menu:** `AccountNav` is one row that scrolls sideways when it does not fit, with the current link in the middle.
- **Used addresses:** if they do not load, the form opens without them.
- **Ownership:** the organization edit page calls `notFound()` when `owner_id` is not the session user, or on 403/404. Update, upload and remove actions re-fetch the organization and check the owner before mutating.
- **Online-only organizations:** the town and address fields are hidden (not removed) and sent as `null`; physical organizations require both here. The API itself takes an organization without a place.
- **Find the address:** [`AddressFields`](../../../components/address/AddressFields.tsx) is shared by the Brand Space and event forms. Choosing a suggestion fills in street, postcode, town and hidden coordinates. The fields are controlled, because React resets the others after an action. A change to street, postcode or town by hand clears the coordinates, which are only for the map link. A building without a street puts its name in the street field of a Brand Space. The event form has a venue field: it keeps a venue that was typed by hand when the chosen address has none, and changing the venue keeps the coordinates. Only the event form gets the addresses used before. `PlacePicker` keeps its own text, so a chosen address gives it a new `key`.
- **Whole address:** Django still sends `physical_address`. The form never does. An organization from before the street was separate gets its old lines in the street field, joined with commas. Django's errors about `physical_address` are shown on the street.
- **Town field:** [`PlacePicker`](../../../components/address/PlacePicker.tsx) is an ARIA combobox over the `searchPlaces` server action. It waits 250 ms after typing and ignores late answers. The arrow keys mark a choice, and Enter or Tab takes the marked one. A choice is marked by itself only when it is the only one. Typing again clears `place_id`. `place_label` is only sent back so the text survives an error; it never goes to Django.
- **Missing town:** `needsTown` decides when `TownPrompt` shows, on the organizations list and on the Brand Space page. It is off when `place` is missing from the response, as it is from an API release before places.
- **Address and town:** `organizationAddress` shows town and postcode once: "1 High Street, Leeds" names the town, "12 Leeds Road" does not. Lists only get `physical_address`, so there the postcode has its own line. `mapUrl` uses the coordinates when there are any, and the address otherwise.
- **Form values after errors:** React 19 resets forms after an action, so organization and username actions echo submitted values (`values`) and the profile form uses controlled inputs. Password fields always clear and passwords never appear in returned state.
- **Username cooldown:** Django's `cooldown_active` message is rewritten with a readable UTC date and shown on the `username` field.
- **Images:** the file never passes through a server action. `ImageUploadField` checks type and size (JPEG, PNG or WebP, up to 10 MB), then:
  1. `startImageUpload` asks Django for an upload ID and a signed address.
  2. `sendImage` sends the file from the browser to that address and reports progress.
  3. `uploadAvatar`, `uploadLogo` or `uploadCover` gets only the upload ID. `waitForImage` waits up to 20 seconds for the resized files, and then the action attaches the upload.
- **Slow images:** when the 20 seconds run out, the action answers `pending: true`. The field keeps the ID, and pressing Upload checks again without sending the file again. After any other failure the ID is forgotten but the file stays chosen.
- **Progress:** one `role="status"` line that is always in the page. The percentage is `aria-hidden`, or a screen reader would read out every step.
- **Small images:** the list of Brand Spaces shows `logo_small_url`, and the header of a Brand Space offers both covers with `srcSet`. The small address is `null` for an image from before resizing; then the large one is used.
- **Media URLs:** Django builds absolute media URLs from the server-to-server request host (in Docker, `http://backend:8000/media/…`). Pages pass every avatar, logo and cover URL through `publicMediaUrl` (`src/lib/api/media.ts`), which turns Django-hosted media into `/media/…`, served by the proxy route `src/app/media/[...path]/route.ts`. Other origins are left unchanged.
- **Select after errors:** React applies a `<select>`'s `defaultValue` only on mount, so the selects of the organization and event forms are keyed by a submission counter and remount after each action. Use `defaultValue` there: with `value` the reset shows the first choice.
- **Username after a change:** the render that follows `changeUsername` still reads the old session cookie, so `UsernameForm` shows the username returned by the action until the next request.

## Tests

- Unit: `frontend/tests/unit/account/{profile,organizations,hosting,settings}/` (schemas, actions with `django-client` mocked, form components) and `tests/unit/account/account-nav.test.tsx`.
- End-to-end: `frontend/tests/e2e/account-*.spec.ts`.
