from rest_framework import serializers

from consultations.models import ConsultationSession


class SessionCreateSerializer(serializers.Serializer):
    # No rate or user ID accepted from the client.
    pass


class AssignProviderSerializer(serializers.Serializer):
    provider_id = serializers.IntegerField()


class SessionSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(read_only=True)
    provider_id = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = ConsultationSession
        fields = [
            "id",
            "user_id",
            "provider_id",
            "status",
            "per_minute_cost",
            "started_at",
            "ended_at",
            "ended_by",
            "end_reason",
            "billed_minutes",
            "total_billed",
            "actual_duration_seconds",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
