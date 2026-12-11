from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import ValidationError

from .services import BillingService


class SessionBillingView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):

        try:
            result = BillingService.bill_session(
                session_id=session_id,
                actor=request.user
            )

            return Response(result, status=status.HTTP_200_OK)

        except DjangoValidationError as exc:
            detail = exc.messages if hasattr(exc, "messages") else str(exc)

            raise ValidationError({
                "detail": detail
            })