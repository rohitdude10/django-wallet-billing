from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest

from django.contrib.auth import get_user_model

from rest_framework.test import APIClient

from consultations.models import ConsultationSession
from wallet.models import Wallet
from billing.models import BillingRecord


User = get_user_model()


@pytest.mark.django_db
def test_complete_consultation_workflow():

    # 1. Create USER and PROVIDER accounts.
    user = User.objects.create_user(
        username="workflow_user",
        password="password123",
        role="USER"
    )

    provider = User.objects.create_user(
        username="workflow_provider",
        password="password123",
        role="PROVIDER"
    )

    user_client = APIClient()
    provider_client = APIClient()
    callback_client = APIClient()

    user_client.force_authenticate(user=user)
    provider_client.force_authenticate(user=provider)

    # 2. Initiate recharge.
    recharge_response = user_client.post(
        "/api/recharge/initiate/",
        {"amount": "500.00"},
        format="json"
    )

    assert recharge_response.status_code in (200, 201)

    print("Recharge API response:", recharge_response.data)

    reference = recharge_response.data["data"]["reference"]

    # 3. Process successful mock callback.
    callback_response = callback_client.post(
        "/api/recharge/callback/",
        {
            "reference": reference,
            "status": "success"
        },
        format="json"
    )

    assert callback_response.status_code == 200

    wallet = Wallet.objects.get(user=user)
    wallet.refresh_from_db()

    assert wallet.balance == Decimal("500.00")

    # 4. Create consultation session.
    create_response = user_client.post(
        "/api/sessions/",
        {},
        format="json"
    )

    assert create_response.status_code in (200, 201)

    session_id = create_response.data["data"]["id"]

    # 5. Assign provider.
    assign_response = user_client.post(
        f"/api/sessions/{session_id}/assign/",
        {"provider_id": provider.id},
        format="json"
    )

    assert assign_response.status_code == 200

    # 6. Provider accepts session.
    accept_response = provider_client.post(
        f"/api/sessions/{session_id}/accept/",
        {},
        format="json"
    )

    assert accept_response.status_code == 200

    # 7. User starts session.
    start_response = user_client.post(
        f"/api/sessions/{session_id}/start/",
        {},
        format="json"
    )

    assert start_response.status_code == 200

    session = ConsultationSession.objects.get(id=session_id)

    assert session.status == (
        ConsultationSession.Status.IN_PROGRESS
    )

    # 8. Trigger billing after two elapsed minutes.
    billing_time = session.started_at + timedelta(minutes=2)

    with patch(
        "billing.services.timezone.now",
        return_value=billing_time
    ):
        billing_response = user_client.post(
            f"/api/billing/sessions/{session_id}/bill/",
            {},
            format="json"
        )

    assert billing_response.status_code == 200

    session.refresh_from_db()
    wallet.refresh_from_db()

    assert session.billed_minutes == 2
    assert session.total_billed == Decimal("100.00")
    assert wallet.balance == Decimal("400.00")

    assert BillingRecord.objects.filter(
        session=session
    ).count() == 2

    # 9. User ends the session.
    with (
        patch(
            "consultations.services.timezone.now",
            return_value=billing_time
        ),
        patch(
            "billing.services.timezone.now",
            return_value=billing_time
        )
    ):
        end_response = user_client.post(
            f"/api/sessions/{session_id}/end/",
            {},
            format="json"
        )

    assert end_response.status_code == 200

    session.refresh_from_db()

    assert session.status == (
        ConsultationSession.Status.COMPLETED
    )

    assert session.ended_by == (
        ConsultationSession.EndedBy.USER
    )