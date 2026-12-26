# TASK 4.0: Story image — Completion Summary

**Feature:** [Multiplayer quiz](../features/multiplayer-quiz/design.md) · [task list](../features/multiplayer-quiz/tasks.md) (Phase 4)
**Date:** 2026-12-26

**Status:** Completed

- Players who finished get a private 1080 by 1920 image, with "Share image" where the browser can and "Save image" always.
- After a design review the image leads with the outcome, names the quiz and its facts, labels its columns, fills the winner's row and shows the quiz's address.
- A test fails when drawing names asks any other address for a font or emoji.
- Checked for 2 and 6 players, in every topic, with a title of 255 characters.
- Names in Latin and Ethiopic letters are drawn. Other scripts, such as Arabic, show as `Player` and a number.
- **Known limit:** in letters with two marks, such as ọ̀, the second mark stands slightly to the right.
