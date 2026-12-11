
from django.urls import path

from recharge.views import (
    RechargeInitiateView,
    RechargeCallbackView,
)

urlpatterns = [
    path("initiate/", RechargeInitiateView.as_view(), name="recharge-initiate"),
    path("callback/", RechargeCallbackView.as_view(), name="recharge-callback"),
]
