
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination

from wallet.models import Wallet
from wallet.serializers import (
    WalletSerializer,
    WalletTransactionSerializer,
)


class WalletDetailView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        wallet, created = Wallet.objects.get_or_create(
            user=request.user
        )

        serializer = WalletSerializer(wallet)

        return Response({
            "success": True,
            "data": serializer.data,
        })


class WalletTransactionPagination(PageNumberPagination):

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class WalletTransactionListView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        wallet, created = Wallet.objects.get_or_create(
            user=request.user
        )

        transactions = wallet.transactions.all()

        paginator = WalletTransactionPagination()

        page = paginator.paginate_queryset(
            transactions,
            request,
        )

        serializer = WalletTransactionSerializer(
            page,
            many=True,
        )

        return paginator.get_paginated_response({
            "success": True,
            "data": serializer.data,
        })
