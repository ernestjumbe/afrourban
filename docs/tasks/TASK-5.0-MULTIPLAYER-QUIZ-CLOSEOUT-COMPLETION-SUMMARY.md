# TASK 5.0: Proof, load test and closeout — Completion Summary

**Feature:** [Multiplayer quiz](../features/multiplayer-quiz/design.md) · [task list](../features/multiplayer-quiz/tasks.md) (Phase 5)
**Date:** 2026-12-26

**Status:** Completed

- Browser tests play whole games with two and three people, including a reload, a removal and leaving during play. They need Django and skip in CI; the signed-out ones run there.
- PostgreSQL: 10 simultaneous joins give exactly 6 players, and simultaneous last answers finish a game once.
- Load on one MacBook with production's numbers of copies: 20 games at once, 95% of syncs under 49 ms (target 300 ms), no failures.
- Six browsers: each question opened for everyone within 37 ms (target 1 second). Logins refreshed during the game and nobody was signed out.

## Before release

1. The site owner approves the privacy text below, and staff publish it in `/cms/`.
2. Staff review published quizzes with questions of more than 25 seconds: games give 25 at most.
3. Try real phones: share the image from iOS Safari and Android Chrome, and lock a phone during a game and come back.
4. Repeat the load test on a copy of production. A result from a MacBook does not prove that the droplet copes.

**If the release is rolled back:** accounts that have played a game cannot be deleted until it is rolled forward again. The daily purge tries again by itself.

## Draft for the privacy policy (not published)

> **Playing quizzes with others.** When you join a multiplayer quiz, the other players in that game see your name, whether you have answered, and your final score and time. They do not see your answers. Before you join, the host and anyone with the link or code can see the host's name and how many people have joined. Every player who finishes can save or share an image with the names and scores of all players, and we cannot take back an image that someone has shared. The name shown is your display name, or your username if you have none.
>
> The host of a game can report a name as offensive. We then store the name as it was shown, who was reported, who reported it, the game and the time, so that our staff can review it.
