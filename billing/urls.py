from django.urls import path

from .views import SessionBillingView


urlpatterns = [
    path(
        "sessions/<uuid:session_id>/bill/",
        SessionBillingView.as_view(),
        name="session-billing"
    ),
]