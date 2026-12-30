from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter(trailing_slash=True)
# No ".json" suffix routes: nothing uses them, and actions such as `complete` would 500.
router.include_format_suffixes = False
router.register("areas", views.AreaViewSet)
router.register("concepts", views.ConceptViewSet)
router.register("subtopics", views.SubtopicViewSet)
router.register("tracks", views.TrackViewSet)
router.register("steps", views.StepViewSet)

urlpatterns = [
    path("settings/", views.SettingsView.as_view()),
    path("plan/answer/", views.PlanAnswerView.as_view()),
    path("plan/reminder.ics", views.PlanReminderView.as_view()),
    path("my-data/", views.MyDataView.as_view()),
    path("", include(router.urls)),
]
