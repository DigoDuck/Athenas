from django.conf import settings
from django.db import models
from django.utils import timezone
from organization.models import OWNED_BY, Concept, Subtopic

SUBTOPIC_OWNER = "subtopic__concept__area__owner"


class Content(models.Model):
    """The subtopic's Markdown as pasted, always kept (spec 3.2), and its state (spec 4.2.2)."""

    OWNER = SUBTOPIC_OWNER

    class State(models.TextChoices):
        DRAFT = "draft", "rascunho"
        READY = "ready", "pronto"

    subtopic = models.OneToOneField(Subtopic, on_delete=models.PROTECT, related_name="content")
    raw_markdown = models.TextField()
    state = models.CharField(max_length=5, choices=State, default=State.DRAFT)
    # Frontmatter `origem` of the saved text ("claude"); empty is Diogo's own text (D-032).
    generated_by = models.CharField(max_length=30, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.subtopic_id} {self.state}"


class Block(models.Model):
    """One `##` section. Rebuilt on every import; blocks have no identity of their own (4.2.6)."""

    OWNER = "content__" + SUBTOPIC_OWNER

    content = models.ForeignKey(Content, on_delete=models.CASCADE, related_name="blocks")
    order = models.PositiveIntegerField()
    kind = models.CharField(max_length=30)
    heading = models.TextField(blank=True)
    body = models.TextField(blank=True)
    # Carried over on re-import by identical text, never by heading (DECISIONS.md D-015).
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["content_id", "order"]

    def __str__(self):
        return f"{self.order} {self.kind}"


class Image(models.Model):
    """A picture a block shows with `![legenda](/api/images/<name>/)` (DECISIONS.md D-033).

    The bytes live in the database so the app works offline and every backup carries them.
    """

    OWNER = "owner"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, **OWNED_BY)
    name = models.CharField(max_length=80)
    media_type = models.CharField(max_length=13)
    data = models.BinaryField()
    # "claude" for a diagram an AI drew; empty for a real picture, which then needs the rest.
    generated_by = models.CharField(max_length=30, blank=True, default="")
    source_url = models.URLField(max_length=500, blank=True, default="")
    author = models.CharField(max_length=200, blank=True, default="")
    license = models.CharField(max_length=100, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "name"], name="image_name_unique_per_owner"),
        ]

    def __str__(self):
        return self.name


class PracticeQuestion(models.Model):
    """Identity is the label (`P1`...) inside a subtopic (spec 3.3, item 2, and `[C2]`)."""

    OWNER = SUBTOPIC_OWNER

    subtopic = models.ForeignKey(Subtopic, on_delete=models.PROTECT, related_name="questions")
    label = models.CharField(max_length=10)
    prompt = models.TextField()
    reference_answer = models.TextField(blank=True)
    archived = models.BooleanField(default=False)

    class Meta:
        ordering = ["subtopic_id", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["subtopic", "label"], name="question_label_unique_per_subtopic"
            ),
        ]

    def __str__(self):
        return self.label


class Attempt(models.Model):
    """Never edited or deleted by the app (spec 3.2)."""

    OWNER = SUBTOPIC_OWNER

    class Kind(models.TextChoices):
        QUESTION = "question", "pergunta"
        EXPLANATION = "explanation", "explicação"

    class SelfAssessment(models.TextChoices):
        RIGHT = "right", "acertei"
        PARTIAL = "partial", "parcial"
        WRONG = "wrong", "errei"

    subtopic = models.ForeignKey(Subtopic, on_delete=models.PROTECT, related_name="attempts")
    kind = models.CharField(max_length=12, choices=Kind)
    question = models.ForeignKey(
        PracticeQuestion, null=True, blank=True, on_delete=models.PROTECT, related_name="attempts"
    )
    text = models.TextField()
    self_assessment = models.CharField(max_length=7, choices=SelfAssessment)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.kind} {self.self_assessment}"


class Flashcard(models.Model):
    """A card from the Markdown (label `C1`... inside a subtopic) or a manual one (D-018)."""

    OWNER = (SUBTOPIC_OWNER, "concept__area__owner")

    class Origin(models.TextChoices):
        MARKDOWN = "markdown", "markdown"
        MANUAL = "manual", "manual"

    class State(models.TextChoices):
        PENDING = "pending", "pendente"
        ACTIVE = "active", "ativo"
        SUSPENDED = "suspended", "suspenso"
        REJECTED = "rejected", "rejeitado"

    origin = models.CharField(max_length=8, choices=Origin, default=Origin.MARKDOWN)
    subtopic = models.ForeignKey(
        Subtopic, null=True, blank=True, on_delete=models.PROTECT, related_name="flashcards"
    )
    concept = models.ForeignKey(
        Concept, null=True, blank=True, on_delete=models.PROTECT, related_name="flashcards"
    )
    label = models.CharField(max_length=10, blank=True)
    front = models.TextField()
    back = models.TextField()
    state = models.CharField(max_length=9, choices=State, default=State.PENDING)
    # Where the card goes back to when its label returns to the Markdown (spec 4.2.6, Q8).
    state_before_suspension = models.CharField(max_length=9, blank=True, default="")
    # Py-FSRS state as `Card.to_dict()` gives it; `due` mirrors it for the queue (D-018).
    fsrs_card = models.JSONField(null=True, blank=True)
    due = models.DateTimeField(null=True, blank=True, db_index=True)
    # "Reportar erro": suspended for its owner until its text changes (D-048).
    reported_at = models.DateTimeField(null=True, blank=True)
    report_note = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["subtopic_id", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["subtopic", "label"],
                condition=models.Q(origin="markdown"),
                name="card_label_unique_per_subtopic",
            ),
            models.CheckConstraint(
                condition=models.Q(subtopic__isnull=False, concept__isnull=True)
                | models.Q(origin="manual", subtopic__isnull=True, concept__isnull=False),
                name="card_on_subtopic_or_manual_on_concept",
            ),
        ]

    def __str__(self):
        return self.label or f"manual {self.pk}"


class ReviewLog(models.Model):
    """One rating of one card. Rating or editing a card never erases these (spec 3.3, item 5)."""

    OWNER = tuple(f"flashcard__{path}" for path in Flashcard.OWNER)

    class Rating(models.TextChoices):
        AGAIN = "again", "errei"
        HARD = "hard", "parcial"
        GOOD = "good", "acertei"

    flashcard = models.ForeignKey(Flashcard, on_delete=models.PROTECT, related_name="reviews")
    rating = models.CharField(max_length=5, choices=Rating)
    reviewed_at = models.DateTimeField(default=timezone.now)
    # `ReviewLog.to_dict()` from Py-FSRS; empty only on rows from before D-018.
    fsrs_log = models.JSONField(null=True, blank=True)

    class Meta:
        ordering = ["reviewed_at", "id"]

    def __str__(self):
        return f"{self.flashcard_id} {self.rating}"


class DailyReviewQueue(models.Model):
    """The largest capped queue offered on a Bahia day, for spec 4.11.3 (DECISIONS.md D-041)."""

    OWNER = "owner"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, **OWNED_BY)
    day = models.DateField()
    # Distinct cards: those already rated that day plus those still to see (D-022).
    offered = models.PositiveIntegerField()

    class Meta:
        ordering = ["day"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "day"], name="review_queue_day_per_owner"),
        ]

    def __str__(self):
        return f"{self.day} {self.offered}"


class Generation(models.Model):
    """One "Gerar com IA" run (D-049): the request, Claude's answer, and what it cost.

    The answer only fills the "Novo tema" box; nothing is imported until the person checks it.
    """

    OWNER = "owner"

    class Status(models.TextChoices):
        RUNNING = "running", "gerando"
        DONE = "done", "pronta"
        FAILED = "failed", "falhou"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, **OWNED_BY)
    request = models.TextField()
    status = models.CharField(max_length=7, choices=Status, default=Status.RUNNING)
    answer = models.TextField(blank=True, default="")
    error = models.TextField(blank=True, default="")
    # The model that answered: a refusal fallback can hand the run to another one.
    model = models.CharField(max_length=60, blank=True, default="")
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    searches = models.PositiveIntegerField(default=0)
    cost_usd = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.pk} {self.status}"
