"""Tests for the quiz authoring and listing selectors."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.quizzes import selectors
from apps.quizzes.models import Choice, Question, Quiz, QuizDifficulty, Tag
from apps.quizzes.tests.factories import (
    QuestionFactory,
    QuizFactory,
    QuizQuestionFactory,
    TagFactory,
    make_published_quiz,
    make_ready_question,
)

pytestmark = pytest.mark.django_db


def _set_created_at(instance: Quiz | Question, *, days_ago: int) -> None:
    type(instance).objects.filter(pk=instance.pk).update(
        created_at=timezone.now() - timedelta(days=days_ago)
    )


@pytest.mark.usefixtures("no_tags")
class TestTagList:
    def test_orders_by_name_then_id(self) -> None:
        zulu = TagFactory(name="Zulu", slug="zulu")
        alpha_b = TagFactory(name="Alpha", slug="alpha-b")
        alpha_a = TagFactory(name="Alpha", slug="alpha-a")

        assert list(selectors.tag_list()) == [alpha_b, alpha_a, zulu]

    def test_search_is_trimmed_and_case_insensitive(self) -> None:
        history = TagFactory(name="History", slug="history")
        TagFactory(name="Music", slug="music")

        assert list(selectors.tag_list(search="  hISt ")) == [history]

    def test_blank_search_is_ignored(self) -> None:
        TagFactory.create_batch(2)

        assert selectors.tag_list(search="   ").count() == 2

    def test_get_by_id(self) -> None:
        tag = TagFactory()

        assert selectors.tag_get_by_id(tag_id=tag.pk) == tag

    def test_get_by_id_missing_raises(self) -> None:
        with pytest.raises(Tag.DoesNotExist):
            selectors.tag_get_by_id(tag_id=999_999)


class TestQuestionList:
    def test_filters_by_is_active(self) -> None:
        active = QuestionFactory(is_active=True)
        inactive = QuestionFactory(is_active=False)

        assert list(selectors.question_list(is_active=True)) == [active]
        assert list(selectors.question_list(is_active=False)) == [inactive]
        assert set(selectors.question_list()) == {active, inactive}

    def test_filters_by_quiz_id(self) -> None:
        quiz = QuizFactory()
        other_quiz = QuizFactory()
        attached = QuestionFactory()
        shared = QuestionFactory()
        QuestionFactory()
        QuizQuestionFactory(quiz=quiz, question=attached)
        QuizQuestionFactory(quiz=quiz, question=shared)
        QuizQuestionFactory(quiz=other_quiz, question=shared)

        result = selectors.question_list(quiz_id=quiz.pk)

        assert set(result) == {attached, shared}
        assert result.count() == 2

    def test_search_is_trimmed_and_case_insensitive(self) -> None:
        match = QuestionFactory(text="What is the capital of Ghana?")
        QuestionFactory(text="Who wrote Things Fall Apart?")

        assert list(selectors.question_list(search="  CAPITAL ")) == [match]

    def test_blank_search_is_ignored(self) -> None:
        QuestionFactory.create_batch(2)

        assert selectors.question_list(search="  ").count() == 2

    def test_tag_slugs_require_all_tags(self) -> None:
        history = TagFactory(slug="history")
        africa = TagFactory(slug="africa")
        extra = TagFactory(slug="extra")
        both = QuestionFactory()
        both.tags.set([history, africa, extra])
        only_history = QuestionFactory()
        only_history.tags.set([history])
        QuestionFactory()

        result = selectors.question_list(tag_slugs=["history", "africa"])

        assert list(result) == [both]
        assert result.count() == 1

    def test_unknown_tag_slug_matches_nothing(self) -> None:
        tag = TagFactory(slug="history")
        QuestionFactory().tags.set([tag])

        assert not selectors.question_list(tag_slugs=["history", "nope"]).exists()

    def test_empty_tag_slugs_are_ignored(self) -> None:
        QuestionFactory()

        assert selectors.question_list(tag_slugs=[]).count() == 1
        assert selectors.question_list(tag_slugs=None).count() == 1

    def test_filters_by_difficulty_and_excludes_unclassified(self) -> None:
        easy = QuestionFactory(difficulty=QuizDifficulty.EASY)
        hard = QuestionFactory(difficulty=QuizDifficulty.DIFFICULT)
        unclassified = QuestionFactory(difficulty=None)

        assert list(selectors.question_list(difficulty="easy")) == [easy]
        assert set(selectors.question_list()) == {easy, hard, unclassified}

    def test_difficulty_combines_with_tags(self) -> None:
        history = TagFactory(slug="history")
        africa = TagFactory(slug="africa")
        target = QuestionFactory(difficulty=QuizDifficulty.DIFFICULT)
        target.tags.set([history, africa])
        QuestionFactory(difficulty=QuizDifficulty.EASY).tags.set([history, africa])
        QuestionFactory(difficulty=None).tags.set([history, africa])
        QuestionFactory(difficulty=QuizDifficulty.DIFFICULT).tags.set([history])

        result = selectors.question_list(
            tag_slugs=["history", "africa"], difficulty="difficult"
        )

        assert list(result) == [target]

    def test_filters_combine(self) -> None:
        tag = TagFactory(slug="history")
        quiz = QuizFactory()
        target = QuestionFactory(is_active=True, text="Kings of Benin")
        target.tags.set([tag])
        QuizQuestionFactory(quiz=quiz, question=target)
        inactive = QuestionFactory(is_active=False, text="Kings of Benin")
        inactive.tags.set([tag])
        QuizQuestionFactory(quiz=quiz, question=inactive)

        result = selectors.question_list(
            tag_slugs=["history"],
            is_active=True,
            quiz_id=quiz.pk,
            search="kings",
        )

        assert list(result) == [target]

    def test_orders_newest_first_with_pk_tiebreak(self) -> None:
        old = QuestionFactory()
        _set_created_at(old, days_ago=3)
        first = QuestionFactory()
        second = QuestionFactory()
        same_moment = timezone.now()
        Question.objects.filter(pk__in=[first.pk, second.pk]).update(
            created_at=same_moment
        )

        assert list(selectors.question_list()) == [second, first, old]

    def test_get_by_id_loads_relations_without_extra_queries(
        self, django_assert_num_queries
    ) -> None:
        tag = TagFactory()
        question = make_ready_question(choice_count=3)
        question.tags.add(tag)
        quiz = QuizFactory()
        QuizQuestionFactory(quiz=quiz, question=question)

        with django_assert_num_queries(5):
            loaded = selectors.question_get_by_id(question_id=question.pk)
            assert [t.pk for t in loaded.tags.all()] == [tag.pk]
            assert len(loaded.choices.all()) == 3
            assert [q.question_id for q in loaded.quiz_questions.all()] == [question.pk]
            assert [q.pk for q in loaded.quizzes.all()] == [quiz.pk]

    def test_get_by_id_missing_raises(self) -> None:
        with pytest.raises(Question.DoesNotExist):
            selectors.question_get_by_id(question_id=999_999)

    def test_list_does_not_query_per_row(self, django_assert_max_num_queries) -> None:
        tag = TagFactory()
        quiz = QuizFactory()
        for _ in range(5):
            question = make_ready_question()
            question.tags.add(tag)
            QuizQuestionFactory(quiz=quiz, question=question)

        with django_assert_max_num_queries(4):
            for question in selectors.question_list():
                list(question.tags.all())
                list(question.choices.all())
                [link.quiz_id for link in question.quiz_questions.all()]


class TestChoiceGetById:
    def test_returns_choice_of_question(self) -> None:
        question = make_ready_question()
        choice = question.choices.first()
        assert choice is not None

        loaded = selectors.choice_get_by_id(
            question_id=question.pk, choice_id=choice.pk
        )

        assert loaded == choice

    def test_choice_of_other_question_raises(self) -> None:
        question = make_ready_question()
        other = make_ready_question()
        choice = other.choices.first()
        assert choice is not None

        with pytest.raises(Choice.DoesNotExist):
            selectors.choice_get_by_id(question_id=question.pk, choice_id=choice.pk)

    def test_missing_choice_raises(self) -> None:
        question = make_ready_question()

        with pytest.raises(Choice.DoesNotExist):
            selectors.choice_get_by_id(question_id=question.pk, choice_id=999_999)


class TestQuizList:
    def test_published_only_ignores_is_published_argument(self) -> None:
        published = QuizFactory(is_published=True)
        QuizFactory(is_published=False)

        for is_published in (None, True, False):
            result = selectors.quiz_list(published_only=True, is_published=is_published)
            assert list(result) == [published]

    def test_is_published_filter_when_not_published_only(self) -> None:
        published = QuizFactory(is_published=True)
        draft = QuizFactory(is_published=False)

        assert set(selectors.quiz_list(published_only=False)) == {published, draft}
        assert list(selectors.quiz_list(published_only=False, is_published=True)) == [
            published
        ]
        assert list(selectors.quiz_list(published_only=False, is_published=False)) == [
            draft
        ]

    def test_filters_by_difficulty(self) -> None:
        easy = QuizFactory(difficulty=QuizDifficulty.EASY)
        QuizFactory(difficulty=QuizDifficulty.DIFFICULT)

        result = selectors.quiz_list(published_only=False, difficulty="easy")

        assert list(result) == [easy]

    def test_every_word_must_be_in_the_title_or_a_tag(self) -> None:
        quiz = make_published_quiz(pool_size=5)
        quiz.title = "Kings of Mali"
        quiz.save()
        quiz.tags.add(
            TagFactory(name="West Africa"), TagFactory(name="African history")
        )
        QuizFactory(title="Kings of England")

        for search in ("mali kings", "KINGS africa", "history of mali", "afric"):
            (found,) = selectors.quiz_list(published_only=False, search=search)
            assert found == quiz
            # Matching two tags must not repeat the quiz or its questions.
            assert found.active_question_count == 5

        assert not selectors.quiz_list(published_only=False, search="mali england")

    def test_search_is_trimmed_and_case_insensitive(self) -> None:
        match = QuizFactory(title="Pan-African History")
        QuizFactory(title="Cooking Basics")

        result = selectors.quiz_list(published_only=False, search="  history ")

        assert list(result) == [match]

    def test_blank_search_is_ignored(self) -> None:
        QuizFactory.create_batch(2)

        assert selectors.quiz_list(published_only=False, search=" ").count() == 2

    def test_tag_slugs_require_all_tags_without_duplicates(self) -> None:
        history = TagFactory(slug="history")
        africa = TagFactory(slug="africa")
        extra = TagFactory(slug="extra")
        both = QuizFactory()
        both.tags.set([history, africa, extra])
        only_history = QuizFactory()
        only_history.tags.set([history])
        only_africa = QuizFactory()
        only_africa.tags.set([africa])
        QuizFactory()

        result = selectors.quiz_list(
            published_only=False, tag_slugs=["history", "africa"]
        )

        assert list(result) == [both]
        assert result.count() == 1

    def test_single_tag_slug_with_many_questions_has_no_duplicates(self) -> None:
        tag = TagFactory(slug="history")
        quiz = QuizFactory()
        quiz.tags.add(tag)
        for _ in range(3):
            QuizQuestionFactory(quiz=quiz, question=make_ready_question())

        result = selectors.quiz_list(published_only=False, tag_slugs=["history"])

        assert list(result) == [quiz]
        assert result[0].active_question_count == 3

    def test_repeated_tag_slugs_are_tolerated(self) -> None:
        tag = TagFactory(slug="history")
        quiz = QuizFactory()
        quiz.tags.add(tag)

        result = selectors.quiz_list(
            published_only=False, tag_slugs=["history", "history"]
        )

        assert list(result) == [quiz]

    def test_unknown_tag_slug_matches_nothing(self) -> None:
        tag = TagFactory(slug="history")
        QuizFactory().tags.add(tag)

        result = selectors.quiz_list(
            published_only=False, tag_slugs=["history", "nope"]
        )

        assert not result.exists()

    def test_filters_combine(self) -> None:
        tag = TagFactory(slug="history")
        target = QuizFactory(
            title="Empires",
            difficulty=QuizDifficulty.INTERMEDIATE,
            is_published=True,
        )
        target.tags.add(tag)
        wrong_difficulty = QuizFactory(
            title="Empires", difficulty=QuizDifficulty.EASY, is_published=True
        )
        wrong_difficulty.tags.add(tag)
        draft = QuizFactory(
            title="Empires",
            difficulty=QuizDifficulty.INTERMEDIATE,
            is_published=False,
        )
        draft.tags.add(tag)

        result = selectors.quiz_list(
            published_only=True,
            tag_slugs=["history"],
            difficulty="intermediate",
            search="empire",
        )

        assert list(result) == [target]

    def test_default_ordering_is_newest_first(self) -> None:
        oldest = QuizFactory()
        _set_created_at(oldest, days_ago=5)
        newest = QuizFactory()
        middle = QuizFactory()
        _set_created_at(middle, days_ago=2)

        result = selectors.quiz_list(published_only=False)

        assert list(result) == [newest, middle, oldest]

    @pytest.mark.parametrize(
        ("ordering", "expected_titles"),
        [
            ("title", ["Alpha", "Bravo", "Charlie"]),
            ("-title", ["Charlie", "Bravo", "Alpha"]),
            ("created_at", ["Bravo", "Charlie", "Alpha"]),
            ("-created_at", ["Alpha", "Charlie", "Bravo"]),
        ],
    )
    def test_ordering_allow_list(
        self, ordering: str, expected_titles: list[str]
    ) -> None:
        alpha = QuizFactory(title="Alpha")
        bravo = QuizFactory(title="Bravo")
        charlie = QuizFactory(title="Charlie")
        _set_created_at(alpha, days_ago=1)
        _set_created_at(bravo, days_ago=3)
        _set_created_at(charlie, days_ago=2)

        result = selectors.quiz_list(published_only=False, ordering=ordering)

        assert [quiz.title for quiz in result] == expected_titles

    @pytest.mark.parametrize("ordering", ["difficulty", "-pk", "", "title; DROP"])
    def test_unknown_ordering_falls_back_to_newest_first(self, ordering: str) -> None:
        oldest = QuizFactory()
        _set_created_at(oldest, days_ago=4)
        newest = QuizFactory()

        result = selectors.quiz_list(published_only=False, ordering=ordering)

        assert list(result) == [newest, oldest]

    def test_pk_tiebreak_follows_direction(self) -> None:
        first = QuizFactory(title="Same")
        second = QuizFactory(title="Same")
        third = QuizFactory(title="Same")
        Quiz.objects.update(created_at=timezone.now())

        ascending = selectors.quiz_list(published_only=False, ordering="title")
        descending = selectors.quiz_list(published_only=False, ordering="-title")
        newest = selectors.quiz_list(published_only=False, ordering="-created_at")
        oldest = selectors.quiz_list(published_only=False, ordering="created_at")

        assert list(ascending) == [first, second, third]
        assert list(descending) == [third, second, first]
        assert list(newest) == [third, second, first]
        assert list(oldest) == [first, second, third]

    def test_active_question_count_counts_only_active_attached_questions(
        self,
    ) -> None:
        quiz = QuizFactory()
        empty = QuizFactory()
        for active in (True, True, False):
            QuizQuestionFactory(quiz=quiz, question=QuestionFactory(is_active=active))
        QuizQuestionFactory(
            quiz=QuizFactory(), question=QuestionFactory(is_active=True)
        )
        quiz.tags.set(TagFactory.create_batch(2))

        counts = {
            item.pk: item.active_question_count
            for item in selectors.quiz_list(published_only=False)
        }

        assert counts[quiz.pk] == 2
        assert counts[empty.pk] == 0

    def test_list_does_not_query_per_row(self, django_assert_max_num_queries) -> None:
        tags = TagFactory.create_batch(2)
        for _ in range(5):
            quiz = QuizFactory(is_published=True)
            quiz.tags.set(tags)
            for _ in range(2):
                QuizQuestionFactory(quiz=quiz, question=make_ready_question())

        with django_assert_max_num_queries(5):
            for quiz in selectors.quiz_list(published_only=True):
                assert len(quiz.tags.all()) == 2
                assert (
                    len([link.question_id for link in quiz.quiz_questions.all()]) == 2
                )
                assert quiz.active_question_count == 2

    def test_list_with_tag_filter_does_not_query_per_row(
        self, django_assert_max_num_queries
    ) -> None:
        tags = TagFactory.create_batch(2)
        for _ in range(4):
            quiz = QuizFactory(is_published=True)
            quiz.tags.set(tags)

        with django_assert_max_num_queries(5):
            result = selectors.quiz_list(
                published_only=True, tag_slugs=[tag.slug for tag in tags]
            )
            for quiz in result:
                assert len(quiz.tags.all()) == 2
                list(quiz.quiz_questions.all())


class TestQuizGetById:
    def test_returns_annotated_quiz_with_prefetches(
        self, django_assert_num_queries
    ) -> None:
        quiz = QuizFactory(is_published=True)
        quiz.tags.set(TagFactory.create_batch(2))
        active = QuestionFactory(is_active=True)
        QuizQuestionFactory(quiz=quiz, question=active)
        QuizQuestionFactory(quiz=quiz, question=QuestionFactory(is_active=False))

        with django_assert_num_queries(5):
            loaded = selectors.quiz_get_by_id(quiz_id=quiz.pk)
            assert loaded.active_question_count == 1  # type: ignore[attr-defined]
            assert len(loaded.tags.all()) == 2
            assert len(loaded.quiz_questions.all()) == 2

    def test_unpublished_quiz_is_returned_by_default(self) -> None:
        quiz = QuizFactory(is_published=False)

        assert selectors.quiz_get_by_id(quiz_id=quiz.pk) == quiz

    def test_published_only_hides_unpublished_quiz(self) -> None:
        quiz = QuizFactory(is_published=False)

        with pytest.raises(Quiz.DoesNotExist):
            selectors.quiz_get_by_id(quiz_id=quiz.pk, published_only=True)

    def test_published_only_returns_published_quiz(self) -> None:
        quiz = QuizFactory(is_published=True)

        loaded = selectors.quiz_get_by_id(quiz_id=quiz.pk, published_only=True)

        assert loaded == quiz

    def test_missing_quiz_raises(self) -> None:
        with pytest.raises(Quiz.DoesNotExist):
            selectors.quiz_get_by_id(quiz_id=999_999)
