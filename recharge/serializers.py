
from rest_framework import serializers

from recharge.models import Recharge


class RechargeInitiateSerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=__import__("decimal").Decimal("0.01")
    )


class RechargeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Recharge
        fields = [
            "id",
            "amount",
            "reference",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class RechargeCallbackSerializer(serializers.Serializer):
    reference = serializers.CharField(max_length=100)

    status = serializers.ChoiceField(
        choices=[
            Recharge.Status.SUCCESS,
            Recharge.Status.FAILED,
        ]
    )
