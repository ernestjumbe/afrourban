# Social media links in the footer: design

**Status**: Approved 2026-12-30.
**Last Updated**: 2026-12-30
**Tasks**: [tasks.md](tasks.md)

## 1. Overview

AfroUrban has profiles on five networks, but the site linked to none of them. The footer of every page now links to all five.

## 2. Goals

- A visitor can reach every AfroUrban profile from any page.
- The addresses are in one place in the code.

## 3. User stories

- As a visitor, I want to find AfroUrban on the network I use, so that I can follow it there.
- As a screen reader user, I want the links to say which network they open.

## 4. Requirements

1. The footer links to these profiles, in this order:

   | Name | Address |
   | --- | --- |
   | Instagram | `https://www.instagram.com/afrourbandk` |
   | TikTok | `https://www.tiktok.com/@afrourban` |
   | Facebook | `https://www.facebook.com/afrourbandk` |
   | YouTube | `https://www.youtube.com/@afrourban6151` |
   | X | `https://x.com/afrourbanco` |

2. The links are under the main footer links, in their own `<nav aria-label="Social media">`.
3. They look like the other footer links: at least 44px high, with the same hover colour. They wrap on phones and work in both themes.
4. They open in the same tab, like the other external links in the footer.
5. They show whether or not events and Brand Spaces are switched on.

## 5. Not included

Icons, follower counts, embeds, share buttons, click tracking, links in emails, and a CMS setting for the addresses.

## 6. Words, not icons

- Every other footer link is a word, so these look the same.
- `lucide-react`, the icon library we use, has no icons for these brands. Icons would mean keeping five logos ourselves, each with its own brand rules.
- Words are clear without a hidden label, and use the existing colours in both themes.

## 7. How it works

`socialLinks` in `frontend/src/lib/site-config.ts` holds the names and addresses. `SiteFooter` in `frontend/src/components/page-shell.tsx` lists them as plain links with the class `site-footer__links`. `site-footer__navs` in `shell.css` puts the two lists under each other.

To add or change a profile, edit `socialLinks` and the test in `frontend/tests/unit/components/page-shell.test.tsx`.

## 8. Success

All five links work from any page. Clicks are not measured, because the site does not track them.

## 9. Open questions

None.
