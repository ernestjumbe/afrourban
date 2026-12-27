# TASK 5.0: Bell, notifications, games and search — Completion Summary

**Feature:** [Member profiles](../features/member-profiles/design.md) · [task list](../features/member-profiles/tasks.md) (Phase 5)
**Date:** 2026-12-26

**Status:** Completed

- The header has a bell with the number of unread notifications. It asks once a minute while the tab is visible, and never during a game. Its request cannot refresh the login: with an expired one it keeps the last number.
- `/notifications` lists invites, requests and followers with their actions. It marks them as read after it has appeared.
- The host can invite followers from the lobby, and players can follow each other after a game. Everything goes through the game's request queue, now also the story image.
- Search finds people by name or username.
- **Played in a browser** with two accounts: follow, invite, bell, join from the notification, play and follow. Looked at in both themes, on a phone (also 320 pixels wide) and a wide screen, with a name of 100 characters.
- **Decided while building:** `/notifications` does not use `ListPage`, because the list has to stay after its last request is answered. The follow section is left out when the player already follows everyone.
