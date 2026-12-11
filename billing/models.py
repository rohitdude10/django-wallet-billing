import uuid

from django.db import models
from django.db.models import Q

from consultations.models import ConsultationSession


class BillingRecord(models.Model):

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    session = models.ForeignKey(
        ConsultationSession,
        on_delete=models.PROTECT,
        related_name="billing_records"
    )

    minute_number = models.PositiveIntegerField()

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["minute_number"]

        constraints = [
            models.UniqueConstraint(
                fields=["session", "minute_number"],
                name="unique_session_billing_minute"
            ),
            models.CheckConstraint(
                condition=Q(minute_number__gt=0),
                name="billing_minute_number_positive"
            ),
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="billing_amount_positive"
            ),
        ]

    def __str__(self):
        return (
            f"Session {self.session_id} - "
            f"Minute {self.minute_number}"
        )