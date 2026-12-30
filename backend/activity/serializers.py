from dataclasses import asdict

from content.ai import LETTERS
from content.models import (
    Attempt,
    Block,
    Image,
    ObjectiveAnswer,
    ObjectiveQuestion,
    PracticeQuestion,
    ReviewLog,
)
from content.parser import IMAGE_RE, reference_ideas, split_segments, without_reference_answers
from content.questions import choice_note, exam_result, item_counts
from content.serializers import ObjectiveQuestionSerializer
from organization.owners import OwnedRelations
from rest_framework import serializers

from .models import SessionEvent, SessionRecall


class SessionEventSerializer(OwnedRelations, serializers.ModelSerializer):
    class Meta:
        model = SessionEvent
        fields = [
            "id",
            "kind",
            "subtopic",
            "block_order",
            "question",
            "started_at",
            "ended_at",
            "completed_at",
        ]
        read_only_fields = ["started_at", "ended_at", "completed_at"]


class SessionRecallSerializer(serializers.ModelSerializer):
    text = serializers.CharField(
        max_length=10000,
        error_messages={
            "required": "Escreva o que ficou de hoje antes de salvar.",
            "null": "Escreva o que ficou de hoje antes de salvar.",
            "blank": "Escreva o que ficou de hoje antes de salvar.",
            "max_length": "Use até {max_length} caracteres.",
        },
    )

    class Meta:
        model = SessionRecall
        fields = ["id", "text", "created_at"]
        read_only_fields = ["created_at"]


class AttemptSerializer(OwnedRelations, serializers.ModelSerializer):
    # The event names the subject; kind, subtopic and question are copied from it.
    event = serializers.PrimaryKeyRelatedField(queryset=SessionEvent.objects.all(), write_only=True)

    class Meta:
        model = Attempt
        fields = ["id", "event", "kind", "question", "text", "self_assessment", "created_at"]
        read_only_fields = ["kind", "question", "created_at"]


class ReviewSerializer(OwnedRelations, serializers.ModelSerializer):
    event = serializers.PrimaryKeyRelatedField(queryset=SessionEvent.objects.all(), write_only=True)

    class Meta:
        model = ReviewLog
        fields = ["id", "event", "flashcard", "rating", "reviewed_at"]
        read_only_fields = ["reviewed_at"]


class ObjectiveAnswerSerializer(OwnedRelations, serializers.ModelSerializer):
    """The answer, and then what the question kept until now: key, explanation, basis and the
    line on the option marked."""

    event = serializers.PrimaryKeyRelatedField(queryset=SessionEvent.objects.all(), write_only=True)
    question = serializers.PrimaryKeyRelatedField(queryset=ObjectiveQuestion.objects.all())
    key = serializers.CharField(source="question.key", read_only=True)
    explanation = serializers.CharField(source="question.explanation", read_only=True)
    basis = serializers.CharField(source="question.basis", read_only=True)
    choice_note = serializers.SerializerMethodField()

    class Meta:
        model = ObjectiveAnswer
        fields = [
            "id",
            "event",
            "question",
            "choice",
            "correct",
            "guessed",
            "answered_at",
            "key",
            "explanation",
            "basis",
            "choice_note",
        ]
        read_only_fields = ["correct", "answered_at"]

    def get_choice_note(self, answer):
        return choice_note(answer.question, answer.choice)

    def validate(self, data):
        if data["choice"] not in LETTERS[data["question"].format]:
            raise serializers.ValidationError({"choice": "Escolha uma das respostas da questão."})
        return data


def serialize_segments(body, owner):
    segments = [asdict(segment) for segment in split_segments(body)]
    names = [s["image"] for s in segments if s["kind"] == "image"]
    if names and owner is not None:
        images = Image.objects.filter(owner=owner, name__in=names)
        found = {i.name: i for i in images.defer("data")}
    else:
        found = {}
    for segment in segments:
        if segment["kind"] == "image":
            segment["image"] = _figure(segment, found.get(segment["image"]))
    return segments


class PracticeQuestionSerializer(serializers.ModelSerializer):
    prompt_segments = serializers.SerializerMethodField()
    reference_segments = serializers.SerializerMethodField()
    reference_ideas = serializers.SerializerMethodField()

    class Meta:
        model = PracticeQuestion
        fields = [
            "id",
            "label",
            "prompt",
            "reference_answer",
            "prompt_segments",
            "reference_segments",
            "reference_ideas",
            "hints",
        ]

    def get_prompt_segments(self, question):
        return serialize_segments(question.prompt, self.context.get("owner"))

    def get_reference_segments(self, question):
        return serialize_segments(question.reference_answer, self.context.get("owner"))

    def get_reference_ideas(self, question):
        return reference_ideas(question.reference_answer)


class ReadingBlockSerializer(serializers.ModelSerializer):
    """A block for reading: its body cut into text, code, `[!ia]` callouts and images, never raw.

    Images are looked up among `context["owner"]`'s, since names are unique per person.
    """

    segments = serializers.SerializerMethodField()

    class Meta:
        model = Block
        fields = ["order", "kind", "heading", "read_at", "segments"]

    def get_segments(self, block):
        body = block.body
        if block.kind == "Prática":
            body = without_reference_answers(body)
        return serialize_segments(body, self.context["owner"])


def _figure(segment, image):
    """What the screen shows under a picture; `url` is None when it was never uploaded (D-033)."""
    alt, _, title = IMAGE_RE.match(segment["text"]).groups(default="")
    credit = ("generated_by", "source_url", "author", "license")
    return {
        "name": segment["image"],
        "caption": title or alt,
        "url": image and f"/api/images/{image.name}/",
        **{key: getattr(image, key, "") for key in credit},
    }


class MockExamStartSerializer(serializers.Serializer):
    """A new simulado: from the whole bank, one caderno or one theme, its size and an optional
    limit."""

    collection = serializers.IntegerField(required=False, allow_null=True)
    track = serializers.IntegerField(required=False, allow_null=True)
    size = serializers.IntegerField(min_value=5, max_value=100)
    time_limit = serializers.IntegerField(
        min_value=5, max_value=300, required=False, allow_null=True
    )


class MockExamChoiceSerializer(serializers.Serializer):
    position = serializers.IntegerField(min_value=1)
    # Blank clears the choice.
    choice = serializers.CharField(max_length=1, allow_blank=True)


def mock_exam(exam) -> dict:
    """The simulado as the screen shows it. Key, explanation, basis and the line on
    a wrong choice come only after the end."""
    over = exam.finished_at is not None
    items = list(
        exam.items.select_related("question__concept__area", "answer").order_by("position")
    )
    rows = []
    for item in items:
        row = {
            "position": item.position,
            "question": ObjectiveQuestionSerializer(item.question).data,
            "choice": item.choice,
        }
        if over:
            question = item.question
            row |= {
                "key": question.key,
                "explanation": question.explanation,
                "basis": question.basis,
                # Only for an answer: a question contested on the way has its key in doubt.
                "choice_note": choice_note(question, item.choice) if item.answer_id else "",
                "correct": bool(item.answer_id) and item.answer.correct,
                "counted": item_counts(item, exam.finished_at),
            }
        rows.append(row)
    return {
        "id": exam.pk,
        "source": exam.source,
        "time_limit": exam.time_limit,
        "started_at": exam.started_at,
        "ends_at": exam.ends_at,
        "finished_at": exam.finished_at,
        "items": rows,
        "result": exam_result(items, exam.finished_at) if over else None,
    }
