from decimal import Decimal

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

        # Lock the session to prevent concurrent billing operations.
        try:
            session = (
                ConsultationSession.objects
                .select_for_update()
                .get(id=session_id)
            )
        except ConsultationSession.DoesNotExist:
            raise ValidationError("Session not found.")

        # Only the session's user or assigned provider can trigger billing.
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

        # Charge only fully elapsed minutes.
        elapsed_minutes = elapsed_seconds // 60

        if elapsed_minutes <= session.billed_minutes:
            return {
                "session_id": str(session.id),
                "newly_billed_minutes": 0,
                "total_billed_minutes": session.billed_minutes,
                "total_billed": str(session.total_billed),
                "message": "No new billable minutes."
            }

        wallet = (
            Wallet.objects
            .select_for_update()
            .get(user=session.user)
        )

        newly_billed_minutes = 0

        for minute in range(
            session.billed_minutes + 1,
            elapsed_minutes + 1
        ):

            # Defensive check: do not create a duplicate charge.
            if BillingRecord.objects.filter(
                session=session,
                minute_number=minute
            ).exists():
                continue

            charge = session.per_minute_cost

            # WalletService performs the actual debit.
            WalletService.debit(
                wallet_id=wallet.id,
                amount=charge,
                idempotency_key=(
                    f"session:{session.id}:minute:{minute}"
                ),
                reference=f"session:{session.id}:minute:{minute}",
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

        session.save(
            update_fields=[
                "billed_minutes",
                "total_billed",
                "updated_at"
            ]
        )

        return {
            "session_id": str(session.id),
            "newly_billed_minutes": newly_billed_minutes,
            "total_billed_minutes": session.billed_minutes,
            "total_billed": str(session.total_billed),
            "remaining_balance": str(wallet.balance),
            "message": "Billing completed successfully."
        }