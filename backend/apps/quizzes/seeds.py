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
    SeedQuiz(
        title="Around the Continent",
        tag="Geography",
        difficulty=str(QuizDifficulty.EASY),
        question_count=5,
        questions=(
            SeedQuestion(
                "Which is the largest country in Africa by area?",
                "Algeria",
                ("Sudan", "Libya", "Chad"),
            ),
            SeedQuestion(
                "What is the capital of Nigeria?",
                "Abuja",
                ("Lagos", "Kano", "Ibadan"),
            ),
            SeedQuestion(
                "What is the highest mountain in Africa?",
                "Kilimanjaro",
                ("Mount Kenya", "Ras Dashen", "Mount Stanley"),
            ),
            SeedQuestion(
                "Victoria Falls lies on the border between Zambia and which country?",
                "Zimbabwe",
                ("Botswana", "Namibia", "Malawi"),
            ),
            SeedQuestion(
                "What is the capital of Senegal?",
                "Dakar",
                ("Saint-Louis", "Thiès", "Touba"),
            ),
            SeedQuestion(
                "Which country is completely surrounded by South Africa?",
                "Lesotho",
                ("Eswatini", "Botswana", "Zimbabwe"),
            ),
            SeedQuestion(
                "Which is the largest lake in Africa by surface area?",
                "Lake Victoria",
                ("Lake Tanganyika", "Lake Malawi", "Lake Turkana"),
            ),
            SeedQuestion(
                "Which is the largest island in Africa?",
                "Madagascar",
                ("Mauritius", "Zanzibar", "Réunion"),
            ),
        ),
    ),
    SeedQuiz(
        title="Cloth, Pattern and Style",
        tag="Fashion",
        difficulty=str(QuizDifficulty.EASY),
        question_count=4,
        questions=(
            SeedQuestion(
                "Bògòlanfini, or mud cloth, is traditionally made in which country?",
                "Mali",
                ("Kenya", "Angola", "Tunisia"),
            ),
            SeedQuestion(
                "Adire, a resist-dyed indigo cloth, is associated with which people?",
                "Yoruba",
                ("Zulu", "Amhara", "Maasai"),
            ),
            SeedQuestion(
                "Where on the body is a gele worn?",
                "Head",
                ("Waist", "Wrist", "Feet"),
            ),
            SeedQuestion(
                "Shweshwe is a printed cotton fabric closely associated with which country?",
                "South Africa",
                ("Egypt", "Senegal", "Morocco"),
            ),
            SeedQuestion(
                "The kanga, a printed cloth that often carries a proverb, is most associated with which region?",
                "East Africa",
                ("West Africa", "North Africa", "Central Africa"),
            ),
            SeedQuestion(
                "What type of garment is a dashiki?",
                "Shirt",
                ("Hat", "Shoe", "Belt"),
            ),
        ),
    ),
    SeedQuiz(
        title="Black British History and Culture",
        tag="Black British",
        difficulty=str(QuizDifficulty.INTERMEDIATE),
        question_count=4,
        questions=(
            SeedQuestion(
                "In which year did the Empire Windrush arrive at Tilbury?",
                "1948",
                ("1938", "1958", "1965"),
            ),
            SeedQuestion(
                "Which English city had a bus boycott over a colour bar in 1963?",
                "Bristol",
                ("Leeds", "Liverpool", "Nottingham"),
            ),
            SeedQuestion(
                "In which month is Black History Month marked in the UK?",
                "October",
                ("February", "June", "August"),
            ),
            SeedQuestion(
                "Grime emerged in the early 2000s in which part of London?",
                "East London",
                ("West London", "North London", "South London"),
            ),
            SeedQuestion(
                "Which novel won Bernardine Evaristo a share of the 2019 Booker Prize?",
                "Girl, Woman, Other",
                ("Mr Loverman", "White Teeth", "Small Island"),
            ),
            SeedQuestion(
                "Who founded the West Indian Gazette in London in 1958?",
                "Claudia Jones",
                ("Olive Morris", "Mary Seacole", "Diane Abbott"),
            ),
            SeedQuestion(
                "The Notting Hill Carnival takes place over which bank holiday weekend?",
                "August",
                ("Easter", "Early May", "Late May"),
            ),
        ),
    ),
    SeedQuiz(
        title="African Books and Film",
        tag="Books & Film",
        difficulty=str(QuizDifficulty.INTERMEDIATE),
        question_count=4,
        questions=(
            SeedQuestion(
                "Who wrote Things Fall Apart?",
                "Chinua Achebe",
                ("Wole Soyinka", "Ben Okri", "Amos Tutuola"),
            ),
            SeedQuestion(
                "Half of a Yellow Sun is set around which conflict?",
                "Nigerian Civil War",
                ("Mau Mau uprising", "Algerian War", "Angolan Civil War"),
            ),
            SeedQuestion(
                "Which writer won the Nobel Prize in Literature in 1986?",
                "Wole Soyinka",
                ("Nadine Gordimer", "Naguib Mahfouz", "J. M. Coetzee"),
            ),
            SeedQuestion(
                "Nollywood is the film industry of which country?",
                "Nigeria",
                ("Ghana", "South Africa", "Kenya"),
            ),
            SeedQuestion(
                "Who directed the 1973 film Touki Bouki?",
                "Djibril Diop Mambéty",
                ("Ousmane Sembène", "Souleymane Cissé", "Abderrahmane Sissako"),
            ),
            SeedQuestion(
                "Ngũgĩ wa Thiong'o was a writer from which country?",
                "Kenya",
                ("Uganda", "Tanzania", "Ethiopia"),
            ),
            SeedQuestion(
                "Which city hosts the FESPACO film festival?",
                "Ouagadougou",
                ("Bamako", "Abidjan", "Dakar"),
            ),
        ),
    ),
    SeedQuiz(
        title="Empires and Independence",
        tag="History",
        difficulty=str(QuizDifficulty.DIFFICULT),
        question_count=5,
        questions=(
            SeedQuestion(
                "Mansa Musa ruled which empire?",
                "Mali",
                ("Songhai", "Oyo", "Kanem-Bornu"),
            ),
            SeedQuestion(
                "Which country did Ethiopia defeat at the Battle of Adwa in 1896?",
                "Italy",
                ("Britain", "France", "Portugal"),
            ),
            SeedQuestion(
                "In which year did Ghana become independent?",
                "1957",
                ("1951", "1960", "1963"),
            ),
            SeedQuestion(
                "Great Zimbabwe was built by the ancestors of which people?",
                "Shona",
                ("Zulu", "Hausa", "Maasai"),
            ),
            SeedQuestion(
                "Which city of the Kingdom of Kush is known for its pyramids?",
                "Meroë",
                ("Aksum", "Carthage", "Timbuktu"),
            ),
            SeedQuestion(
                "In which year did Haiti declare independence?",
                "1804",
                ("1776", "1821", "1848"),
            ),
            SeedQuestion(
                "In which city was the Organisation of African Unity founded in 1963?",
                "Addis Ababa",
                ("Accra", "Cairo", "Nairobi"),
            ),
            SeedQuestion(
                "Who was the first prime minister of independent Congo in 1960?",
                "Patrice Lumumba",
                ("Mobutu Sese Seko", "Joseph Kasa-Vubu", "Laurent-Désiré Kabila"),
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
