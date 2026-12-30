# Social media links in the footer: tasks

**Design document**: [design.md](design.md)
**Branch**: `feat/social-links`
**Integrations**: Azure DevOps OFF, GitHub Projects OFF, Memory Bank OFF (`.github/copilot/` does not exist in this repository).

## Phase 1: Footer links

**Status**: Completed. Built, not released.
**Progress**: 5/5 tasks complete (100%)
**Phase Started**: 2026-12-30 20:24:58 UTC+1
**Phase Completed**: 2026-12-30 20:28:31 UTC+1

The tasks run in order. The work is small and each step uses the one before, so there are no parallel groups. It was done in one sitting, so single tasks have no times of their own.

- [x] 1.0 Link to the social media profiles from the footer
  - **Relevant Documentation:**
    - `frontend/src/components/docs/AGENTS.MD` - rules for the page shell and footer
    - `frontend/src/lib/docs/architecture.md` - what the site config feeds
    - `guide/COMPONENT_GUIDE.md` - the design system's components
    - `docs/features/social-links/design.md` - requirements and decisions
  - [x] 1.1 Add `socialLinks` to `frontend/src/lib/site-config.ts`
  - [x] 1.2 Test the names, addresses and order in `page-shell.test.tsx`, and see it fail
  - [x] 1.3 Add the "Social media" nav to `SiteFooter` and `site-footer__navs` to `shell.css`, and see the test pass
  - [x] 1.4 Update the component, library and project docs
  - [x] 1.5 Run every check, look at it in a browser, and write the [completion summary](../../tasks/TASK-1.0-SOCIAL-LINKS-COMPLETION-SUMMARY.md)
