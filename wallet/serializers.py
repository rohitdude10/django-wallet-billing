
from rest_framework import serializers

from wallet.models import Wallet, WalletTransaction


class WalletSerializer(serializers.ModelSerializer):

    username = serializers.CharField(
        source="user.username",
        read_only=True,
    )

    class Meta:
        model = Wallet
        fields = [
            "id",
            "username",
            "balance",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class WalletTransactionSerializer(
    serializers.ModelSerializer
):

    class Meta:
        model = WalletTransaction
        fields = [
            "id",
            "transaction_type",
            "amount",
            "reference",
            "description",
            "created_at",
        ]
        read_only_fields = fields
