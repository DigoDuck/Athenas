from content import questions
from content.ai import LETTERS
from content.models import (
    Attempt,
    Block,
    Content,
    MockExam,
    PracticeQuestion,
    QuestionCollection,
)
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from organization.models import Subtopic, Track
from organization.owners import owned
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from .memory import memory_panel
from .models import SessionEvent
from .profile import profile
from .serializers import (
    AttemptSerializer,
    MockExamChoiceSerializer,
    MockExamStartSerializer,
    ObjectiveAnswerSerializer,
    PracticeQuestionSerializer,
    ReadingBlockSerializer,
    ReviewSerializer,
    SessionEventSerializer,
    SessionRecallSerializer,
    mock_exam,
)
from .services import (
    choose_in_exam,
    complete_activity,
    expire_exam,
    finish_exam,
    notebook,
    open_home,
    record_attempt,
    record_objective_answer,
    record_review,
    resume_block_order,
    session_closing,
    session_state,
    start_activity,
    subtopic_station,
)


class SessionEventViewSet(viewsets.GenericViewSet):
    """Start and complete activities. No list, update or delete: events are history."""

    serializer_class = SessionEventSerializer

    def get_queryset(self):
        return SessionEvent.objects.filter(owner=self.request.user)

    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            event = start_activity(owner=request.user, **serializer.validated_data)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(event).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        event = self.get_object()
        try:
            complete_activity(event)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_409_CONFLICT)
        return Response(self.get_serializer(event).data)


def _subtopic(request, pk):
    subtopics = owned(Subtopic.objects.select_related("concept__area"), request.user)
    return get_object_or_404(subtopics, pk=pk)


def _blocks(blocks, request):
    return ReadingBlockSerializer(blocks, many=True, context={"owner": request.user}).data


def _generated_by(subtopic):
    # Shown next to the text so generated content never reads as checked (D-032).
    content = Content.objects.filter(subtopic=subtopic).values_list("generated_by", flat=True)
    return content.first() or ""


def _reading_questions(subtopic):
    """Question prompts and latest self-assessment, never the reference answer (spec 4.8.3)."""
    questions = list(
        PracticeQuestion.objects.filter(subtopic=subtopic, archived=False).exclude(
            reference_answer=""
        )
    )
    attempts = list(subtopic.attempts.filter(question__in=questions).order_by("-created_at", "-id"))
    by_question = {}
    counts = {}
    for attempt in attempts:
        counts[attempt.question_id] = counts.get(attempt.question_id, 0) + 1
        by_question.setdefault(attempt.question_id, attempt.self_assessment)
    return [
        {
            "id": q.pk,
            "label": q.label,
            "prompt": q.prompt,
            "attempts_count": counts.get(q.pk, 0),
            "last_assessment": by_question.get(q.pk),
        }
        for q in questions
    ]


class ReadingView(APIView):
    """The blocks in document order and where reading resumes (spec 4.8.1, 4.8.4)."""

    def get(self, request, pk):
        subtopic = _subtopic(request, pk)
        # No content yet is an empty list, so 404 means only that the subtopic does not exist.
        blocks = Block.objects.filter(content__subtopic=subtopic)
        return Response(
            {
                "subtopic": subtopic.name,
                "concept": subtopic.concept.name,
                "generated_by": _generated_by(subtopic),
                "blocks": _blocks(blocks, request),
                "questions": _reading_questions(subtopic),
                # The end of the reading asks for a first recall, and only offers another (D-068).
                "explained": subtopic.attempts.filter(kind=Attempt.Kind.EXPLANATION).exists(),
                "resume_block_order": resume_block_order(subtopic),
                **subtopic_station(subtopic, request.user),
            }
        )


class NotebookView(APIView):
    """Notebook mode: the blocks to copy and one practice prompt (spec 4.8.2, D-036)."""

    def get(self, request, pk):
        subtopic = _subtopic(request, pk)
        page = notebook(subtopic)
        question = page["question"]
        return Response(
            {
                "subtopic": subtopic.name,
                "concept": subtopic.concept.name,
                "generated_by": _generated_by(subtopic),
                "blocks": _blocks(page["blocks"], request),
                "missing": page["missing"],
                # Never the reference answer: the prompt is answered without looking (4.8.2).
                "question": question
                and {"id": question.pk, "label": question.label, "prompt": question.prompt},
                **subtopic_station(subtopic, request.user),
            }
        )


class PracticeView(APIView):
    """Questions with a reference answer and every attempt, newest first (spec 4.8.3)."""

    def get(self, request, pk):
        subtopic = _subtopic(request, pk)
        questions = PracticeQuestion.objects.filter(subtopic=subtopic, archived=False).exclude(
            reference_answer=""
        )
        attempts = subtopic.attempts.order_by("-created_at", "-id")
        mirror = Block.objects.filter(
            content__subtopic=subtopic, kind__in=("Ideia central", "Resumo para o caderno")
        )
        reference_blocks = Block.objects.filter(
            content__subtopic=subtopic, kind__in=("Explicação", "Exemplo", "Confusões comuns")
        )
        sources = Block.objects.filter(content__subtopic=subtopic, kind="Fontes")
        return Response(
            {
                "subtopic": subtopic.name,
                "concept": subtopic.concept.name,
                "generated_by": _generated_by(subtopic),
                "questions": PracticeQuestionSerializer(
                    questions, many=True, context={"owner": request.user}
                ).data,
                "attempts": AttemptSerializer(attempts, many=True).data,
                "mirror_blocks": _blocks(mirror, request),
                "reference_blocks": _blocks(reference_blocks, request),
                "sources_blocks": _blocks(sources, request),
                **subtopic_station(subtopic, request.user),
            }
        )


class AttemptView(APIView):
    """Create-only: attempts are never edited or deleted (spec 3.2)."""

    def post(self, request):
        serializer = AttemptSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        try:
            attempt = record_attempt(**serializer.validated_data)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_409_CONFLICT)
        return Response(AttemptSerializer(attempt).data, status=status.HTTP_201_CREATED)


class ReviewView(APIView):
    """Create-only, like attempts: one rating of one card ends one review event (D-025)."""

    def post(self, request):
        serializer = ReviewSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        try:
            review = record_review(**serializer.validated_data)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_409_CONFLICT)
        return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)


class HomeView(APIView):
    """POST, because each load of the home screen records `app_opened` (DECISIONS.md D-026)."""

    def post(self, request):
        return Response(open_home(request.user))


class ProfileView(APIView):
    """The level in each theme and the days of study (spec 4.13, D-088)."""

    def get(self, request):
        return Response(profile(request.user))


class SessionView(APIView):
    """Read-only: the next step of today's session, for the screens after Início (D-066)."""

    def get(self, request):
        return Response(session_state(request.user))


class SessionClosingView(APIView):
    """Read-only: what the closing screen shows (D-069)."""

    def get(self, request):
        return Response(session_closing(request.user))


class SessionRecallView(APIView):
    """Create-only, like attempts: "o que ficou de hoje?" (D-069)."""

    def post(self, request):
        serializer = SessionRecallSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(owner=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class ObjectiveAnswerView(APIView):
    """Create-only: one answer to one objective question ends one event (D-050)."""

    def post(self, request):
        serializer = ObjectiveAnswerSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        try:
            answer = record_objective_answer(**serializer.validated_data)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_409_CONFLICT)
        return Response(ObjectiveAnswerSerializer(answer).data, status=status.HTTP_201_CREATED)


class MockExamListView(APIView):
    """Simulados (D-056): the last ones, newest first, and starting a new one."""

    def get(self, request):
        exams = owned(MockExam.objects.all(), request.user)
        for exam in exams.filter(finished_at=None, ends_at__lte=timezone.now()):
            expire_exam(exam)
        rows = exams.annotate(
            size=Count("items"),
            right=Count("items", filter=Q(items__answer__correct=True)),
            dropped=Count("items", filter=questions.DROPPED),
        )
        # Said again here: grouping by exam drops the model's own order.
        rows = rows.order_by("-started_at", "-id")[:20]
        return Response(
            [
                {
                    "id": exam.pk,
                    "source": exam.source,
                    "size": exam.size,
                    "started_at": exam.started_at,
                    "ends_at": exam.ends_at,
                    "finished_at": exam.finished_at,
                    "correct": exam.right if exam.finished_at else None,
                    "counted": exam.size - exam.dropped if exam.finished_at else None,
                }
                for exam in rows
            ]
        )

    def post(self, request):
        serializer = MockExamStartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        collection = None
        if data.get("collection"):
            collection = (
                owned(QuestionCollection.objects.all(), request.user)
                .filter(pk=data["collection"])
                .first()
            )
            if collection is None:
                return Response(
                    {"collection": ["Caderno não encontrado."]}, status=status.HTTP_400_BAD_REQUEST
                )
        track = None
        if data.get("track"):
            track = Track.objects.filter(owner=request.user, pk=data["track"]).first()
            if track is None:
                return Response(
                    {"track": ["Tema não encontrado."]}, status=status.HTTP_400_BAD_REQUEST
                )
        try:
            exam = questions.start_exam(
                request.user,
                size=data["size"],
                collection=collection,
                track=track,
                time_limit=data.get("time_limit"),
            )
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_409_CONFLICT)
        return Response(mock_exam(exam), status=status.HTTP_201_CREATED)


def _exam(request, pk):
    return expire_exam(get_object_or_404(owned(MockExam.objects.all(), request.user), pk=pk))


class MockExamDetailView(APIView):
    def get(self, request, pk):
        return Response(mock_exam(_exam(request, pk)))


class MockExamChoiceView(APIView):
    """Saves one draft choice; the key stays hidden until the end."""

    def post(self, request, pk):
        exam = _exam(request, pk)
        serializer = MockExamChoiceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = get_object_or_404(
            exam.items.select_related("question", "exam"),
            position=serializer.validated_data["position"],
        )
        choice = serializer.validated_data["choice"]
        if choice and choice not in LETTERS[item.question.format]:
            return Response(
                {"choice": ["Escolha uma das respostas da questão."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            choose_in_exam(item, choice)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_409_CONFLICT)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MockExamFinishView(APIView):
    def post(self, request, pk):
        return Response(mock_exam(finish_exam(_exam(request, pk))))


class MemoryView(APIView):
    """Read-only: the memory panel (spec 4.12, D-086)."""

    def get(self, request):
        return Response(memory_panel(request.user))
