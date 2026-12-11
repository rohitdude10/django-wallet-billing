
from django.urls import path

from consultations.views import (
    SessionCreateView,
    SessionAssignView,
    SessionAcceptView,
    SessionStartView,
    SessionEndView,
)

urlpatterns = [
    path("", SessionCreateView.as_view(), name="session-create"),

    path(
        "<uuid:session_id>/assign/",
        SessionAssignView.as_view(),
        name="session-assign"
    ),

    path(
        "<uuid:session_id>/accept/",
        SessionAcceptView.as_view(),
        name="session-accept"
    ),

    path(
        "<uuid:session_id>/start/",
        SessionStartView.as_view(),
        name="session-start"
    ),

    path(
        "<uuid:session_id>/end/",
        SessionEndView.as_view(),
        name="session-end"
    ),
]
