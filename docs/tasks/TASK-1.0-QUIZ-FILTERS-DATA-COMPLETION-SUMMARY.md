# TASK 1.0: Tags, countries and regions: Completion Summary

**Feature:** [Quiz filters and tags](../features/quiz-filters/design.md) · [task list](../features/quiz-filters/tasks.md) (Phase 1)
**Date:** 2026-12-29

**Status:** Completed

## What was built

- `places.Region`, a tree of 28 regions, and `Country.region`. `regions_load` reads [regions.json](../../backend/apps/places/data/regions.json) on every run of `places_load`.
- `kind`, `colour`, `position` and `is_default` on `quizzes.Tag`, with three database rules. `countries` and `regions` on `quizzes.Quiz`.
- Migration `0005` gives existing tags a kind, creates "General" and the six periods, and gives "General" to published quizzes without a topic.

## Decisions

- `region_codes_within` walks the tree in Python after one query, so it works for any depth.
- Regions are read-only in the Django admin, because the next load would undo a change.
- Going back over `0005` does nothing. Staff may have used the new tags by then.
- Tests that count tags use a new `no_tags` fixture, because every test database now starts with seven tags.

## Checks

- Backend tests, Ruff, mypy and `makemigrations --check` pass.
