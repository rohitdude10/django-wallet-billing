from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError

from consultations.models import ConsultationSession
from wallet.models import Wallet
from wallet.services import WalletService

from .models import BillingRecord


class BillingService:

    @staticmethod
    @transaction.atomic
    def bill_session(session_id, actor):

        try:
            session = (
                ConsultationSession.objects
                .select_for_update()
                .get(id=session_id)
            )
        except ConsultationSession.DoesNotExist:
            raise ValidationError("Session not found.")

        if actor.id not in [session.user_id, session.provider_id]:
            raise ValidationError(
                "You are not authorized to bill this session."
            )

        if session.status != ConsultationSession.Status.IN_PROGRESS:
            raise ValidationError(
                "Billing is allowed only for active sessions."
            )

        if not session.started_at:
            raise ValidationError("Session start time is missing.")

        now = timezone.now()

        elapsed_seconds = max(
            0,
            int((now - session.started_at).total_seconds())
        )

        elapsed_minutes = elapsed_seconds // 60

        if elapsed_minutes <= session.billed_minutes:
            return {
                "session_id": str(session.id),
                "newly_billed_minutes": 0,
                "total_billed_minutes": session.billed_minutes,
                "total_billed": str(session.total_billed),
                "remaining_balance": str(
                    Wallet.objects.get(user=session.user).balance
                ),
                "status": session.status,
                "message": "No new billable minutes."
            }

        wallet = (
            Wallet.objects
            .select_for_update()
            .get(user=session.user)
        )

        newly_billed_minutes = 0
        insufficient_balance = False

        for minute in range(
            session.billed_minutes + 1,
            elapsed_minutes + 1
        ):

            # Do not charge a minute already recorded.
            if BillingRecord.objects.filter(
                session=session,
                minute_number=minute
            ).exists():
                continue

            charge = session.per_minute_cost

            # Check balance before making the debit.
            wallet.refresh_from_db()

            if wallet.balance < charge:
                insufficient_balance = True
                break

            WalletService.debit(
                wallet_id=wallet.id,
                amount=charge,
                idempotency_key=(
                    f"session:{session.id}:minute:{minute}"
                ),
                reference=(
                    f"session:{session.id}:minute:{minute}"
                ),
                description=(
                    f"Consultation billing - minute {minute}"
                )
            )

            BillingRecord.objects.create(
                session=session,
                minute_number=minute,
                amount=charge
            )

            session.billed_minutes = minute
            session.total_billed += charge
            newly_billed_minutes += 1

        if insufficient_balance:
            session.status = ConsultationSession.Status.COMPLETED
            session.ended_at = now
            session.ended_by = ConsultationSession.EndedBy.SYSTEM
            session.end_reason = "insufficient_balance"
            session.actual_duration_seconds = elapsed_seconds

        session.save(
            update_fields=[
                "billed_minutes",
                "total_billed",
                "status",
                "ended_at",
                "ended_by",
                "end_reason",
                "actual_duration_seconds",
                "updated_at"
            ]
        )

        wallet.refresh_from_db()

        return {
            "session_id": str(session.id),
            "newly_billed_minutes": newly_billed_minutes,
            "total_billed_minutes": session.billed_minutes,
            "total_billed": str(session.total_billed),
            "remaining_balance": str(wallet.balance),
            "status": session.status,
            "ended_by": session.ended_by,
            "end_reason": session.end_reason,
            "actual_duration_seconds": (
                session.actual_duration_seconds
            ),
            "message": (
                "Session automatically ended due to insufficient "
                "wallet balance."
                if insufficient_balance
                else "Billing completed successfully."
            )
        }