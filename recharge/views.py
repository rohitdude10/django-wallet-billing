
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.exceptions import ValidationError

from accounts.permissions import IsUserRole
from recharge.serializers import (
    RechargeInitiateSerializer,
    RechargeSerializer,
    RechargeCallbackSerializer,
)
from recharge.services import RechargeService


class RechargeInitiateView(APIView):
    permission_classes = [IsAuthenticated, IsUserRole]

    def post(self, request):
        # Only USER role can recharge a wallet.
        if request.user.role != "USER":
            return Response(
                {"detail": "Only users can initiate wallet recharge."},
                status=status.HTTP_403_FORBIDDEN
            )

        serializer = RechargeInitiateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            recharge = RechargeService.initiate(
                user=request.user,
                amount=serializer.validated_data["amount"]
            )
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        return Response(
            {
                "success": True,
                "message": "Recharge initiated successfully.",
                "data": RechargeSerializer(recharge).data,
            },
            status=status.HTTP_201_CREATED
        )


class RechargeCallbackView(APIView):
    # Public only for this mock callback endpoint.
    # A real payment webhook must verify its signature.
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RechargeCallbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            recharge = RechargeService.process_callback(
                reference=serializer.validated_data["reference"],
                status=serializer.validated_data["status"]
            )
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages)

        return Response(
            {
                "success": True,
                "message": "Recharge callback processed.",
                "data": RechargeSerializer(recharge).data,
            },
            status=status.HTTP_200_OK
        )
