from django.db import transaction
from django.db.models import ProtectedError
from django.http import HttpResponse
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from . import plan, services
from .days import day_of
from .models import Area, Concept, Settings, Step, Subtopic, Track
from .owners import owned, owner_export
from .serializers import (
    AreaSerializer,
    ConceptSerializer,
    SettingsSerializer,
    StepSerializer,
    SubtopicDetailSerializer,
    SubtopicSerializer,
    TrackSerializer,
)

# Prefetching subtopics lets the derived concept status skip one query per concept.
TRACKS = Track.objects.prefetch_related("steps__concept__area", "steps__concept__subtopics")


class OwnedMixin:
    """Lists and ids reach only the signed-in person's rows; another's id is a 404 (D-046)."""

    def get_queryset(self):
        return owned(super().get_queryset(), self.request.user)


class ProtectedDeleteMixin:
    """A parent that still has children is never deleted: nothing is erased silently."""

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": "Isto ainda tem itens dentro. Remova-os antes."},
                status=status.HTTP_409_CONFLICT,
            )


class AreaViewSet(OwnedMixin, ProtectedDeleteMixin, viewsets.ModelViewSet):
    queryset = Area.objects.all()
    serializer_class = AreaSerializer


class ConceptViewSet(OwnedMixin, ProtectedDeleteMixin, viewsets.ModelViewSet):
    queryset = Concept.objects.select_related("area").prefetch_related("subtopics")
    serializer_class = ConceptSerializer


class SubtopicViewSet(OwnedMixin, ProtectedDeleteMixin, viewsets.ModelViewSet):
    queryset = Subtopic.objects.select_related("concept__area")

    def get_serializer_class(self):
        return SubtopicSerializer if self.action == "list" else SubtopicDetailSerializer

    def get_serializer_context(self):
        from activity.services import review_cap_today
        from content.models import Flashcard
        from content.services import today_queue_peek
        from django.db.models import Count

        context = super().get_serializer_context()
        # Only the list shows these badges; a write or a detail read skips the queue.
        if self.action != "list":
            return context
        user = self.request.user
        cap = review_cap_today(user)
        context["due_subtopics"] = {
            card.subtopic_id
            for card in today_queue_peek(user, return_cap=cap)
            if card.subtopic_id is not None
        }
        pending = (
            owned(Flashcard.objects.filter(state=Flashcard.State.PENDING), user)
            .exclude(subtopic=None)
            .values("subtopic_id")
            .annotate(total=Count("id"))
        )
        context["pending_counts"] = dict(pending.values_list("subtopic_id", "total"))
        return context

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        return self._change_status(services.complete_subtopic)

    @action(detail=True, methods=["post"])
    def reopen(self, request, pk=None):
        return self._change_status(services.reopen_subtopic)

    def _change_status(self, change):
        subtopic = self.get_object()
        try:
            change(subtopic)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_409_CONFLICT)
        return Response(self.get_serializer(subtopic).data)


class TrackViewSet(OwnedMixin, viewsets.ModelViewSet):
    queryset = TRACKS
    serializer_class = TrackSerializer


class StepViewSet(
    OwnedMixin,
    mixins.CreateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Step.objects.select_related("concept__area")
    serializer_class = StepSerializer

    @action(detail=True, methods=["post"])
    def move(self, request, pk=None):
        direction = request.data.get("direction") if isinstance(request.data, dict) else None
        if direction not in ("up", "down"):
            return Response(
                {"direction": ['Use "up" ou "down".']}, status=status.HTTP_400_BAD_REQUEST
            )
        with transaction.atomic():
            step = self.get_object()
            Track.objects.select_for_update().get(pk=step.track_id)
            steps = list(Step.objects.filter(track_id=step.track_id))
            index = next(i for i, s in enumerate(steps) if s.pk == step.pk)
            other = index - 1 if direction == "up" else index + 1
            if 0 <= other < len(steps):
                steps[index], steps[other] = steps[other], steps[index]
            # Renumber the whole track so gaps left by removed steps never matter.
            for position, s in enumerate(steps):
                s.order = position
            Step.objects.bulk_update(steps, ["order"])
        track = TRACKS.get(pk=step.track_id)
        return Response(TrackSerializer(track).data)


class SettingsView(APIView):
    def get(self, request):
        return Response(SettingsSerializer(Settings.load(request.user)).data)

    def patch(self, request):
        serializer = SettingsSerializer(
            Settings.load(request.user), data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class PlanAnswerView(APIView):
    def post(self, request):
        plan.answer_invitation(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PlanReminderView(APIView):
    def get(self, request):
        text = plan.reminder(request.user)
        if text is None:
            return Response(
                {"detail": "Complete seu plano e a hora do lembrete antes de baixar."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return HttpResponse(
            text,
            content_type="text/calendar; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="athenas-lembrete.ics"'},
        )


class MyDataView(APIView):
    def get(self, request):
        name = f"athenas-{request.user.username}-{day_of(request.user):%Y%m%d}.json"
        return HttpResponse(
            owner_export(request.user),
            content_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )
