from dataclasses import asdict

from activity.services import review_cap_today
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from organization.models import Subtopic, Track
from organization.owners import owned
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from . import ai, questions
from .models import Content, Flashcard, Generation, Image, ObjectiveQuestion
from .parser import Target, parse_markdown
from .serializers import (
    BankFilterSerializer,
    ContentSerializer,
    FlashcardSerializer,
    GenerationRequestSerializer,
    GenerationSerializer,
    ImageUploadSerializer,
    ManualCardSerializer,
    ManualCardUpdateSerializer,
    MarkdownSerializer,
    ObjectiveQuestionSerializer,
    QuestionCollectionSerializer,
    QuestionRequestSerializer,
    ReportSerializer,
    ThemeSerializer,
)
from .services import (
    GENERATIONS_PER_DAY,
    QUESTIONS,
    THEORY,
    approve_card,
    catalog,
    create_manual_card,
    expire_generation,
    generations_left,
    import_content,
    import_theme,
    reject_card,
    report_card,
    review_queue,
    reviews_today,
    reviews_today_peek,
    save_image,
    start_course,
    start_generation,
    update_manual_card,
)

NO_KEY = (
    "A geração com IA não está ligada neste servidor: falta a variável ANTHROPIC_API_KEY no "
    "serviço backend. Copiar o pedido e colar a resposta continua valendo."
)


def _parse_request(request, subtopic):
    serializer = MarkdownSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    concept = subtopic.concept
    target = Target(area=concept.area.name, conceito=concept.name, subtema=subtopic.name)
    parsed = parse_markdown(serializer.validated_data["markdown"], target)
    images = Image.objects.filter(owner=request.user, name__in=parsed.images)
    stored = set(images.values_list("name", flat=True))
    parsed.warnings += [f"Imagem não encontrada: {n}" for n in parsed.images if n not in stored]
    return parsed


def _preview(parsed):
    data = asdict(parsed)
    data.pop("raw")
    for item, callout in zip(data["callouts"], parsed.callouts, strict=True):
        item["unsourced"] = callout.unsourced
    return data


def _subtopic(request, pk):
    subtopics = owned(Subtopic.objects.select_related("concept__area"), request.user)
    return get_object_or_404(subtopics, pk=pk)


class ContentView(APIView):
    """The subtopic's Markdown: read it, or save it (spec 4.2.1)."""

    def get(self, request, pk):
        content = get_object_or_404(owned(Content.objects, request.user), subtopic_id=pk)
        return Response(ContentSerializer(content).data)

    def put(self, request, pk):
        subtopic = _subtopic(request, pk)
        parsed = _parse_request(request, subtopic)
        if parsed.errors:
            # Duplicate labels block the save (spec 4.2.7).
            return Response(_preview(parsed), status=status.HTTP_400_BAD_REQUEST)
        # `base` is the saved text the editor started from (null: none); theme.py sends none.
        contents = Content.objects.filter(subtopic=subtopic)
        with transaction.atomic():
            # One save of a subtopic at a time, so two editors never both pass the check.
            Subtopic.objects.select_for_update().get(pk=subtopic.pk)
            stored = contents.values_list("raw_markdown", flat=True).first()
            if "base" in request.data and request.data["base"] != stored:
                return Response(
                    {
                        "detail": "O conteúdo salvo mudou depois que você abriu o editor. Seu "
                        "texto continua aqui; salve de novo para substituir o que está salvo.",
                        "raw_markdown": stored,
                    },
                    status=status.HTTP_409_CONFLICT,
                )
            import_content(subtopic, parsed)
        return Response(ContentSerializer(subtopic.content).data)


class ContentPreviewView(APIView):
    """Parses without saving anything."""

    def post(self, request, pk):
        return Response(_preview(_parse_request(request, _subtopic(request, pk))))


class ThemeView(APIView):
    """A pasted AI answer: `preview/` reports, the bare path creates (D-040)."""

    save = True

    def post(self, request):
        serializer = ThemeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        report = import_theme(owner=request.user, **serializer.validated_data, save=self.save)
        if not self.save:
            return Response(report)
        if "track" not in report:
            return Response(report, status=status.HTTP_400_BAD_REQUEST)
        return Response(report, status=status.HTTP_201_CREATED)


class ImageView(APIView):
    """One stored image: its bytes, or an upload that creates or replaces it (D-033)."""

    def get(self, request, name):
        image = get_object_or_404(Image, owner=request.user, name=name)
        response = HttpResponse(bytes(image.data), content_type=image.media_type)
        # An SVG opened on its own must not run scripts or fetch anything: it is shown offline.
        response["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'"
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "no-cache"
        return response

    def put(self, request, name):
        serializer = ImageUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            created = save_image(request.user, name, **serializer.validated_data)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {"name": name}, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )


class FlashcardViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = FlashcardSerializer
    lookup_value_regex = r"\d+"

    def get_queryset(self):
        cards = owned(
            Flashcard.objects.select_related(
                "subtopic__concept__area", "subtopic__content", "concept__area"
            ),
            self.request.user,
        )
        if subtopic := self.request.query_params.get("subtopic"):
            if not subtopic.isdecimal():
                raise ValidationError({"subtopic": "Informe o id do subtema."})
            cards = cards.filter(subtopic_id=subtopic)
        if state := self.request.query_params.get("state"):
            cards = cards.filter(state=state)
        return cards

    def create(self, request):
        """Manual cards only; Markdown cards come from importing the content."""
        serializer = ManualCardSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        try:
            card = create_manual_card(**serializer.validated_data)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(FlashcardSerializer(card).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, pk=None):
        """Edit a manual card's front or back while keeping its history intact (spec 3.3)."""
        card = self.get_object()
        serializer = ManualCardUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        text = {"front": card.front, "back": card.back, **serializer.validated_data}
        try:
            update_manual_card(card, **text)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_409_CONFLICT)
        return Response(FlashcardSerializer(card).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._decide(approve_card)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._decide(reject_card)

    @action(detail=True, methods=["post"])
    def report(self, request, pk=None):
        serializer = ReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self._decide(lambda card: report_card(card, serializer.validated_data["note"]))

    def _decide(self, decide):
        card = self.get_object()
        try:
            decide(card)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_409_CONFLICT)
        return Response(FlashcardSerializer(card).data)


class ReviewTodayView(APIView):
    """Today's queue within the caps, and the home screen's N; never overdue totals (4.6.4)."""

    def get(self, request):
        # A return session offers at most 5 reviews; they count toward the day's cap (4.7).
        cap = review_cap_today(request.user)
        cards = FlashcardSerializer(review_queue(request.user, return_cap=cap), many=True).data
        return Response({"count": reviews_today(request.user, return_cap=cap), "cards": cards})


class NavSummaryView(APIView):
    """Read-only counts for the navigation bar; never writes DailyReviewQueue (D-041)."""

    def get(self, request):
        cap = review_cap_today(request.user)
        pending = owned(Flashcard.objects.filter(state=Flashcard.State.PENDING), request.user)
        studied_pending = pending.exclude(
            subtopic__study_status=Subtopic.StudyStatus.NOT_STARTED
        ).count()
        return Response(
            {
                "reviews_today": reviews_today_peek(request.user, return_cap=cap),
                "pending_cards": pending.count(),
                "studied_pending_cards": studied_pending,
            }
        )


class CourseListView(APIView):
    """The catalog, and which courses this person has started (D-048)."""

    def get(self, request):
        tracks = Track.objects.filter(owner=request.user).exclude(course="")
        started = {
            course: (pk, version)
            for course, pk, version in tracks.values_list("course", "pk", "course_version")
        }
        return Response(
            [
                {
                    "slug": slug,
                    "name": course["track"],
                    "area": course["area"],
                    "description": course.get("description", ""),
                    "subtopics": sum(len(c["subtopics"]) for c in course["concepts"]),
                    "version": course["version"],
                    "checked_on": course["checked_on"],
                    "track": started.get(slug, (None, None))[0],
                    "track_version": started.get(slug, (None, None))[1],
                }
                for slug, course in catalog().items()
            ]
        )


class CourseStartView(APIView):
    """Começar este curso: the copy lands in this person's data, or tops up an earlier one."""

    def post(self, request, slug):
        try:
            track = start_course(request.user, slug)
        except LookupError as error:
            raise Http404 from error
        return Response({"track": track.pk}, status=status.HTTP_201_CREATED)


class GenerationView(APIView):
    """Gerar com IA (D-049): whether it is on and today's runs left; POST starts one."""

    def get(self, request):
        return Response(
            {
                "enabled": ai.enabled(),
                "left": generations_left(request.user),
                "limit": GENERATIONS_PER_DAY[THEORY],
            }
        )

    def post(self, request):
        serializer = GenerationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not ai.enabled():
            return Response({"detail": NO_KEY}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        try:
            job = start_generation(request.user, serializer.validated_data["request"])
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        return Response(GenerationSerializer(job).data, status=status.HTTP_201_CREATED)


class GenerationDetailView(APIView):
    """One run, which the screen polls until it ends."""

    def get(self, request, pk):
        job = get_object_or_404(owned(Generation.objects.all(), request.user), pk=pk)
        return Response(GenerationSerializer(expire_generation(job)).data)


class ObjectiveQuestionListView(APIView):
    """The bank (D-050): the ids that match the filters, in order, the filter choices, and the
    state of "Gerar questões". The screen opens one question at a time."""

    def get(self, request):
        filters = BankFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        ids = questions.bank(request.user, **filters.validated_data).values_list("id", flat=True)
        running = (
            Generation.objects.filter(
                owner=request.user, kind=QUESTIONS, status=Generation.Status.RUNNING
            )
            .order_by("-created_at")
            .first()
        )
        if running and expire_generation(running).status != Generation.Status.RUNNING:
            running = None
        return Response(
            {
                "ids": list(ids),
                **questions.facets(request.user),
                "generation": {
                    "enabled": ai.enabled(),
                    "left": generations_left(request.user, QUESTIONS),
                    "limit": GENERATIONS_PER_DAY[QUESTIONS],
                    "per_run": questions.PER_RUN,
                    "running": running and running.pk,
                },
            }
        )


def _question(request, pk, **filters):
    rows = owned(ObjectiveQuestion.objects.filter(**filters), request.user)
    return get_object_or_404(rows.select_related("concept__area"), pk=pk)


class ObjectiveQuestionDetailView(APIView):
    """One question of the bank, without its key."""

    def get(self, request, pk):
        question = _question(request, pk, status=ObjectiveQuestion.Status.ACTIVE)
        return Response(ObjectiveQuestionSerializer(question).data)


class ObjectiveQuestionReportView(APIView):
    """ "Gabarito errado": takes the question out of the bank and keeps it for review."""

    def post(self, request, pk):
        question = _question(request, pk)
        serializer = ReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            questions.report(question, serializer.validated_data["note"])
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_409_CONFLICT)
        return Response(status=status.HTTP_204_NO_CONTENT)


class QuestionCollectionListView(APIView):
    """Cadernos de questões (D-056): list them, or freeze the bank's current filters as one."""

    def get(self, request):
        rows = questions.collections(request.user)
        return Response([{"id": c.pk, "name": c.name, "size": c.size} for c in rows])

    def post(self, request):
        serializer = QuestionCollectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            collection = questions.save_collection(request.user, **serializer.validated_data)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_409_CONFLICT)
        size = collection.items.count()
        return Response(
            {"id": collection.pk, "name": collection.name, "size": size},
            status=status.HTTP_201_CREATED,
        )


class QuestionCollectionDetailView(APIView):
    """Deleting a caderno keeps its questions and every answer; simulados keep their copy."""

    def delete(self, request, pk):
        get_object_or_404(questions.collections(request.user), pk=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ObjectiveQuestionPerformanceView(APIView):
    """Desempenho (D-055): answers and accuracy per discipline and subject, read only."""

    def get(self, request):
        return Response(questions.performance(request.user))


class ObjectiveQuestionGenerateView(APIView):
    """Starts a run of 10 questions, checked blind before they reach the bank."""

    def post(self, request):
        serializer = QuestionRequestSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        if not ai.enabled():
            return Response({"detail": NO_KEY}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        text, params = questions.request_for(**serializer.validated_data)
        try:
            job = start_generation(request.user, text, kind=QUESTIONS, params=params)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        return Response(GenerationSerializer(job).data, status=status.HTTP_201_CREATED)
