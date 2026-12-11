
from decimal import Decimal

import pytest

from django.core.exceptions import ValidationError

from accounts.models import User
from wallet.models import Wallet, WalletTransaction
from wallet.services import WalletService


@pytest.mark.django_db
class TestWalletService:

    @pytest.fixture(autouse=True)
    def setup_user(self):
        self.user = User.objects.create_user(
            username="rohit",
            password="testpassword",
            role=User.Role.USER,
        )

        self.wallet = Wallet.objects.get(
            user=self.user
        )

    def test_wallet_created_automatically(self):
        assert self.wallet is not None
        assert self.wallet.balance == Decimal("0.00")

    def test_wallet_credit(self):
        WalletService.credit(
            wallet_id=self.wallet.id,
            amount="1000.00",
            description="Test recharge",
        )

        self.wallet.refresh_from_db()

        assert self.wallet.balance == Decimal("1000.00")

    def test_wallet_debit(self):
        WalletService.credit(
            wallet_id=self.wallet.id,
            amount="1000.00",
        )

        WalletService.debit(
            wallet_id=self.wallet.id,
            amount="200.00",
        )

        self.wallet.refresh_from_db()

        assert self.wallet.balance == Decimal("800.00")

    def test_insufficient_balance(self):
        with pytest.raises(
            ValidationError,
            match="Insufficient wallet balance",
        ):
            WalletService.debit(
                wallet_id=self.wallet.id,
                amount="500.00",
            )

        self.wallet.refresh_from_db()

        assert self.wallet.balance == Decimal("0.00")

    def test_duplicate_credit(self):
        WalletService.credit(
            wallet_id=self.wallet.id,
            amount="500.00",
            idempotency_key="test-recharge-001",
        )

        WalletService.credit(
            wallet_id=self.wallet.id,
            amount="500.00",
            idempotency_key="test-recharge-001",
        )

        self.wallet.refresh_from_db()

        assert self.wallet.balance == Decimal("500.00")

        assert WalletTransaction.objects.filter(
            idempotency_key="test-recharge-001"
        ).count() == 1

    def test_duplicate_key_with_different_amount(self):
        WalletService.credit(
            wallet_id=self.wallet.id,
            amount="500.00",
            idempotency_key="test-recharge-002",
        )

        with pytest.raises(
            ValidationError,
            match="Idempotency key already used",
        ):
            WalletService.credit(
                wallet_id=self.wallet.id,
                amount="600.00",
                idempotency_key="test-recharge-002",
            )

        self.wallet.refresh_from_db()

        assert self.wallet.balance == Decimal("500.00")

    def test_zero_amount_not_allowed(self):
        with pytest.raises(
            ValidationError,
            match="greater than zero",
        ):
            WalletService.credit(
                wallet_id=self.wallet.id,
                amount="0.00",
            )

    def test_amount_with_more_than_two_decimal_places(self):
        with pytest.raises(
            ValidationError,
            match="two decimal places",
        ):
            WalletService.credit(
                wallet_id=self.wallet.id,
                amount="100.123",
            )

    def test_invalid_amount(self):
        with pytest.raises(ValidationError):
            WalletService.credit(
                wallet_id=self.wallet.id,
                amount="invalid",
            )

    def test_negative_amount(self):
        with pytest.raises(ValidationError):
            WalletService.credit(
                wallet_id=self.wallet.id,
                amount="-100.00",
            )

    def test_duplicate_key_with_different_reference(self):
        WalletService.credit(
            wallet_id=self.wallet.id,
            amount="500.00",
            reference="REF-001",
            description="Recharge",
            idempotency_key="recharge-ref-test",
        )

        with pytest.raises(
            ValidationError,
            match="different transaction",
        ):
            WalletService.credit(
                wallet_id=self.wallet.id,
                amount="500.00",
                reference="REF-002",
                description="Recharge",
                idempotency_key="recharge-ref-test",
            )

        self.wallet.refresh_from_db()

        assert self.wallet.balance == Decimal("500.00")

    def test_multiple_credits(self):
        WalletService.credit(
            wallet_id=self.wallet.id,
            amount="100.00",
        )

        WalletService.credit(
            wallet_id=self.wallet.id,
            amount="200.00",
        )

        self.wallet.refresh_from_db()

        assert self.wallet.balance == Decimal("300.00")

    def test_multiple_debits(self):
        WalletService.credit(
            wallet_id=self.wallet.id,
            amount="1000.00",
        )

        WalletService.debit(
            wallet_id=self.wallet.id,
            amount="100.00",
        )

        WalletService.debit(
            wallet_id=self.wallet.id,
            amount="200.00",
        )

        self.wallet.refresh_from_db()

        assert self.wallet.balance == Decimal("700.00")
