# Design Critique: Account Deletion Flows

**Reviewed**: 2026-12-13, `feature/account-deletion`, implemented and not yet merged.
**Screens**: [screenshots.md](screenshots.md). The `d…` and `m…` ids below refer to that index.
**Measured against**: `guide/FRONTEND_DESIGN_SYSTEM.md`, `guide/COMPONENT_GUIDE.md`, `guide/RECIPES.md` §3.

## Resolution (2026-12-13)

All five priority recommendations are fixed. The screenshots were re-captured after the fix.

1. **Stale header (d09):** fixed. The Server Action no longer signs out; the form calls `next-auth/react` `signOut`, as the header does, and d09 now shows LOGIN.
2. **Dead ends:**
   - d13 and d14 show Log in and "Back to AfroUrban" instead of a retry button.
   - The admin-only blockers (d15, d16) have a way out and more specific copy.
   - "Hand it to someone else" is removed.
3. **Button states and accessibility:**
   - The unlocked destructive button has a terracotta tint, and the disabled one is dashed and faded.
   - Touch targets are at least 44px.
   - Field labels are 62% white (this also applies to login and registration).
   - Each organization's button has the organization's name in its accessible name.
   - Focus moves into the name field when the panel opens and returns to the button when it closes.
   - Blockers are separated by a divider.
4. **Mobile:**
   - The panel comes first below 900px (m01–m03).
   - The submit button says "Delete permanently" and no longer wraps.
   - Actions stack at full width.
5. **Cancel page:**
   - The heading is wider ("Changed your / mind?").
   - The intro copy works for every state.
   - The panel eyebrow says "Account".

The three minor findings were fixed afterwards, and the screenshots were re-captured:
- **Login hint (d10):** every invalid-credentials error now adds "Asked to delete your account? The link in your deletion email restores it." It shows for every such failure, so it reveals nothing about whether an account exists or is pending.
- **Homepage notice (d09):** it sits close to the hero and has a dismiss button. Dismissing it also removes `?notice` from the URL.
- **Warning and error colours:** warnings now have a solid terracotta left rule and cream text; errors stay red.

## Overall Impression

The flows look like AfroUrban rather than a generic settings page. The serif headings, gold trim and terracotta warnings are all on brand, and the copy explains what happens before anything is destroyed.

The biggest problems are not styling:
- After deletion the page still shows the user as signed in.
- Three states leave the user with nowhere to go.
- The destructive button looks almost the same whether it is enabled or disabled.

## Usability

| Finding | Severity | Recommendation |
| --- | --- | --- |
| **d09:** after "Delete my account" the user lands on the homepage notice, but the header still says **LOGOUT**. The Server Action's redirect renders the homepage in the same request, which still carries the old session cookie. | 🔴 Critical | Call `signOut({ redirect: false })`, return a success state, and do a full navigation from the client (`window.location.assign(...)`), as the login form already does. The next request then has no session. |
| **d13:** after a used or expired link, the panel still shows a gold **Keep my account** button. Pressing it again can only fail the same way. | 🟡 Moderate | In the error state, replace the button with "Log in" (in case the account was already restored) and a contact link. Keep the gold button only while the action can still succeed. |
| **d15 / d16:** staff and the last superuser are told what blocks them, but there is no next step ("Ask a superuser…" gives no link or name). | 🟡 Moderate | Add a secondary action, such as a contact link or "Back to the site". For the last-superuser blocker, mention that it is set in the admin. |
| **d01:** the copy says "Delete each one below, **or hand it to someone else**", but there is no way to transfer an organization. | 🟡 Moderate | Drop "or hand it to someone else" until transfer exists. |
| **m01:** on mobile the intro fills the whole first screen. The panel that says what to do starts about 1,000px down. | 🟡 Moderate | Below 900px, put the panel first or collapse the three facts into the panel. The intro's facts matter most next to the button. |
| **d10:** logging in while deletion is pending shows only "That email and password do not match an active account." Someone who just deleted their account gets no hint about the cancel email. | 🟢 Minor | Add a generic hint under the error that doesn't reveal account state, e.g. "Asked to delete your account? The link in your email restores it." |
| **d12:** after a successful cancel, the left intro still says "Your account is scheduled for deletion." | 🟢 Minor | Make the intro neutral ("Changed your mind? Your account stays as it was until the deletion date.") or switch the copy with the state. |
| **d06:** the account form has no "Keep my account" way out, unlike the organization form's "Keep it". | 🟢 Minor | Add a quiet text link back to the site, so leaving the form doesn't depend on the browser's back button. |

## Visual Hierarchy

- **What draws the eye first**: the giant "Leaving AfroUrban." heading. That is acceptable for an editorial brand, but on a page whose job is a decision it makes the action panel second. "Not just yet." in the panel is the more useful line.
- **Reading flow**: intro, then the three facts, then the panel. This works on desktop (side by side) and works against the user on mobile (see m01).
- **Emphasis problems**:
  - **Enabled and disabled destructive buttons look alike.** Disabled is a terracotta outline at 45% opacity; enabled is the same outline at full opacity, with fill only on hover (compare d02 with d04, and d06 with d07). The moment the button unlocks is barely visible. Give the enabled state a terracotta tint fill (for example `rgba(198,93,62,0.14)`) and a stronger border, so unlocking is obvious.
  - **d16:** two serif blocker headings stack with nothing separating them, so "Staff accounts…" and "You are the last superuser." read as one paragraph. Separate them with a hairline divider or small cards, as the organization rows already do.
  - **d11:** "Changed your mind?" breaks one word per line because the intro heading is capped at `9ch`. Allow about 12ch on this page, or shorten it to "Keep your account?".

## Consistency

| Element | Issue | Recommendation |
| --- | --- | --- |
| Organization delete button (m02) | "DELETE BRIXTON AFROBEAT SOCIAL" wraps to two lines, and "KEEP IT" floats below on its own. | Label the button "Delete organization" (the warning above already names it). On narrow screens, stack both buttons full width. |
| Warning and error colours (d04, d08) | The terracotta warning panel and the red `#f87171` field error sit close together, as two similar warm reds with different meanings. | Keep red for errors only, and make the warning panel's border and text lean more clearly terracotta and brown. |
| Cancel page eyebrows (d11–d14) | The eyebrow says "KEEP MY ACCOUNT" in gold, the same words as the button. | Use "ACCOUNT" in the panel, matching the settings page. |
| Homepage notice (d09) | It is gold-bordered like an info note but sits about 200px above the hero, with no way to dismiss it. | Tighten the gap to the hero and add a dismiss button that clears `?notice`. |

## Accessibility

- **Colour contrast**:
  - Body and help text (white at 56%) and the terracotta button text (`#e08a6f`) pass AA.
  - **The field labels fail.** "PASSWORD", "TYPE DELETE TO CONFIRM" and "TYPE THE ORGANIZATION NAME" are white at 45% on about `#151515`, roughly 4.0:1 at 11px. Raise them to at least 60% white (this class is shared with login and registration).
- **Touch targets**:
  - The compact "DELETE ORGANIZATION" button is 2.35rem (about 38px) tall.
  - The "KEEP IT" text button is about 32px tall.
  - Both are below 44px on mobile; give them `min-height: 2.75rem`.
- **Screen readers**: each organization row has a button with the same name, "Delete organization". Add the organization's name to the accessible name (for example `aria-label="Delete organization Lagos Night Kitchen"`).
- **Focus**: opening an organization's confirmation doesn't move focus into the name field, so keyboard users must tab to it. Focus the input when the panel opens.
- **Text readability**: line height and measure are good. The 0.84rem body text in the panel is at the lower limit for this font on mobile.

## What Works Well

- **Consequences come before commitment.** The 30-day window, the immediate sign-out and the undo link are explained before any input. The organization warning gives exact counts ("5 events immediately").
- **Typed confirmation is proportionate.** The organization name for an immediate deletion and `DELETE` for the account are friction where friction is wanted, and the name match ignores case (d04).
- **Destructive styling stays on brand.** It uses terracotta, never gold. The only gold action in these flows is the recovery action, "Keep my account".
- **Failure messages don't leak anything.** d10, d13 and d14 say nothing about whether an account exists or is pending.
- **Server errors map onto fields** ("Incorrect password." under the password, d08) rather than appearing as a generic banner.

## Priority Recommendations

1. **Fix the stale signed-in header after deletion (d09).** The user is told they are signed out while the header offers LOGOUT. Use `signOut({ redirect: false })` plus a full client navigation.
2. **Remove the dead ends (d13, d15/d16, d01 copy).** Offer only actions that can succeed: Log in or contact after a used link, a contact path for staff, and no promise of transfer.
3. **Make the destructive button's enabled state obvious, and fix the accessibility basics.** Add a tinted fill when enabled, 44px touch targets, label contrast of at least 60% white, an organization name in each button's accessible name, and focus on the name field when the panel opens.
4. **Reorder for mobile (m01, m02).** Put the panel and its action in the first screen, and stop the button labels wrapping.
5. **Polish the cancel page (d11, d12).** Widen the heading measure, make the intro copy fit success and error, and drop the eyebrow that repeats the button label.
