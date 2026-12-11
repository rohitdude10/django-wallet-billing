from django.db import models

# Create your models here.

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class ConsultationSession(models.Model):

    class Status(models.TextChoices):
        UNASSIGNED = "unassigned", "Unassigned"
        ASSIGNED = "assigned", "Assigned"
        ACCEPTED = "accepted_by_provider", "Accepted by Provider"
        IN_PROGRESS = "in_progress", "In Progress"
        COMPLETED = "completed", "Completed"

    class EndedBy(models.TextChoices):
        USER = "user", "User"
        PROVIDER = "provider", "Provider"
        SYSTEM = "system", "System"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="consultation_sessions"
    )

    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="provider_sessions",
        null=True,
        blank=True
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.UNASSIGNED
    )

    # Snapshot of the rate used for this session.
    per_minute_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    ended_by = models.CharField(
        max_length=10,
        choices=EndedBy.choices,
        null=True,
        blank=True
    )

    end_reason = models.CharField(
        max_length=255,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    billed_minutes = models.PositiveIntegerField(default=0)

    total_billed = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )
    actual_duration_seconds = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(per_minute_cost__gt=0),
                name="session_rate_positive"
            ),
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(status="in_progress"),
                name="one_active_session_per_user"
            ),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.status}"
