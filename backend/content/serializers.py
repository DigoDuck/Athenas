import base64
import binascii
import re

from organization.models import Subtopic
from organization.owners import OwnedRelations
from rest_framework import serializers

from .models import Block, Content, Flashcard, Generation, ObjectiveQuestion


class BlockSerializer(serializers.ModelSerializer):
    class Meta:
        model = Block
        fields = ["id", "order", "kind", "heading", "body", "read_at"]


class ContentSerializer(serializers.ModelSerializer):
    blocks = BlockSerializer(many=True, read_only=True)

    class Meta:
        model = Content
        fields = ["raw_markdown", "state", "generated_by", "updated_at", "blocks"]


class FlashcardSerializer(serializers.ModelSerializer):
    area_name = serializers.SerializerMethodField()
    concept_name = serializers.SerializerMethodField()
    subtopic_name = serializers.SerializerMethodField()
    generated_by = serializers.SerializerMethodField()

    class Meta:
        model = Flashcard
        fields = [
            "id",
            "origin",
            "subtopic",
            "concept",
            "label",
            "front",
            "back",
            "state",
            "area_name",
            "concept_name",
            "subtopic_name",
            "generated_by",
        ]

    def _concept(self, card):
        return card.subtopic.concept if card.subtopic_id else card.concept

    def get_area_name(self, card):
        return self._concept(card).area.name

    def get_concept_name(self, card):
        return self._concept(card).name

    def get_subtopic_name(self, card):
        return card.subtopic.name if card.subtopic_id else ""

    def get_generated_by(self, card):
        # A manual card is Diogo's own text, whoever wrote the subtopic it sits on.
        if card.origin == Flashcard.Origin.MANUAL or not card.subtopic_id:
            return ""
        try:
            return card.subtopic.content.generated_by
        except Content.DoesNotExist:
            return ""


OPTIONAL = {"required": False, "allow_blank": True, "default": ""}


class ImageUploadSerializer(serializers.Serializer):
    """JSON with the bytes in base64, so scripts/theme.py needs no multipart (D-033)."""

    data = serializers.CharField()
    generated_by = serializers.CharField(max_length=30, **OPTIONAL)
    source_url = serializers.URLField(max_length=500, **OPTIONAL)
    author = serializers.CharField(max_length=200, **OPTIONAL)
    license = serializers.CharField(max_length=100, **OPTIONAL)

    def validate_data(self, value):
        try:
            return base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError) as error:
            raise serializers.ValidationError("data não é base64 válido") from error

    def validate_generated_by(self, value):
        return value.lower()


class ManualCardSerializer(OwnedRelations, serializers.ModelSerializer):
    class Meta:
        model = Flashcard
        fields = ["subtopic", "concept", "front", "back"]


class ManualCardUpdateSerializer(serializers.Serializer):
    front = serializers.CharField()
    back = serializers.CharField()

    def validate_front(self, value):
        if not value.strip():
            raise serializers.ValidationError("Escreva a frente do cartão.")
        return value.strip()

    def validate_back(self, value):
        if not value.strip():
            raise serializers.ValidationError("Escreva o verso do cartão.")
        return value.strip()


class ReportSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=1000, **OPTIONAL)


class GenerationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Generation
        fields = ["id", "kind", "status", "answer", "error", "created_at"]


class GenerationRequestSerializer(serializers.Serializer):
    # The "Novo tema" request is about 5,000 characters, plus up to 60,000 of the person's own
    # text (D-064); the cap keeps the key from serving anything much larger.
    request = serializers.CharField(max_length=80000, trim_whitespace=False)


class QuestionRequestSerializer(OwnedRelations, serializers.Serializer):
    """What "Gerar questões" asks for (D-050). From a subtopic, its concept is the subject."""

    discipline = serializers.CharField(max_length=120, **OPTIONAL)
    subject = serializers.CharField(max_length=160, **OPTIONAL)
    board = serializers.CharField(max_length=80, **OPTIONAL)
    format = serializers.ChoiceField(ObjectiveQuestion.Format.choices)
    subtopic = serializers.PrimaryKeyRelatedField(
        queryset=Subtopic.objects.all(), required=False, allow_null=True, default=None
    )

    def validate(self, data):
        if data["subtopic"] is None and not (data["discipline"] and data["subject"]):
            raise serializers.ValidationError("Diga a disciplina e o assunto.")
        return data


class BankFilterSerializer(serializers.Serializer):
    """The bank's filters, from the query string the screen keeps in its URL."""

    discipline = serializers.IntegerField(required=False)
    subject = serializers.IntegerField(required=False)
    board = serializers.CharField(max_length=80, required=False)
    difficulty = serializers.ChoiceField(ObjectiveQuestion.Difficulty.choices, required=False)
    # Not "format": DRF reads that query parameter as the response format.
    question_format = serializers.ChoiceField(ObjectiveQuestion.Format.choices, required=False)
    q = serializers.CharField(max_length=100, required=False, allow_blank=True)
    collection = serializers.IntegerField(required=False)
    state = serializers.ChoiceField(
        ["todas", "nao-respondidas", "refazer", "erradas", "acertadas"], default="todas"
    )


class QuestionCollectionSerializer(BankFilterSerializer):
    """A new caderno: its name and the bank filters whose questions it freezes (D-056)."""

    name = serializers.CharField(max_length=80)


class ObjectiveQuestionSerializer(serializers.ModelSerializer):
    """A question as shown before answering: never its key, explanation, basis or lines
    on the options."""

    discipline = serializers.CharField(source="concept.area.name")
    subject = serializers.CharField(source="concept.name")

    class Meta:
        model = ObjectiveQuestion
        fields = [
            "id",
            "discipline",
            "subject",
            "format",
            "statement",
            "options",
            "board",
            "difficulty",
            "generated_by",
        ]


class MarkdownSerializer(serializers.Serializer):
    markdown = serializers.CharField(trim_whitespace=False)


class ThemeSerializer(serializers.Serializer):
    """The "Novo tema" paste: where it goes, which AI wrote it, and its answer (D-040)."""

    area = serializers.CharField(max_length=120)
    track = serializers.CharField(max_length=120)
    origem = serializers.CharField(max_length=60)
    markdown = serializers.CharField(trim_whitespace=False)

    def validate_origem(self, value):
        # Written into each frontmatter line, so one word: no line break can sneak a key in.
        value = re.sub(r"[\s_]+", "-", value.lower())
        if not re.fullmatch(r"[\w.-]{1,30}", value):
            raise serializers.ValidationError(
                "IA usada: até 30 letras, números, ponto ou hífen, como gemini ou chatgpt."
            )
        return value
