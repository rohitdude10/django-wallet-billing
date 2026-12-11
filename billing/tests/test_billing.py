from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest

from django.utils import timezone
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from consultations.models import ConsultationSession
from wallet.models import Wallet
from wallet.services import WalletService
from billing.models import BillingRecord


User = get_user_model()


@pytest.mark.django_db
class TestSessionBilling:

    def setup_method(self):
        self.user = User.objects.create_user(
            username="billing_user",
            password="password123",
            role="USER"
        )

        self.provider = User.objects.create_user(
            username="billing_provider",
            password="password123",
            role="PROVIDER"
        )

        self.wallet = Wallet.objects.get(user=self.user)

        WalletService.credit(
            wallet_id=self.wallet.id,
            amount=Decimal("500.00"),
            idempotency_key="test-billing-recharge",
            reference="test-billing-recharge",
            description="Test recharge"
        )

        self.session = ConsultationSession.objects.create(
            user=self.user,
            provider=self.provider,
            status=ConsultationSession.Status.IN_PROGRESS,
            per_minute_cost=Decimal("50.00"),
            started_at=timezone.now() - timedelta(minutes=2)
        )

        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    @patch("billing.services.timezone.now")
    def test_bill_two_minutes(self, mock_now):

        mock_now.return_value = (
            self.session.started_at + timedelta(minutes=2)
        )

        response = self.client.post(
            f"/api/billing/sessions/{self.session.id}/bill/"
        )

        assert response.status_code == 200

        self.wallet.refresh_from_db()
        self.session.refresh_from_db()

        assert self.wallet.balance == Decimal("400.00")
        assert self.session.billed_minutes == 2
        assert self.session.total_billed == Decimal("100.00")

        assert BillingRecord.objects.filter(
            session=self.session
        ).count() == 2

    @patch("billing.services.timezone.now")
    def test_duplicate_billing_does_not_charge_twice(self, mock_now):

        mock_now.return_value = (
            self.session.started_at + timedelta(minutes=2)
        )

        first_response = self.client.post(
            f"/api/billing/sessions/{self.session.id}/bill/"
        )

        second_response = self.client.post(
            f"/api/billing/sessions/{self.session.id}/bill/"
        )

        assert first_response.status_code == 200
        assert second_response.status_code == 200

        self.wallet.refresh_from_db()

        assert self.wallet.balance == Decimal("400.00")

        assert BillingRecord.objects.filter(
            session=self.session
        ).count() == 2

    def test_billing_rejects_session_not_in_progress(self):

        self.session.status = ConsultationSession.Status.COMPLETED
        self.session.save(update_fields=["status"])

        response = self.client.post(
            f"/api/billing/sessions/{self.session.id}/bill/"
        )

        assert response.status_code == 400

    def test_other_user_cannot_trigger_billing(self):

        another_user = User.objects.create_user(
            username="another_user",
            password="password123",
            role="USER"
        )

        self.client.force_authenticate(user=another_user)

        response = self.client.post(
            f"/api/billing/sessions/{self.session.id}/bill/"
        )

        assert response.status_code == 400


    @patch("billing.services.timezone.now")
    def test_session_ends_when_balance_is_insufficient(
        self, mock_now
    ):
        # Leave only ₹50 in the wallet.
        WalletService.debit(
            wallet_id=self.wallet.id,
            amount=Decimal("450.00"),
            idempotency_key="reduce-wallet-for-insufficient-test",
            reference="reduce-wallet-for-insufficient-test",
            description="Test balance adjustment"
        )

        mock_now.return_value = (
            self.session.started_at + timedelta(minutes=2)
        )

        response = self.client.post(
            f"/api/billing/sessions/{self.session.id}/bill/"
        )

        assert response.status_code == 200

        self.wallet.refresh_from_db()
        self.session.refresh_from_db()

        # First minute succeeds, second minute cannot be paid.
        assert self.wallet.balance == Decimal("0.00")
        assert self.session.billed_minutes == 1
        assert self.session.total_billed == Decimal("50.00")

        assert self.session.status == (
            ConsultationSession.Status.COMPLETED
        )

        assert self.session.ended_by == (
            ConsultationSession.EndedBy.SYSTEM
        )

        assert self.session.end_reason == "insufficient_balance"

        assert self.session.actual_duration_seconds == 120

        assert BillingRecord.objects.filter(
            session=self.session
        ).count() == 1

    @patch("billing.services.timezone.now")
    def test_system_ended_session_cannot_be_billed_again(
        self, mock_now
    ):
        WalletService.debit(
            wallet_id=self.wallet.id,
            amount=Decimal("450.00"),
            idempotency_key="reduce-wallet-for-repeat-test",
            reference="reduce-wallet-for-repeat-test",
            description="Test balance adjustment"
        )

        mock_now.return_value = (
            self.session.started_at + timedelta(minutes=2)
        )

        first_response = self.client.post(
            f"/api/billing/sessions/{self.session.id}/bill/"
        )

        assert first_response.status_code == 200

        self.wallet.refresh_from_db()
        balance_after_first_billing = self.wallet.balance

        second_response = self.client.post(
            f"/api/billing/sessions/{self.session.id}/bill/"
        )

        assert second_response.status_code == 400

        self.wallet.refresh_from_db()

        assert self.wallet.balance == balance_after_first_billing
        assert self.wallet.balance == Decimal("0.00")


    @pytest.mark.django_db
    def test_duplicate_billing_does_not_deduct_twice(
        accepted_session,
        wallet,
    ):
        # Start the session using your existing test helper.
        session = accepted_session

        start_time = timezone.now()

        session.status = ConsultationSession.Status.IN_PROGRESS
        session.started_at = start_time
        session.save()

        WalletService.credit(
            wallet_id=wallet.id,
            amount=Decimal("500.00"),
            idempotency_key="billing-test-credit",
        )

        billing_time = start_time + timedelta(minutes=2)

        with patch("billing.services.timezone.now", return_value=billing_time):
            BillingService.bill_session(
                session_id=session.id,
                actor=session.user,
            )

            BillingService.bill_session(
                session_id=session.id,
                actor=session.user,
            )

        wallet.refresh_from_db()
        session.refresh_from_db()

        assert session.billed_minutes == 2
        assert session.total_billed == Decimal("100.00")
        assert wallet.balance == Decimal("400.00")
        assert session.billing_records.count() == 2