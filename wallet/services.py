
from decimal import Decimal, InvalidOperation

from django.db import transaction, IntegrityError
from django.core.exceptions import ValidationError

from wallet.models import Wallet, WalletTransaction


class WalletService:

    CENT = Decimal("0.01")
    MAX_AMOUNT = Decimal("9999999999.99")

    @classmethod
    def validate_amount(cls, amount):
        try:
            amount = Decimal(str(amount))

            if not amount.is_finite():
                raise ValidationError(
                    "Amount must be a finite number."
                )

            if amount <= Decimal("0.00"):
                raise ValidationError(
                    "Amount must be greater than zero."
                )

            if amount > cls.MAX_AMOUNT:
                raise ValidationError(
                    "Amount exceeds the maximum supported value."
                )

            if amount != amount.quantize(cls.CENT):
                raise ValidationError(
                    "Amount cannot have more than two decimal places."
                )

            return amount

        except (InvalidOperation, ValueError, TypeError):
            raise ValidationError(
                "Invalid transaction amount."
            )

    @staticmethod
    def validate_existing_transaction(
        existing,
        wallet_id,
        amount,
        transaction_type,
        reference,
        description,
    ):
        is_same_request = (
            existing.wallet_id == wallet_id
            and existing.amount == amount
            and existing.transaction_type == transaction_type
            and existing.reference == reference
            and existing.description == description
        )

        if not is_same_request:
            raise ValidationError(
                "Idempotency key already used "
                "for a different transaction."
            )

        return existing

    @classmethod
    @transaction.atomic
    def credit(
        cls,
        wallet_id,
        amount,
        description="Wallet credit",
        reference=None,
        idempotency_key=None,
    ):
        return cls._apply_transaction(
            wallet_id=wallet_id,
            amount=amount,
            transaction_type=(
                WalletTransaction.TransactionType.CREDIT
            ),
            description=description,
            reference=reference,
            idempotency_key=idempotency_key,
        )

    @classmethod
    @transaction.atomic
    def debit(
        cls,
        wallet_id,
        amount,
        description="Wallet debit",
        reference=None,
        idempotency_key=None,
    ):
        return cls._apply_transaction(
            wallet_id=wallet_id,
            amount=amount,
            transaction_type=(
                WalletTransaction.TransactionType.DEBIT
            ),
            description=description,
            reference=reference,
            idempotency_key=idempotency_key,
        )

    @classmethod
    def _apply_transaction(
        cls,
        wallet_id,
        amount,
        transaction_type,
        description,
        reference,
        idempotency_key,
    ):
        amount = cls.validate_amount(amount)

        wallet = (
            Wallet.objects
            .select_for_update()
            .get(id=wallet_id)
        )

        # First check whether the transaction already exists.
        if idempotency_key:
            existing = WalletTransaction.objects.filter(
                idempotency_key=idempotency_key
            ).first()

            if existing:
                return cls.validate_existing_transaction(
                    existing=existing,
                    wallet_id=wallet.id,
                    amount=amount,
                    transaction_type=transaction_type,
                    reference=reference,
                    description=description,
                )

        # Check available balance before creating a debit.
        if (
            transaction_type
            == WalletTransaction.TransactionType.DEBIT
            and wallet.balance < amount
        ):
            raise ValidationError(
                "Insufficient wallet balance."
            )

        # Prevent balance overflow.
        if (
            transaction_type
            == WalletTransaction.TransactionType.CREDIT
            and wallet.balance + amount > cls.MAX_AMOUNT
        ):
            raise ValidationError(
                "Wallet balance exceeds maximum supported value."
            )

        # Create ledger entry inside a savepoint.
        try:
            with transaction.atomic():
                wallet_transaction = (
                    WalletTransaction.objects.create(
                        wallet=wallet,
                        transaction_type=transaction_type,
                        amount=amount,
                        reference=reference,
                        idempotency_key=idempotency_key,
                        description=description,
                    )
                )

        except IntegrityError:
            # A concurrent request may have inserted
            # the same idempotency key.
            if not idempotency_key:
                raise

            existing = WalletTransaction.objects.filter(
                idempotency_key=idempotency_key
            ).first()

            if existing is None:
                raise

            return cls.validate_existing_transaction(
                existing=existing,
                wallet_id=wallet.id,
                amount=amount,
                transaction_type=transaction_type,
                reference=reference,
                description=description,
            )

        # Update wallet balance.
        if (
            transaction_type
            == WalletTransaction.TransactionType.CREDIT
        ):
            wallet.balance += amount

        else:
            wallet.balance -= amount

        wallet.save(
            update_fields=[
                "balance",
                "updated_at",
            ]
        )
        wallet.refresh_from_db()

        return wallet_transaction
