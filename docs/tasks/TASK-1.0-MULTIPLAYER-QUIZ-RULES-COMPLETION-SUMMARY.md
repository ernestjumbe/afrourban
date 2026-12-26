# TASK 1.0: Game data and rules — Completion Summary

**Feature:** [Multiplayer quiz](../features/multiplayer-quiz/design.md) · [task list](../features/multiplayer-quiz/tasks.md) (Phase 1)
**Date:** 2026-12-26

**Status:** Completed

- Games, players and name reports have their own tables, and an attempt can belong to a game. The migration only adds, apart from one constraint that now ignores games, so it works with the previous release.
- Every rule is in the `game_*` files of `apps/quizzes`. The server owns the clock; players' requests move a game forward, without a background task.
- Solo quizzes behave as before. Their existing tests changed only where the API has a new `game_code` field and more routes.
- **Found while building:** expiry and advancing had to run in a transaction of their own, or a refused request would undo them.
