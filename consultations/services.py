
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from consultations.models import ConsultationSession
from wallet.models import Wallet


User = get_user_model()


class SessionService:

    @staticmethod
    @transaction.atomic
    def create_session(user):
        if user.role != "USER":
            raise ValidationError(
                "Only users can create consultation sessions."
            )

        rate = settings.SESSION_PER_MINUTE_COST

        if rate <= 0:
            raise ValidationError("Session rate must be positive.")

        return ConsultationSession.objects.create(
            user=user,
            per_minute_cost=rate,
            status=ConsultationSession.Status.UNASSIGNED
        )

    @staticmethod
    @transaction.atomic
    def assign_provider(session_id, user, provider_id):
        session = (
            ConsultationSession.objects
            .select_for_update()
            .get(id=session_id)
        )

        if user.role != "USER" or session.user_id != user.id:
            raise ValidationError(
                "You are not allowed to assign this session."
            )

        if session.status != ConsultationSession.Status.UNASSIGNED:
            raise ValidationError(
                "Only unassigned sessions can be assigned."
            )

        try:
            provider = User.objects.get(
                id=provider_id,
                role="PROVIDER"
            )
        except User.DoesNotExist:
            raise ValidationError("Valid provider not found.")

        session.provider = provider
        session.status = ConsultationSession.Status.ASSIGNED
        session.save(update_fields=[
            "provider",
            "status",
            "updated_at"
        ])

        return session

    @staticmethod
    @transaction.atomic
    def accept_session(session_id, provider):
        session = (
            ConsultationSession.objects
            .select_for_update()
            .get(id=session_id)
        )

        if provider.role != "PROVIDER":
            raise ValidationError(
                "Only providers can accept sessions."
            )

        if session.provider_id != provider.id:
            raise ValidationError(
                "This session is not assigned to you."
            )

        if session.status != ConsultationSession.Status.ASSIGNED:
            raise ValidationError(
                "Only assigned sessions can be accepted."
            )

        session.status = ConsultationSession.Status.ACCEPTED
        session.save(update_fields=["status", "updated_at"])

        return session

    @staticmethod
    @transaction.atomic
    def start_session(session_id, user):
        # Serialize starts for the same user.
        # This lock is effective with PostgreSQL.
        User.objects.select_for_update().get(id=user.id)

        session = (
            ConsultationSession.objects
            .select_for_update()
            .get(id=session_id)
        )

        if user.role != "USER" or session.user_id != user.id:
            raise ValidationError(
                "You are not allowed to start this session."
            )

        if session.status != ConsultationSession.Status.ACCEPTED:
            raise ValidationError(
                "Only provider-accepted sessions can be started."
            )

        # Check that the user has no other active session.
        active_exists = ConsultationSession.objects.filter(
            user=user,
            status=ConsultationSession.Status.IN_PROGRESS
        ).exclude(id=session.id).exists()

        if active_exists:
            raise ValidationError(
                "You already have an active consultation session."
            )

        # Lock the wallet before checking its balance.
        try:
            wallet = Wallet.objects.select_for_update().get(user=user)
        except Wallet.DoesNotExist:
            raise ValidationError("Wallet not found.")

        minimum_balance = (
            session.per_minute_cost * 5
        )

        if wallet.balance < minimum_balance:
            raise ValidationError(
                f"Insufficient balance. Minimum required balance is "
                f"{minimum_balance}."
            )

        session.status = ConsultationSession.Status.IN_PROGRESS
        session.started_at = timezone.now()

        session.save(update_fields=[
            "status",
            "started_at",
            "updated_at"
        ])

        return session

    @staticmethod
    @transaction.atomic
    def end_session(session_id, actor):
        session = (
            ConsultationSession.objects
            .select_for_update()
            .get(id=session_id)
        )

        if session.status != ConsultationSession.Status.IN_PROGRESS:
            raise ValidationError(
                "Only in-progress sessions can be ended."
            )

        if actor.role == "USER" and session.user_id == actor.id:
            ended_by = ConsultationSession.EndedBy.USER

        elif (
            actor.role == "PROVIDER"
            and session.provider_id == actor.id
        ):
            ended_by = ConsultationSession.EndedBy.PROVIDER

        else:
            raise ValidationError(
                "You are not allowed to end this session."
            )

        session.status = ConsultationSession.Status.COMPLETED
        session.ended_at = timezone.now()
        session.ended_by = ended_by
        session.end_reason = "Session ended manually."

        session.save(update_fields=[
            "status",
            "ended_at",
            "ended_by",
            "end_reason",
            "updated_at"
        ])

        return session


    @staticmethod
    @transaction.atomic
    def end_session(session_id, actor):

        from billing.services import BillingService

        try:
            session = (
                ConsultationSession.objects
                .select_for_update()
                .get(id=session_id)
            )
        except ConsultationSession.DoesNotExist:
            raise ValidationError("Session not found.")

        if session.status != ConsultationSession.Status.IN_PROGRESS:
            raise ValidationError(
                "Only active sessions can be ended."
            )

        if actor.id == session.user_id:
            ended_by = ConsultationSession.EndedBy.USER

        elif actor.id == session.provider_id:
            ended_by = ConsultationSession.EndedBy.PROVIDER

        else:
            raise ValidationError(
                "You are not authorized to end this session."
            )

        # Bill all fully elapsed minutes before manual completion.
        BillingService.bill_session(
            session_id=session.id,
            actor=actor
        )

        session.refresh_from_db()

        # Billing may already have ended the session due to
        # insufficient balance. Do not overwrite its system reason.
        if session.status == ConsultationSession.Status.COMPLETED:
            return session

        now = timezone.now()

        session.status = ConsultationSession.Status.COMPLETED
        session.ended_at = now
        session.ended_by = ended_by
        session.end_reason = "Session ended manually."
        session.actual_duration_seconds = max(
            0,
            int((now - session.started_at).total_seconds())
        )

        session.save(
            update_fields=[
                "status",
                "ended_at",
                "ended_by",
                "end_reason",
                "actual_duration_seconds",
                "updated_at"
            ]
        )

        return session
