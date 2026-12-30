"""Tests for the quizzes Django admin site."""

from __future__ import annotations

import pytest
from django.contrib import admin
from django.contrib.messages import get_messages
from django.test import RequestFactory
from django.urls import reverse

from apps.quizzes.admin import QuizAdmin, QuizAttemptAdmin, QuizQuestionInline
from apps.places.tests.factories import make_country, make_region
from apps.quizzes.models import Choice, Question, Quiz, QuizQuestion, Tag
from apps.quizzes.services import default_topic_get
from apps.quizzes.tests.factories import (
    QuestionFactory,
    QuizAttemptFactory,
    QuizAttemptQuestionFactory,
    QuizFactory,
    QuizQuestionFactory,
    TagFactory,
    TextChoiceFactory,
    TopicFactory,
    make_published_quiz,
    make_ready_question,
)
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db

MODELS = ("tag", "question", "quiz", "quizattempt")


@pytest.fixture
def superuser():
    user = UserFactory(is_staff=True, is_superuser=True)
    # The factory sets the password after creation without saving it.
    user.save()
    return user


@pytest.fixture
def staff_client(client, superuser):
    client.force_login(superuser)
    return client


def _request(user):
    request = RequestFactory().get("/")
    request.user = user
    return request


def _messages(response):
    return [(m.level_tag, str(m)) for m in get_messages(response.wsgi_request)]


def _run_action(client, model: str, action: str, *objs):
    return client.post(
        reverse(f"admin:quizzes_{model}_changelist"),
        {"action": action, "_selected_action": [obj.pk for obj in objs]},
        follow=True,
    )


def _choice_formset_data(question, rows, *, extra=0):
    """Build inline POST data. Rows are ``(choice_or_None, text, is_correct)``."""

    data = {
        "text": question.text,
        "time_limit_seconds": question.time_limit_seconds,
        "choices-TOTAL_FORMS": len(rows) + extra,
        "choices-INITIAL_FORMS": sum(1 for row in rows if row[0] is not None),
        "choices-MIN_NUM_FORMS": 0,
        "choices-MAX_NUM_FORMS": 1000,
    }
    for index, (choice, text, is_correct) in enumerate(rows):
        prefix = f"choices-{index}-"
        data[prefix + "id"] = choice.pk if choice else ""
        data[prefix + "question"] = question.pk
        data[prefix + "text"] = text
        data[prefix + "position"] = index
        if is_correct:
            data[prefix + "is_correct"] = "on"
    return data


@pytest.mark.parametrize("model", MODELS)
def test_changelist_loads(staff_client, model):
    TagFactory()
    make_ready_question()
    make_published_quiz()
    QuizAttemptQuestionFactory()

    response = staff_client.get(reverse(f"admin:quizzes_{model}_changelist"))

    assert response.status_code == 200


@pytest.mark.parametrize("model", MODELS)
def test_changelist_search_and_filters_load(staff_client, model):
    url = reverse(f"admin:quizzes_{model}_changelist")

    assert staff_client.get(url, {"q": "x"}).status_code == 200


def test_change_pages_load(staff_client):
    question = make_ready_question()
    quiz = make_published_quiz()
    attempt_question = QuizAttemptQuestionFactory()
    tag = TagFactory()

    urls = [
        reverse("admin:quizzes_question_change", args=[question.pk]),
        reverse("admin:quizzes_quiz_change", args=[quiz.pk]),
        reverse("admin:quizzes_quizattempt_change", args=[attempt_question.attempt_id]),
        reverse("admin:quizzes_tag_change", args=[tag.pk]),
        reverse("admin:quizzes_question_add"),
        reverse("admin:quizzes_quiz_add"),
        reverse("admin:quizzes_tag_add"),
    ]
    for url in urls:
        assert staff_client.get(url).status_code == 200, url


@pytest.mark.usefixtures("no_tags")
def test_tag_admin_generates_slug_and_renames(staff_client):
    response = staff_client.post(
        reverse("admin:quizzes_tag_add"), {"name": "  Afro Beats  ", "kind": "other", "position": 0}
    )

    assert response.status_code == 302
    tag = Tag.objects.get()
    assert (tag.name, tag.slug) == ("Afro Beats", "afro-beats")

    staff_client.post(
        reverse("admin:quizzes_tag_change", args=[tag.pk]),
        {"name": "Highlife", "kind": "other", "position": 0},
    )
    tag.refresh_from_db()
    assert (tag.name, tag.slug) == ("Highlife", "highlife")


@pytest.mark.usefixtures("no_tags")
def test_tag_admin_rejects_duplicate_slug(staff_client):
    TagFactory(name="Jazz", slug="jazz")

    response = staff_client.post(
        reverse("admin:quizzes_tag_add"),
        {"name": "JAZZ", "kind": "other", "position": 0},
    )

    assert response.status_code == 200
    assert Tag.objects.count() == 1


def test_attempt_admin_is_read_only(superuser):
    attempt_admin = QuizAttemptAdmin(QuizAttemptFactory._meta.model, admin.site)
    request = _request(superuser)
    attempt = QuizAttemptFactory()

    assert attempt_admin.has_add_permission(request) is False
    assert attempt_admin.has_change_permission(request, attempt) is False
    assert attempt_admin.has_delete_permission(request, attempt) is False
    for inline in attempt_admin.get_inline_instances(request, attempt):
        assert inline.has_add_permission(request, attempt) is False
        assert inline.has_change_permission(request, attempt) is False
        assert inline.has_delete_permission(request, attempt) is False


def test_attempt_admin_urls_reject_changes(staff_client):
    attempt = QuizAttemptFactory()

    assert staff_client.get(reverse("admin:quizzes_quizattempt_add")).status_code == 403
    delete_url = reverse("admin:quizzes_quizattempt_delete", args=[attempt.pk])
    assert staff_client.post(delete_url, {"post": "yes"}).status_code == 403
    change_url = reverse("admin:quizzes_quizattempt_change", args=[attempt.pk])
    staff_client.post(change_url, {"status": "completed"})
    attempt.refresh_from_db()
    assert attempt.status == "in_progress"


def test_quiz_admin_create_sets_created_by(staff_client, superuser):
    response = staff_client.post(
        reverse("admin:quizzes_quiz_add"),
        {
            "title": "Capitals",
            "difficulty": "easy",
            "question_count": 3,
            "quiz_questions-TOTAL_FORMS": 0,
            "quiz_questions-INITIAL_FORMS": 0,
            "quiz_questions-MIN_NUM_FORMS": 0,
            "quiz_questions-MAX_NUM_FORMS": 1000,
        },
    )

    assert response.status_code == 302
    quiz = Quiz.objects.get()
    assert quiz.created_by == superuser
    assert quiz.is_published is False


def test_question_admin_create_sets_created_by(staff_client, superuser):
    data = {
        "text": "Largest city?",
        "time_limit_seconds": 20,
        "choices-TOTAL_FORMS": 0,
        "choices-INITIAL_FORMS": 0,
        "choices-MIN_NUM_FORMS": 0,
        "choices-MAX_NUM_FORMS": 1000,
    }

    response = staff_client.post(reverse("admin:quizzes_question_add"), data)

    assert response.status_code == 302
    question = Question.objects.get()
    assert question.created_by == superuser
    assert question.is_active is False


def test_question_changelist_filters_by_difficulty(staff_client):
    easy = QuestionFactory(difficulty="easy")
    QuestionFactory(difficulty="difficult")
    QuestionFactory(difficulty=None)

    response = staff_client.get(
        reverse("admin:quizzes_question_changelist"), {"difficulty__exact": "easy"}
    )

    assert response.status_code == 200
    assert list(response.context["cl"].queryset) == [easy]


def test_question_admin_saves_difficulty_and_review_notes(staff_client):
    question = QuestionFactory()
    url = reverse("admin:quizzes_question_change", args=[question.pk])
    data = _choice_formset_data(question, [])

    response = staff_client.post(
        url,
        {**data, "difficulty": "intermediate", "review_notes": "Source: atlas\np. 4"},
    )

    assert response.status_code == 302
    question.refresh_from_db()
    assert question.difficulty == "intermediate"
    assert question.review_notes is not None
    assert question.review_notes.splitlines() == ["Source: atlas", "p. 4"]

    response = staff_client.post(url, {**data, "difficulty": "", "review_notes": ""})

    assert response.status_code == 302
    question.refresh_from_db()
    assert question.difficulty is None
    assert question.review_notes is None


def test_question_change_page_escapes_review_notes(staff_client):
    question = QuestionFactory(review_notes="<script>alert('notes')</script>")

    response = staff_client.get(
        reverse("admin:quizzes_question_change", args=[question.pk])
    )

    content = response.content.decode()
    assert '<textarea name="review_notes"' in content
    assert "&lt;script&gt;alert(" in content
    assert "<script>alert(" not in content


def test_question_changelist_hides_review_notes(staff_client):
    question = QuestionFactory(
        text="Largest city?", review_notes="secret-explanation-marker"
    )

    response = staff_client.get(reverse("admin:quizzes_question_changelist"))

    content = response.content.decode()
    assert question.text in content
    assert "secret-explanation-marker" not in content


def test_is_active_and_is_published_are_read_only(staff_client):
    question = make_ready_question(active=False)
    quiz = QuizFactory()
    data = _choice_formset_data(
        question,
        [(c, c.text, c.is_correct) for c in question.choices.all()],
    )
    data["is_active"] = "on"

    staff_client.post(
        reverse("admin:quizzes_question_change", args=[question.pk]), data
    )
    staff_client.post(
        reverse("admin:quizzes_quiz_change", args=[quiz.pk]),
        {
            "title": quiz.title,
            "difficulty": "easy",
            "question_count": 3,
            "is_published": "on",
            "quiz_questions-TOTAL_FORMS": 0,
            "quiz_questions-INITIAL_FORMS": 0,
            "quiz_questions-MIN_NUM_FORMS": 0,
            "quiz_questions-MAX_NUM_FORMS": 1000,
        },
    )

    question.refresh_from_db()
    quiz.refresh_from_db()
    assert question.is_active is False
    assert quiz.is_published is False


def test_choice_inline_rejects_two_correct_choices(staff_client):
    question = make_ready_question(active=True)
    first, second, *_ = question.choices.all()
    rows = [(c, c.text, True) for c in question.choices.all()]

    response = staff_client.post(
        reverse("admin:quizzes_question_change", args=[question.pk]),
        _choice_formset_data(question, rows),
    )

    assert response.status_code == 200
    assert Choice.objects.filter(question=question, is_correct=True).count() == 1
    assert first.is_correct and not second.is_correct


def test_choice_inline_rejects_active_question_without_correct_choice(staff_client):
    question = make_ready_question(active=True)
    rows = [(c, c.text, False) for c in question.choices.all()]

    response = staff_client.post(
        reverse("admin:quizzes_question_change", args=[question.pk]),
        _choice_formset_data(question, rows),
    )

    assert response.status_code == 200
    assert Choice.objects.filter(question=question, is_correct=True).count() == 1


def test_choice_inline_rejects_active_question_with_one_choice(staff_client):
    question = make_ready_question(active=True, choice_count=2)
    keep, drop = question.choices.all()
    data = _choice_formset_data(
        question, [(keep, keep.text, True), (drop, drop.text, False)]
    )
    data["choices-1-DELETE"] = "on"

    response = staff_client.post(
        reverse("admin:quizzes_question_change", args=[question.pk]), data
    )

    assert response.status_code == 200
    assert question.choices.count() == 2


def test_choice_inline_rejects_choice_with_neither_text_nor_image(staff_client):
    question = make_ready_question(active=True)
    rows = [(c, c.text, c.is_correct) for c in question.choices.all()]
    rows.append((None, "", False))
    data = _choice_formset_data(question, rows)
    data[f"choices-{len(rows) - 1}-position"] = 9
    data["choices-4-is_correct"] = ""

    response = staff_client.post(
        reverse("admin:quizzes_question_change", args=[question.pk]), data
    )

    assert response.status_code == 200
    assert question.choices.count() == 4


def test_choice_inline_allows_moving_the_correct_choice(staff_client):
    question = make_ready_question(active=True)
    old, new, *rest = question.choices.all()
    rows = [(old, old.text, False), (new, new.text, True)]
    rows += [(c, c.text, False) for c in rest]

    response = staff_client.post(
        reverse("admin:quizzes_question_change", args=[question.pk]),
        _choice_formset_data(question, rows),
    )

    assert response.status_code == 302
    assert list(question.choices.filter(is_correct=True)) == [new]


def test_choice_inline_allows_incomplete_choices_while_inactive(staff_client):
    question = QuestionFactory(is_active=False)
    choice = TextChoiceFactory(question=question, text="Only", is_correct=False)

    response = staff_client.post(
        reverse("admin:quizzes_question_change", args=[question.pk]),
        _choice_formset_data(question, [(choice, "Only", False)]),
    )

    assert response.status_code == 302


def test_question_actions_change_state_through_services(staff_client):
    question = make_ready_question(active=False)

    response = _run_action(staff_client, "question", "activate_questions", question)
    question.refresh_from_db()
    assert question.is_active is True
    assert ("success", "1 question(s) activated.") in _messages(response)

    response = _run_action(staff_client, "question", "deactivate_questions", question)
    question.refresh_from_db()
    assert question.is_active is False
    assert ("success", "1 question(s) deactivated.") in _messages(response)


def test_activate_question_without_correct_choice_reports_error(staff_client):
    question = QuestionFactory(is_active=False)
    TextChoiceFactory(question=question, text="a", position=0)
    TextChoiceFactory(question=question, text="b", position=1)

    response = _run_action(staff_client, "question", "activate_questions", question)

    question.refresh_from_db()
    assert question.is_active is False
    levels = [level for level, _ in _messages(response)]
    assert "error" in levels
    assert "success" not in levels


def test_deactivate_question_in_published_quiz_reports_error(staff_client):
    quiz = make_published_quiz()
    question = quiz.questions.first()

    response = _run_action(staff_client, "question", "deactivate_questions", question)

    question.refresh_from_db()
    assert question.is_active is True
    assert "error" in [level for level, _ in _messages(response)]


def test_quiz_actions_change_state_through_services(staff_client):
    quiz = QuizFactory(question_count=2)
    for _ in range(3):
        QuizQuestionFactory(quiz=quiz, question=make_ready_question())

    response = _run_action(staff_client, "quiz", "publish_quizzes", quiz)
    quiz.refresh_from_db()
    assert quiz.is_published is True
    assert ("success", "1 quiz(zes) published.") in _messages(response)

    response = _run_action(staff_client, "quiz", "unpublish_quizzes", quiz)
    quiz.refresh_from_db()
    assert quiz.is_published is False
    assert ("success", "1 quiz(zes) unpublished.") in _messages(response)


def test_publish_quiz_with_small_pool_reports_error_and_keeps_state(staff_client):
    quiz = QuizFactory(question_count=3)
    for _ in range(3):
        QuizQuestionFactory(quiz=quiz, question=make_ready_question())

    response = _run_action(staff_client, "quiz", "publish_quizzes", quiz)

    quiz.refresh_from_db()
    assert quiz.is_published is False
    levels = [level for level, _ in _messages(response)]
    assert "error" in levels
    assert "success" not in levels


def test_action_reports_each_failure_and_counts_successes(staff_client):
    good = QuizFactory(question_count=2)
    for _ in range(3):
        QuizQuestionFactory(quiz=good, question=make_ready_question())
    bad = QuizFactory(question_count=2)

    response = _run_action(staff_client, "quiz", "publish_quizzes", good, bad)

    good.refresh_from_db()
    bad.refresh_from_db()
    assert (good.is_published, bad.is_published) == (True, False)
    messages_ = _messages(response)
    assert [level for level, _ in messages_].count("error") == 1
    assert ("success", "1 quiz(zes) published.") in messages_


def test_quiz_question_inline_locked_while_published(superuser):
    request = _request(superuser)
    published = QuizFactory(is_published=True)
    draft = QuizFactory(is_published=False)
    inline = QuizQuestionInline(Quiz, admin.site)

    assert inline.has_add_permission(request, published) is False
    assert inline.has_change_permission(request, published) is False
    assert inline.has_delete_permission(request, published) is False
    assert inline.has_add_permission(request, draft) is True
    assert inline.has_change_permission(request, draft) is True
    assert inline.has_delete_permission(request, draft) is True
    assert inline.has_add_permission(request, None) is True


def test_published_quiz_pool_cannot_be_edited_through_admin(staff_client):
    quiz = make_published_quiz()
    link = quiz.quiz_questions.first()
    extra = make_ready_question()
    data = {
        "title": quiz.title,
        "difficulty": quiz.difficulty,
        "question_count": quiz.question_count,
        "quiz_questions-TOTAL_FORMS": 6,
        "quiz_questions-INITIAL_FORMS": 5,
        "quiz_questions-MIN_NUM_FORMS": 0,
        "quiz_questions-MAX_NUM_FORMS": 1000,
        "quiz_questions-5-question": extra.pk,
        "quiz_questions-0-id": link.pk,
        "quiz_questions-0-quiz": quiz.pk,
        "quiz_questions-0-DELETE": "on",
    }
    for index, existing in enumerate(quiz.quiz_questions.all()):
        data[f"quiz_questions-{index}-id"] = existing.pk
        data[f"quiz_questions-{index}-quiz"] = quiz.pk
        data[f"quiz_questions-{index}-question"] = existing.question_id

    staff_client.post(reverse("admin:quizzes_quiz_change", args=[quiz.pk]), data)

    assert QuizQuestion.objects.filter(quiz=quiz).count() == 5
    assert not QuizQuestion.objects.filter(quiz=quiz, question=extra).exists()


def test_question_count_is_read_only_only_while_published(superuser):
    request = _request(superuser)
    quiz_admin = QuizAdmin(Quiz, admin.site)

    published = QuizFactory(is_published=True)
    draft = QuizFactory(is_published=False)

    assert "question_count" in quiz_admin.get_readonly_fields(request, published)
    assert "question_count" not in quiz_admin.get_readonly_fields(request, draft)
    assert "question_count" not in quiz_admin.get_readonly_fields(request, None)
    assert "is_published" in quiz_admin.get_readonly_fields(request, draft)


def test_question_count_change_ignored_while_published(staff_client):
    quiz = make_published_quiz(question_count=3, pool_size=5)
    data = {
        "title": "Renamed",
        "difficulty": quiz.difficulty,
        "question_count": 4,
        "quiz_questions-TOTAL_FORMS": 5,
        "quiz_questions-INITIAL_FORMS": 5,
        "quiz_questions-MIN_NUM_FORMS": 0,
        "quiz_questions-MAX_NUM_FORMS": 1000,
    }
    for index, existing in enumerate(quiz.quiz_questions.all()):
        data[f"quiz_questions-{index}-id"] = existing.pk
        data[f"quiz_questions-{index}-quiz"] = quiz.pk
        data[f"quiz_questions-{index}-question"] = existing.question_id

    response = staff_client.post(
        reverse("admin:quizzes_quiz_change", args=[quiz.pk]), data
    )

    assert response.status_code == 302
    quiz.refresh_from_db()
    assert quiz.title == "Renamed"
    assert quiz.question_count == 3


# --- Kinds of tags, the default topic and places ------------------------------


def _tag_form(**changes):
    return {"name": "Sport", "kind": "topic", "colour": "", "position": 0, **changes}


def _quiz_form(quiz, **changes):
    links = list(quiz.quiz_questions.all())
    return {
        "title": quiz.title,
        "difficulty": quiz.difficulty,
        "quiz_questions-TOTAL_FORMS": len(links),
        "quiz_questions-INITIAL_FORMS": len(links),
        "quiz_questions-MIN_NUM_FORMS": 0,
        "quiz_questions-MAX_NUM_FORMS": 1000,
        **changes,
    }


def _topic_names(quiz):
    return sorted(quiz.tags.filter(kind="topic").values_list("name", flat=True))


def _listed(client, model, **params):
    response = client.get(reverse(f"admin:quizzes_{model}_changelist"), params)
    assert response.status_code == 200
    return set(response.context["cl"].queryset.values_list("pk", flat=True))


def test_tag_admin_sets_kind_colour_and_position(staff_client):
    add = reverse("admin:quizzes_tag_add")

    assert staff_client.post(add, _tag_form(colour="style")).status_code == 302
    sport = Tag.objects.get(slug="sport")
    assert (sport.kind, sport.colour) == ("topic", "style")

    refused = staff_client.post(
        add, _tag_form(name="Goals", kind="other", colour="music")
    )
    assert refused.status_code == 200
    assert "colour" in refused.context["adminform"].form.errors
    assert _listed(staff_client, "tag", kind__exact="topic") == {
        sport.pk,
        default_topic_get().pk,
    }


def test_tag_admin_kind_change_clears_the_colour_and_keeps_a_topic(staff_client):
    sport = TopicFactory(name="Sport", slug="sport", colour="style")
    quiz = make_published_quiz()
    quiz.tags.add(sport)

    response = staff_client.post(
        reverse("admin:quizzes_tag_change", args=[sport.pk]),
        _tag_form(kind="other", colour="style"),
    )

    assert response.status_code == 302
    sport.refresh_from_db()
    assert (sport.kind, sport.colour) == ("other", "")
    assert _topic_names(quiz) == ["General"]


def test_tag_admin_protects_the_default_topic(staff_client):
    topic = default_topic_get()
    change = reverse("admin:quizzes_tag_change", args=[topic.pk])
    delete = reverse("admin:quizzes_tag_delete", args=[topic.pk])

    page = staff_client.get(change)
    assert "kind" not in page.context["adminform"].form.fields
    assert delete not in page.content.decode()
    assert staff_client.post(delete, {"post": "yes"}).status_code == 403

    response = staff_client.post(change, _tag_form(name="Everything", kind="other"))
    assert response.status_code == 302
    topic.refresh_from_db()
    assert (topic.name, topic.kind, topic.is_default) == ("Everything", "topic", True)


def test_tag_admin_deleting_one_tag_keeps_a_topic(staff_client):
    sport = TopicFactory()
    quiz = make_published_quiz()
    quiz.tags.add(sport)

    staff_client.post(
        reverse("admin:quizzes_tag_delete", args=[sport.pk]), {"post": "yes"}
    )

    assert _topic_names(quiz) == ["General"]


def test_tag_admin_deleting_several_leaves_out_the_default(staff_client):
    first, second, topic = TopicFactory(), TopicFactory(), default_topic_get()
    quiz = make_published_quiz()
    quiz.tags.set([first, second])
    url = reverse("admin:quizzes_tag_changelist")
    data = {
        "action": "delete_selected",
        "_selected_action": [first.pk, second.pk, topic.pk],
    }

    asked = staff_client.post(url, data)
    assert asked.status_code == 200
    assert "Are you sure" in asked.content.decode()

    done = staff_client.post(url, {**data, "post": "yes"}, follow=True)

    levels = [level for level, _ in _messages(done)] or [
        message.level_tag for message in done.context["messages"]
    ]
    assert "warning" in levels
    assert not Tag.objects.filter(pk__in=[first.pk, second.pk]).exists()
    assert Tag.objects.filter(pk=topic.pk).exists()
    assert _topic_names(quiz) == ["General"]


def test_tag_admin_does_nothing_when_only_the_default_is_selected(staff_client):
    topic = default_topic_get()

    response = _run_action(staff_client, "tag", "delete_selected", topic)

    assert response.status_code == 200
    assert Tag.objects.filter(pk=topic.pk).exists()


def test_quiz_admin_sets_places_and_the_default_topic(staff_client):
    make_country("GH")
    make_region("west-africa", "West Africa")
    quiz = make_published_quiz()
    url = reverse("admin:quizzes_quiz_change", args=[quiz.pk])

    response = staff_client.post(
        url, _quiz_form(quiz, countries=["GH"], regions=["west-africa"])
    )

    assert response.status_code == 302
    assert [country.code for country in quiz.countries.all()] == ["GH"]
    assert [region.code for region in quiz.regions.all()] == ["west-africa"]
    assert _topic_names(quiz) == ["General"]


def test_quiz_admin_leaves_a_draft_without_a_topic(staff_client):
    quiz = QuizFactory()

    response = staff_client.post(
        reverse("admin:quizzes_quiz_change", args=[quiz.pk]),
        _quiz_form(quiz, question_count=3),
    )

    assert response.status_code == 302
    assert _topic_names(quiz) == []


def test_quiz_admin_finds_what_still_needs_tags(staff_client):
    music = TopicFactory()
    general = default_topic_get()
    make_country("GH")
    only_general, both, only_music, none = QuizFactory.create_batch(4)
    only_general.tags.add(general, TagFactory())
    both.tags.add(general, music)
    only_music.tags.add(music)
    none.tags.add(TagFactory())
    both.countries.add("GH")

    assert _listed(staff_client, "quiz", topic="default-only") == {only_general.pk}
    assert _listed(staff_client, "quiz", topic="none") == {none.pk}
    assert _listed(staff_client, "quiz", topic=str(music.pk)) == {
        both.pk,
        only_music.pk,
    }
    assert _listed(staff_client, "quiz", topic="x") == set()
    assert _listed(staff_client, "quiz", place="yes") == {both.pk}
    assert _listed(staff_client, "quiz", place="no") == {
        only_general.pk,
        only_music.pk,
        none.pk,
    }
