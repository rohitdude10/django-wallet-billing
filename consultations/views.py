
from django.core.exceptions import ObjectDoesNotExist

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import ValidationError

from consultations.models import ConsultationSession
from consultations.services import SessionService
from consultations.serializers import (
    AssignProviderSerializer,
    SessionSerializer,
)


def get_session_or_404(session_id):
    try:
        return ConsultationSession.objects.get(id=session_id)
    except ConsultationSession.DoesNotExist:
        from rest_framework.exceptions import NotFound
        raise NotFound("Consultation session not found.")


class SessionCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        session = SessionService.create_session(request.user)

        return Response(
            {
                "success": True,
                "data": SessionSerializer(session).data
            },
            status=status.HTTP_201_CREATED
        )


class SessionAssignView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):
        serializer = AssignProviderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            session = SessionService.assign_provider(
                session_id=session_id,
                user=request.user,
                provider_id=serializer.validated_data["provider_id"]
            )
        except ConsultationSession.DoesNotExist:
            from rest_framework.exceptions import NotFound
            raise NotFound("Consultation session not found.")

        return Response({
            "success": True,
            "data": SessionSerializer(session).data
        })


class SessionAcceptView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):
        try:
            session = SessionService.accept_session(
                session_id=session_id,
                provider=request.user
            )
        except ConsultationSession.DoesNotExist:
            from rest_framework.exceptions import NotFound
            raise NotFound("Consultation session not found.")

        return Response({
            "success": True,
            "data": SessionSerializer(session).data
        })


class SessionStartView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):
        try:
            session = SessionService.start_session(
                session_id=session_id,
                user=request.user
            )
        except ConsultationSession.DoesNotExist:
            from rest_framework.exceptions import NotFound
            raise NotFound("Consultation session not found.")

        return Response({
            "success": True,
            "data": SessionSerializer(session).data
        })


class SessionEndView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):
        try:
            session = SessionService.end_session(
                session_id=session_id,
                actor=request.user
            )
        except ConsultationSession.DoesNotExist:
            from rest_framework.exceptions import NotFound
            raise NotFound("Consultation session not found.")

        return Response({
            "success": True,
            "data": SessionSerializer(session).data
        })
