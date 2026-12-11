from rest_framework import serializers


class BillingResponseSerializer(serializers.Serializer):
    session_id = serializers.UUIDField()
    newly_billed_minutes = serializers.IntegerField()
    total_billed_minutes = serializers.IntegerField()
    total_billed = serializers.DecimalField(
        max_digits=12,
        decimal_places=2
    )
    remaining_balance = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False
    )
    message = serializers.CharField()