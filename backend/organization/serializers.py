from zoneinfo import available_timezones

from django.db import connection, transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework import serializers

from . import days, plan, services
from .models import Area, Concept, Settings, Step, Subtopic, Track
from .owners import OwnedRelations

# The signed-in person, so a new area or track is theirs and its name unique among theirs.
OWNER = serializers.HiddenField(default=serializers.CurrentUserDefault())


class AreaSerializer(serializers.ModelSerializer):
    owner = OWNER

    class Meta:
        model = Area
        fields = ["id", "name", "owner"]


class ConceptSerializer(OwnedRelations, serializers.ModelSerializer):
    study_status = serializers.SerializerMethodField()

    class Meta:
        model = Concept
        fields = ["id", "area", "name", "objective", "study_status"]

    def get_study_status(self, concept):
        return services.concept_status(concept)


class SubtopicSerializer(OwnedRelations, serializers.ModelSerializer):
    has_cards_due = serializers.SerializerMethodField()
    pending_cards_count = serializers.SerializerMethodField()

    class Meta:
        model = Subtopic
        fields = [
            "id",
            "concept",
            "name",
            "order",
            "level",
            "perceived_difficulty",
            "study_status",
            "review_needed",
            "has_cards_due",
            "pending_cards_count",
        ]
        # Only the rules of spec 4.4 change it (DECISIONS.md D-024).
        read_only_fields = ["order", "study_status"]

    def get_has_cards_due(self, subtopic):
        due = self.context.get("due_subtopics")
        return subtopic.pk in due if due is not None else False

    def get_pending_cards_count(self, subtopic):
        counts = self.context.get("pending_counts")
        if counts is not None:
            return counts.get(subtopic.pk, 0)
        return subtopic.flashcards.filter(state="pending").count()

    def create(self, validated_data):
        # Appended after the existing subtopics of the concept.
        with transaction.atomic():
            # Lock the concept row so two inserts cannot take the same position.
            Concept.objects.select_for_update().get(pk=validated_data["concept"].pk)
            siblings = Subtopic.objects.filter(concept=validated_data["concept"])
            last = siblings.aggregate(last=Max("order"))["last"]
            validated_data["order"] = 0 if last is None else last + 1
            return super().create(validated_data)


class SubtopicDetailSerializer(SubtopicSerializer):
    """Adds the suggestion and continuation target, computed for one subtopic at a time."""

    completion_suggested = serializers.SerializerMethodField()
    next_up = serializers.SerializerMethodField()
    completion_reason = serializers.SerializerMethodField()

    class Meta(SubtopicSerializer.Meta):
        fields = [
            *SubtopicSerializer.Meta.fields,
            "completion_suggested",
            "next_up",
            "completion_reason",
        ]

    def get_completion_suggested(self, subtopic):
        return services.completion_suggested(subtopic)

    def get_next_up(self, subtopic):
        owner = self.context["request"].user if "request" in self.context else self.context["owner"]
        return services.next_for_subtopic(subtopic, owner)

    def get_completion_reason(self, subtopic):
        return services.completion_reason(subtopic)


class StepSerializer(OwnedRelations, serializers.ModelSerializer):
    concept_name = serializers.CharField(source="concept.name", read_only=True)
    area_name = serializers.CharField(source="concept.area.name", read_only=True)
    concept_status = serializers.SerializerMethodField()

    class Meta:
        model = Step
        fields = ["id", "track", "concept", "concept_name", "area_name", "concept_status", "order"]
        read_only_fields = ["order"]
        # The unique (track, concept) constraint is reported as a field error by default.
        validators = []

    def validate(self, attrs):
        if Step.objects.filter(track=attrs["track"], concept=attrs["concept"]).exists():
            raise serializers.ValidationError("Este conceito já está na trilha.")
        return attrs

    def create(self, validated_data):
        with transaction.atomic():
            # Lock the track row so two inserts cannot take the same position.
            Track.objects.select_for_update().get(pk=validated_data["track"].pk)
            # Again under the lock: a double click passes validate() twice (DECISIONS.md D-039).
            self.validate(validated_data)
            last = Step.objects.filter(track=validated_data["track"]).aggregate(last=Max("order"))
            validated_data["order"] = 0 if last["last"] is None else last["last"] + 1
            return super().create(validated_data)

    def get_concept_status(self, step):
        return services.concept_status(step.concept)


class TrackSerializer(serializers.ModelSerializer):
    owner = OWNER
    steps = StepSerializer(many=True, read_only=True)
    next_step = serializers.SerializerMethodField()

    class Meta:
        model = Track
        fields = ["id", "name", "owner", "steps", "next_step"]

    def get_next_step(self, track):
        step = services.next_step(track)
        return step.pk if step else None


def _bounds(low, high, message=None):
    # Our own message: DRF's pt-BR one reads "Certifque-se".
    message = message or f"Use um valor entre {low} e {high}."
    return {
        "min_value": low,
        "max_value": high,
        "error_messages": {"min_value": message, "max_value": message},
    }


def _at_most(length):
    return {"error_messages": {"max_length": f"Use até {length} caracteres."}}


# Writing any of these answers the week's invitation: the person has just looked at the plan.
PLAN_FIELDS = ("plan_cue", "plan_action", "plan_fallback", "plan_time", "weekly_goal_days")


class SettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Settings
        fields = [
            "review_cap",
            "new_card_cap",
            "desired_retention",
            "pomodoro_focus_minutes",
            "pomodoro_break_minutes",
            "timezone",
            "day_start_hour",
            *PLAN_FIELDS,
            "plan_answered_at",
        ]
        read_only_fields = ["plan_answered_at"]
        # Bounds a typo cannot cross (DECISIONS.md D-037); the model keeps the wider ones.
        extra_kwargs = {
            "review_cap": _bounds(1, 200),
            "new_card_cap": _bounds(0, 200),
            # The screen shows a percentage; "%%" because Django interpolates the message.
            "desired_retention": _bounds(0.7, 0.97, "Use um valor entre 70%% e 97%%."),
            "pomodoro_focus_minutes": _bounds(1, 180),
            "pomodoro_break_minutes": _bounds(1, 60),
            "day_start_hour": _bounds(0, 6),
            "plan_cue": _at_most(120),
            "plan_action": _at_most(120),
            "plan_fallback": _at_most(160),
            "plan_time": {
                "format": "%H:%M",
                "error_messages": {"invalid": "Use uma hora completa, como 07:30."},
            },
            "weekly_goal_days": _bounds(1, 7),
        }

    def validate_timezone(self, value):
        # A device says "Area/City" or UTC. Other names are in one system's list and not another's.
        value = days.current_zone_name(value) if "/" in value or value == "UTC" else ""
        # Python and PostgreSQL both turn instants into the person's days, each with its own list.
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_timezone_names WHERE name = %s", [value])
            known = cursor.fetchone() and value in available_timezones()
        if not known:
            raise serializers.ValidationError(
                "O Athenas não reconhece este fuso horário. Recarregue a página para voltar ao "
                "que estava salvo."
            )
        return value

    # A part with no word in it says nothing: it is stored empty, so the sentence has no gap.
    def validate_plan_cue(self, value):
        return value if plan.cue_of(value) else ""

    def validate_plan_action(self, value):
        return value if plan.action_of(value) else ""

    def validate_plan_fallback(self, value):
        return value if plan.fallback_of(value) else ""

    def validate(self, attrs):
        # New cards take their slots inside the review cap (D-022), so a larger number does nothing.
        review_cap = attrs.get("review_cap", self.instance.review_cap)
        new_card_cap = attrs.get("new_card_cap", self.instance.new_card_cap)
        if new_card_cap > review_cap:
            raise serializers.ValidationError(
                {"new_card_cap": "Use até o limite de revisões por dia, que já inclui os novos."}
            )
        cue = attrs.get("plan_cue", self.instance.plan_cue)
        action = attrs.get("plan_action", self.instance.plan_action)
        if bool(cue) != bool(action):
            gap = "plan_action" if cue else "plan_cue"
            raise serializers.ValidationError(
                {gap: "Complete a frase, ou deixe as duas partes vazias."}
            )
        return attrs

    def update(self, instance, validated_data):
        if any(
            validated_data.get(name, getattr(instance, name)) != getattr(instance, name)
            for name in PLAN_FIELDS
        ):
            validated_data["plan_answered_at"] = timezone.now()
        return super().update(instance, validated_data)
