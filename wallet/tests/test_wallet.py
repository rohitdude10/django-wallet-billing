import pytest
from decimal import Decimal
from django.contrib.auth import get_user_model
from rest_framework.exceptions import ValidationError

from wallet.models import Wallet
from wallet.services import WalletService

User = get_user_model()


@pytest.mark.django_db
def test_wallet_created_for_new_user():
    user = User.objects.create_user(
        username="wallet_user",
        password="test123",
        role="USER",
    )

    wallet = Wallet.objects.get(user=user)

    assert wallet.balance == Decimal("0.00")


@pytest.mark.django_db
def test_wallet_credit():
    user = User.objects.create_user(
        username="credit_user",
        password="test123",
        role="USER",
    )

    wallet = Wallet.objects.get(user=user)

    WalletService.credit(
        wallet_id=wallet.id,
        amount=Decimal("500.00"),
        idempotency_key="test-credit-001",
        description="Test credit",
    )

    wallet.refresh_from_db()

    assert wallet.balance == Decimal("500.00")


@pytest.mark.django_db
def test_wallet_debit():
    user = User.objects.create_user(
        username="debit_user",
        password="test123",
        role="USER",
    )

    wallet = Wallet.objects.get(user=user)

    WalletService.credit(
        wallet_id=wallet.id,
        amount=Decimal("500.00"),
        idempotency_key="initial-credit",
    )

    WalletService.debit(
        wallet_id=wallet.id,
        amount=Decimal("100.00"),
        idempotency_key="test-debit-001",
        description="Test debit",
    )

    wallet.refresh_from_db()

    assert wallet.balance == Decimal("400.00")


@pytest.mark.django_db
def test_wallet_rejects_insufficient_balance():
    user = User.objects.create_user(
        username="insufficient_user",
        password="test123",
        role="USER",
    )

    wallet = Wallet.objects.get(user=user)

    with pytest.raises(ValidationError):
        WalletService.debit(
            wallet_id=wallet.id,
            amount=Decimal("100.00"),
            idempotency_key="insufficient-debit",
        )

    wallet.refresh_from_db()

    assert wallet.balance == Decimal("0.00")