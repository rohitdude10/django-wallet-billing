
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from django.contrib.auth import get_user_model

from wallet.models import Wallet
from recharge.models import Recharge


User = get_user_model()


@pytest.mark.django_db
class TestRechargeFlow:

    def setup_method(self):
        self.client = APIClient()

        self.user = User.objects.create_user(
            username="test_user",
            password="test_password",
            role="USER"
        )

        self.wallet = Wallet.objects.get(user=self.user)

        self.client.force_authenticate(user=self.user)

    def test_initiate_recharge(self):
        response = self.client.post(
            "/api/recharge/initiate/",
            {"amount": "500.00"},
            format="json"
        )

        assert response.status_code == 201
        assert response.data["data"]["status"] == "pending"
        assert response.data["data"]["amount"] == "500.00"

        self.wallet.refresh_from_db()
        assert self.wallet.balance == Decimal("0.00")

    def test_successful_recharge_callback(self):
        initiate_response = self.client.post(
            "/api/recharge/initiate/",
            {"amount": "500.00"},
            format="json"
        )

        reference = initiate_response.data["data"]["reference"]

        # Simulate payment gateway callback.
        response = self.client.post(
            "/api/recharge/callback/",
            {
                "reference": reference,
                "status": "success"
            },
            format="json"
        )

        assert response.status_code == 200
        assert response.data["data"]["status"] == "success"

        self.wallet.refresh_from_db()
        assert self.wallet.balance == Decimal("500.00")

    def test_duplicate_successful_callback_credits_once(self):
        initiate_response = self.client.post(
            "/api/recharge/initiate/",
            {"amount": "500.00"},
            format="json"
        )

        reference = initiate_response.data["data"]["reference"]

        payload = {
            "reference": reference,
            "status": "success"
        }

        first_response = self.client.post(
            "/api/recharge/callback/",
            payload,
            format="json"
        )

        second_response = self.client.post(
            "/api/recharge/callback/",
            payload,
            format="json"
        )

        assert first_response.status_code == 200
        assert second_response.status_code == 200

        self.wallet.refresh_from_db()

        # Must not become 1000.
        assert self.wallet.balance == Decimal("500.00")

    def test_failed_recharge_does_not_credit_wallet(self):
        initiate_response = self.client.post(
            "/api/recharge/initiate/",
            {"amount": "500.00"},
            format="json"
        )

        reference = initiate_response.data["data"]["reference"]

        response = self.client.post(
            "/api/recharge/callback/",
            {
                "reference": reference,
                "status": "failed"
            },
            format="json"
        )

        assert response.status_code == 200
        assert response.data["data"]["status"] == "failed"

        self.wallet.refresh_from_db()
        assert self.wallet.balance == Decimal("0.00")

    def test_unknown_recharge_reference(self):
        response = self.client.post(
            "/api/recharge/callback/",
            {
                "reference": "unknown-reference",
                "status": "success"
            },
            format="json"
        )

        assert response.status_code == 400

        self.wallet.refresh_from_db()
        assert self.wallet.balance == Decimal("0.00")

    def test_conflicting_callback_is_rejected(self):
        initiate_response = self.client.post(
            "/api/recharge/initiate/",
            {"amount": "500.00"},
            format="json"
        )

        reference = initiate_response.data["data"]["reference"]

        success_response = self.client.post(
            "/api/recharge/callback/",
            {"reference": reference, "status": "success"},
            format="json"
        )

        failed_response = self.client.post(
            "/api/recharge/callback/",
            {"reference": reference, "status": "failed"},
            format="json"
        )

        assert success_response.status_code == 200
        assert failed_response.status_code == 400

        self.wallet.refresh_from_db()
        assert self.wallet.balance == Decimal("500.00")

    @pytest.mark.django_db
    def test_duplicate_success_callback_credits_once():
        user = User.objects.create_user(
            username="recharge_user",
            password="test123",
            role="USER",
        )

        recharge = RechargeService.initiate(
            user=user,
            amount=Decimal("500.00"),
        )

        RechargeService.process_callback(
            reference=recharge.reference,
            status="success",
        )

        RechargeService.process_callback(
            reference=recharge.reference,
            status="success",
        )

        wallet = Wallet.objects.get(user=user)

        assert wallet.balance == Decimal("500.00")
