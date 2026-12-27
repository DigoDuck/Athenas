from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

OWNED_BY = {"on_delete": models.PROTECT}


class Area(models.Model):
    OWNER = "owner"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, **OWNED_BY)
    name = models.CharField("nome", max_length=120)

    class Meta:
        verbose_name = "área"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "name"],
                name="area_name_unique_per_owner",
                violation_error_message="Já existe uma área com este nome.",
            ),
        ]

    def __str__(self):
        return self.name


class Concept(models.Model):
    OWNER = "area__owner"

    area = models.ForeignKey(Area, on_delete=models.PROTECT, related_name="concepts")
    name = models.CharField(max_length=160)
    objective = models.TextField(blank=True)

    class Meta:
        ordering = ["area__name", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["area", "name"],
                name="concept_name_unique_per_area",
                violation_error_message="Já existe um conceito com este nome nesta área.",
            ),
        ]

    def __str__(self):
        return self.name


class Subtopic(models.Model):
    OWNER = "concept__area__owner"

    class Level(models.TextChoices):
        UNSET = "", "não definido"
        BEGINNER = "iniciante", "iniciante"
        INTERMEDIATE = "intermediario", "intermediário"
        ADVANCED = "avancado", "avançado"
        EXPERT = "especialista", "especialista"

    class Difficulty(models.TextChoices):
        UNSET = "unset", "não definida"
        EASY = "easy", "fácil"
        HARD = "hard", "difícil"

    class StudyStatus(models.TextChoices):
        NOT_STARTED = "not_started", "não iniciado"
        IN_PROGRESS = "in_progress", "em andamento"
        COMPLETED = "completed", "concluído"

    concept = models.ForeignKey(Concept, on_delete=models.PROTECT, related_name="subtopics")
    name = models.CharField(max_length=160)
    order = models.PositiveIntegerField(default=0)
    # The four classification fields are independent of each other (spec 3.2).
    level = models.CharField(max_length=20, choices=Level, blank=True, default=Level.UNSET)
    perceived_difficulty = models.CharField(
        max_length=10, choices=Difficulty, default=Difficulty.UNSET
    )
    study_status = models.CharField(
        max_length=12, choices=StudyStatus, default=StudyStatus.NOT_STARTED
    )
    review_needed = models.BooleanField(default=False)
    # When it was last confirmed completed, for spec 4.11.3; empty when it is not completed.
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["concept_id", "order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["concept", "name"],
                name="subtopic_name_unique_per_concept",
                violation_error_message="Já existe um subtema com este nome neste conceito.",
            ),
        ]

    def __str__(self):
        return self.name


class Track(models.Model):
    OWNER = "owner"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, **OWNED_BY)
    name = models.CharField("nome", max_length=120)
    # The catalog course this track was copied from, and its version then (D-048).
    course = models.CharField(max_length=80, blank=True, default="")
    course_version = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        verbose_name = "trilha"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "name"],
                name="track_name_unique_per_owner",
                violation_error_message="Já existe uma trilha com este nome.",
            ),
        ]

    def __str__(self):
        return self.name


class Step(models.Model):
    """One concept's position in a track. A concept appears once per track."""

    OWNER = "track__owner"

    track = models.ForeignKey(Track, on_delete=models.CASCADE, related_name="steps")
    concept = models.ForeignKey(Concept, on_delete=models.CASCADE, related_name="steps")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["track_id", "order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["track", "concept"], name="step_concept_once_per_track"
            ),
        ]

    def __str__(self):
        return f"{self.track_id}:{self.order}:{self.concept_id}"


class Settings(models.Model):
    """One row per person. Read it through `Settings.load(owner)`."""

    OWNER = "owner"

    owner = models.OneToOneField(settings.AUTH_USER_MODEL, related_name="+", **OWNED_BY)
    review_cap = models.PositiveIntegerField(default=20)
    new_card_cap = models.PositiveIntegerField(default=5)
    desired_retention = models.FloatField(
        default=0.9, validators=[MinValueValidator(0.01), MaxValueValidator(0.99)]
    )
    pomodoro_focus_minutes = models.PositiveIntegerField(
        default=25, validators=[MinValueValidator(1), MaxValueValidator(180)]
    )
    pomodoro_break_minutes = models.PositiveIntegerField(
        default=5, validators=[MinValueValidator(1), MaxValueValidator(60)]
    )
    # The person's day (D-083): the time zone it is counted in and the hour it turns at. Read
    # through `organization.days`. The database defaults keep older code inserting the row.
    timezone = models.CharField(max_length=64, default="America/Bahia", db_default="America/Bahia")
    day_start_hour = models.PositiveSmallIntegerField(
        default=0, db_default=0, validators=[MaxValueValidator(23)]
    )
    # The plan of when and where (D-084) and the week's optional goal (D-085), all off by default.
    plan_cue = models.CharField(max_length=120, blank=True, default="", db_default="")
    plan_action = models.CharField(max_length=120, blank=True, default="", db_default="")
    plan_fallback = models.CharField(max_length=160, blank=True, default="", db_default="")
    plan_time = models.TimeField(null=True, blank=True)
    plan_answered_at = models.DateTimeField(null=True, blank=True)
    weekly_goal_days = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(7)]
    )

    class Meta:
        verbose_name_plural = "settings"

    def __str__(self):
        return "Settings"

    @classmethod
    def load(cls, owner):
        return cls.objects.get_or_create(owner=owner)[0]
