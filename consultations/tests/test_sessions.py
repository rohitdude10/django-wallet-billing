
from decimal import Decimal

import pytest

from django.contrib.auth import get_user_model

from rest_framework.exceptions import ValidationError

from consultations.models import ConsultationSession
from consultations.services import SessionService
from wallet.models import Wallet
from wallet.services import WalletService


User = get_user_model()


@pytest.mark.django_db
class TestSessionLifecycle:

    def setup_method(self):
        self.user = User.objects.create_user(
            username="consultation_user",
            password="password",
            role="USER"
        )

        self.provider = User.objects.create_user(
            username="consultation_provider",
            password="password",
            role="PROVIDER"
        )

        self.wallet = Wallet.objects.get(user=self.user)

    def create_accepted_session(self):
        session = SessionService.create_session(self.user)

        session = SessionService.assign_provider(
            session.id,
            self.user,
            self.provider.id
        )

        session = SessionService.accept_session(
            session.id,
            self.provider
        )

        return session

    def add_balance(self, amount="500.00", key="test-credit"):
        WalletService.credit(
            wallet_id=self.wallet.id,
            amount=Decimal(amount),
            idempotency_key=key,
            description="Test wallet credit"
        )

    def test_create_session(self):
        session = SessionService.create_session(self.user)

        assert session.status == "unassigned"
        assert session.provider is None
        assert session.per_minute_cost == Decimal("50.00")

    def test_assign_provider(self):
        session = SessionService.create_session(self.user)

        session = SessionService.assign_provider(
            session.id,
            self.user,
            self.provider.id
        )

        assert session.status == "assigned"
        assert session.provider_id == self.provider.id

    def test_provider_accepts_session(self):
        session = self.create_accepted_session()

        assert session.status == "accepted_by_provider"

    def test_user_starts_session_with_sufficient_balance(self):
        self.add_balance("500.00")

        session = self.create_accepted_session()

        session = SessionService.start_session(
            session.id,
            self.user
        )

        assert session.status == "in_progress"
        assert session.started_at is not None

        # Starting a session must not deduct money.
        self.wallet.refresh_from_db()
        assert self.wallet.balance == Decimal("500.00")

    def test_user_cannot_start_with_insufficient_balance(self):
        self.add_balance("200.00")

        session = self.create_accepted_session()

        with pytest.raises(ValidationError):
            SessionService.start_session(
                session.id,
                self.user
            )

        session.refresh_from_db()
        assert session.status == "accepted_by_provider"

        self.wallet.refresh_from_db()
        assert self.wallet.balance == Decimal("200.00")

    def test_user_ends_active_session(self):
        self.add_balance("500.00")

        session = self.create_accepted_session()

        SessionService.start_session(session.id, self.user)

        session = SessionService.end_session(
            session.id,
            self.user
        )

        assert session.status == "completed"
        assert session.ended_by == "user"
        assert session.ended_at is not None

    def test_provider_ends_active_session(self):
        self.add_balance("500.00")

        session = self.create_accepted_session()

        SessionService.start_session(session.id, self.user)

        session = SessionService.end_session(
            session.id,
            self.provider
        )

        assert session.status == "completed"
        assert session.ended_by == "provider"

    def test_invalid_transition_is_rejected(self):
        session = SessionService.create_session(self.user)

        with pytest.raises(ValidationError):
            SessionService.start_session(
                session.id,
                self.user
            )

        with pytest.raises(ValidationError):
            SessionService.end_session(
                session.id,
                self.user
            )

    def test_user_cannot_start_second_active_session(self):
        self.add_balance("1000.00")

        first_session = self.create_accepted_session()
        second_session = self.create_accepted_session()

        SessionService.start_session(
            first_session.id,
            self.user
        )

        with pytest.raises(ValidationError):
            SessionService.start_session(
                second_session.id,
                self.user
            )

        second_session.refresh_from_db()
        assert second_session.status == "accepted_by_provider"


    def test_invalid_transition_returns_http_400(self):
        from rest_framework.test import APIClient

        client = APIClient()
        client.force_authenticate(user=self.user)

        session = SessionService.create_session(self.user)

        response = client.post(
            f"/api/sessions/{session.id}/start/",
            {},
            format="json"
        )

        assert response.status_code == 400
        assert (
            "Only provider-accepted sessions can be started."
            in str(response.data)
        )

    @pytest.mark.django_db
    def test_provider_cannot_accept_another_providers_session(self):
        user = User.objects.create_user(
            username="session_user",
            password="test123",
            role="USER",
        )

        provider1 = User.objects.create_user(
            username="provider_one",
            password="test123",
            role="PROVIDER",
        )

        provider2 = User.objects.create_user(
            username="provider_two",
            password="test123",
            role="PROVIDER",
        )

        session = SessionService.create_session(user=user)

        SessionService.assign_provider(
            session_id=session.id,
            user=user,
            provider_id=provider1.id,
        )

        with pytest.raises(ValidationError):
            SessionService.accept_session(
                session_id=session.id,
                provider=provider2,
            )