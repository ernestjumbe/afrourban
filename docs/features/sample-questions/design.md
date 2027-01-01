# Sample questions for visitors: design

**Status**: Built, waiting for review.
**Last Updated**: 2027-01-01

## 1. Overview

Visitors without an account can answer one question on the homepage, the question of the day. Until now the site picked it by date. Staff can now choose the question for a range of days, and see whether chosen questions lead to more accounts than automatic ones.

## 2. Goals

- Staff match the sample question to what brings visitors that day, such as a social media post.
- Staff can tell whether choosing is worth the work.
- Nothing is stored about a visitor.

## 3. Requirements

1. In the Django admin, "Sample questions" has a question, a first and last day (UTC), a note, and "Compare with the automatic question".
2. Only an active question of a published quiz can be saved. If it stops being one, visitors get the automatic question again.
3. With comparing off, everyone gets the chosen question. With it on, which is the default, each visit gets the chosen or the automatic question by chance. Chosen questions with overlapping days are shown by chance too.
4. Visitors can only learn the answers of today's questions.
5. For each question and day the site counts how often it was shown, answered, answered right, and followed by a new account on the same or the next day.
6. "Sample question results" compares both kinds, only on days that had both, with a 95% range for each rate. It names a winner only when the ranges do not overlap.

## 4. How it works

| Step | Where |
| --- | --- |
| Today's questions, and picking one | `question_of_the_day_choices` and `question_of_the_day_get` in `apps/quizzes/selectors.py` |
| Totals and the comparison | `apps/quizzes/sample_question_services.py` |
| Shown | The browser calls `POST /api/question-of-the-day/shown` once for each page view |
| Answered | Django, when it checks the answer |
| Signed up | Both sign-up links on the homepage carry `?question=<id>`. The registration action reports the ID after Django accepted the account |

## 5. Decisions

- **Totals, not events.** A new account adds one to a number. Django never gets the account and the question in one request, so the two cannot be joined. Do not add a cookie, account, address or time.
- **No cookie also means no memory.** Loading the page again can show the other question and counts as shown again. This affects both kinds equally.
- **Not PostHog.** Feature flags and experiments are off there by choice, and only visitors who accept analytics are counted.
- **The totals are public to add to.** Anyone can send false counts, as with any page counter. Treat them as a guide, and look twice at a sudden jump.

## 6. Use it

1. Admin, Quizzes, Sample questions, Add. Choose a question, usually the next one in the quiz that the post came from, not the one the post has already answered.
2. Leave "Compare with the automatic question" ticked until the results page names a winner.
3. Staff who are not superusers need the permissions to add and change sample questions and to view their results.

Small numbers say little. To notice a rise from 3 to 5 accounts for every 100 visits, expect to need about 3,000 visits of each kind.

## 7. Privacy text to publish

Only the maintainer can do this, in the CMS. Not legally reviewed.

> **The question on our homepage**
>
> You can answer it without an account. We count how often it is shown and answered, and how many accounts are made afterwards. We only keep totals for each day, and nothing about you.

## 8. Not included

A question in the address of a social post, results for each network, and choosing questions through the API.
