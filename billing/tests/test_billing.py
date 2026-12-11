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