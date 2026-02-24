from django.urls import path
from .views import (
    GatewayPaymentInitiateView,
    GatewayPaymentConfirmView,
    GatewayPaymentStatusView,
    GatewayWebhookMicroLevyView,
    GatewayInfoView
)

urlpatterns = [
    # Gateway endpoints for MicroLevy
    path('pay', GatewayPaymentInitiateView.as_view(), name='gateway-pay'),
    path('pay/confirm', GatewayPaymentConfirmView.as_view(), name='gateway-confirm'),
    path('pay/status/<str:checkout_id>/', GatewayPaymentStatusView.as_view(), name='gateway-status'),
    path('webhook/microlevy', GatewayWebhookMicroLevyView.as_view(), name='gateway-webhook'),
    path('info', GatewayInfoView.as_view(), name='gateway-info'),
]