"""Development seed quizzes (used by ``manage.py seed_dev``).

Each quiz is published with more active questions than it serves per attempt, which
is what ``quiz_publish`` requires.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from apps.quizzes.models import Quiz, QuizDifficulty, Tag
from apps.quizzes.services import (
    choice_create,
    question_activate,
    question_create,
    quiz_create,
    quiz_publish,
    quiz_questions_attach,
    tag_create,
)

TIME_LIMIT_SECONDS = 20


@dataclass(frozen=True)
class SeedQuestion:
    text: str
    correct: str
    wrong: tuple[str, str, str]


@dataclass(frozen=True)
class SeedQuiz:
    title: str
    tag: str
    difficulty: str
    question_count: int
    questions: tuple[SeedQuestion, ...]


SEED_QUIZZES = [
    SeedQuiz(
        title="African Music Legends",
        tag="Music",
        difficulty=str(QuizDifficulty.EASY),
        question_count=3,
        questions=(
            SeedQuestion(
                "Fela Kuti is credited with pioneering which genre?",
                "Afrobeat",
                ("Highlife", "Jùjú", "Soukous"),
            ),
            SeedQuestion(
                "Amapiano emerged in which country?",
                "South Africa",
                ("Nigeria", "Ghana", "Kenya"),
            ),
            SeedQuestion(
                "Highlife music originated in which country?",
                "Ghana",
                ("Senegal", "Ethiopia", "Angola"),
            ),
            SeedQuestion(
                "Kizomba originated in which country?",
                "Angola",
                ("Mozambique", "Cape Verde", "Brazil"),
            ),
            SeedQuestion(
                "Youssou N'Dour is a singer from which country?",
                "Senegal",
                ("Mali", "Guinea", "Nigeria"),
            ),
        ),
    ),
    SeedQuiz(
        title="Food and Culture Across Africa",
        tag="Food & Culture",
        difficulty=str(QuizDifficulty.INTERMEDIATE),
        question_count=3,
        questions=(
            SeedQuestion(
                "Injera is traditionally made from which grain?",
                "Teff",
                ("Maize", "Millet", "Rice"),
            ),
            SeedQuestion(
                "Jollof rice is most associated with which region?",
                "West Africa",
                ("East Africa", "North Africa", "Southern Africa"),
            ),
            SeedQuestion(
                "Bunny chow comes from which South African city?",
                "Durban",
                ("Cape Town", "Johannesburg", "Pretoria"),
            ),
            SeedQuestion(
                "Suya, a spiced grilled meat skewer, is most associated with which country?",
                "Nigeria",
                ("Ethiopia", "Morocco", "Kenya"),
            ),
            SeedQuestion(
                "Kente cloth originates from which country?",
                "Ghana",
                ("Nigeria", "Senegal", "Kenya"),
            ),
        ),
    ),
]


def _tag(name: str) -> Tag:
    tag = Tag.objects.filter(name__iexact=name).first()
    return tag if tag is not None else tag_create(name=name)


def seed_quizzes(*, author: Any) -> list[str]:
    """Create and publish the seed quizzes that do not exist yet. Idempotent by title."""
    created: list[str] = []
    for spec in SEED_QUIZZES:
        if Quiz.objects.filter(title=spec.title).exists():
            continue
        tag = _tag(spec.tag)
        question_ids: list[int] = []
        for item in spec.questions:
            question = question_create(
                actor=author,
                text=item.text,
                time_limit_seconds=TIME_LIMIT_SECONDS,
                tag_ids=[tag.pk],
            )
            # Put the correct answer in a different position for each question.
            options = list(item.wrong)
            options.insert(len(question_ids) % 4, item.correct)
            for position, text in enumerate(options):
                choice_create(
                    question=question,
                    text=text,
                    is_correct=text == item.correct,
                    position=position,
                )
            question_activate(question=question)
            question_ids.append(question.pk)

        quiz = quiz_create(
            actor=author,
            title=spec.title,
            difficulty=str(spec.difficulty),
            question_count=spec.question_count,
            tag_ids=[tag.pk],
        )
        quiz_questions_attach(quiz=quiz, question_ids=question_ids)
        quiz_publish(quiz=Quiz.objects.get(pk=quiz.pk))
        created.append(spec.title)
    return created
