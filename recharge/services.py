
import uuid

from django.core.exceptions import ValidationError
from django.db import transaction

from recharge.models import Recharge
from wallet.models import Wallet
from wallet.services import WalletService


class RechargeService:

    @staticmethod
    @transaction.atomic
    def initiate(user, amount):
        # Validate the amount using the existing wallet rules.
        amount = WalletService.validate_amount(amount)

        reference = uuid.uuid4().hex

        recharge = Recharge.objects.create(
            user=user,
            amount=amount,
            reference=reference,
            status=Recharge.Status.PENDING
        )

        return recharge

    @staticmethod
    @transaction.atomic
    def process_callback(reference, status):

        if status not in [
            Recharge.Status.SUCCESS,
            Recharge.Status.FAILED
        ]:
            raise ValidationError("Invalid recharge callback status.")

        try:
            recharge = (
                Recharge.objects
                .select_for_update()
                .get(reference=reference)
            )
        except Recharge.DoesNotExist:
            raise ValidationError("Recharge reference not found.")

        # A repeated callback with the same final status
        # must not process the recharge again.
        if recharge.status == status:
            return recharge

        # Do not allow a completed recharge to change status.
        if recharge.status != Recharge.Status.PENDING:
            raise ValidationError(
                "Recharge has already been processed."
            )

        if status == Recharge.Status.SUCCESS:

            wallet = Wallet.objects.get(user=recharge.user)

            WalletService.credit(
                wallet_id=wallet.id,
                amount=recharge.amount,
                idempotency_key=f"recharge:{recharge.reference}",
                reference=recharge.reference,
                description="Wallet recharge"
            )

        recharge.status = status
        recharge.save(update_fields=["status", "updated_at"])

        return recharge
