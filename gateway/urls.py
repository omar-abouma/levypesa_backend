from django.urls import path
from .views import (
    InitiatePaymentView, 
    ConfirmPaymentView, 
    TestCallbackView,
    MerchantRegisterView,
    MerchantBalanceView,
    MerchantTransactionsView,
    MerchantInfoView,
    MerchantUpdateCallbackView,
    AdminMerchantListView,
    AdminMerchantDetailView,
    AdminMerchantToggleStatusView,
    AdminMerchantRegenerateKeysView,
    AdminMerchantTransactionsView,
    MerchantCredentialsPDFView,      # ← Hii
    MerchantCredentialsPrintView     # ← Hii
)

urlpatterns = [
    # Payment endpoints
    path('v1/payments/initiate/', InitiatePaymentView.as_view(), name='gateway-initiate'),
    path('v1/payments/confirm/', ConfirmPaymentView.as_view(), name='gateway-confirm'),
    
    # Callback test endpoint
    path('v1/callback/', TestCallbackView.as_view(), name='test-callback'),
    path('callback/', TestCallbackView.as_view(), name='simple-callback'),
    
    # Merchant management endpoints
    path('v1/merchant/register/', MerchantRegisterView.as_view(), name='merchant-register'),
    path('v1/merchant/balance/', MerchantBalanceView.as_view(), name='merchant-balance'),
    path('v1/merchant/transactions/', MerchantTransactionsView.as_view(), name='merchant-transactions'),
    path('v1/merchant/info/', MerchantInfoView.as_view(), name='merchant-info'),
    path('v1/merchant/update-callback/', MerchantUpdateCallbackView.as_view(), name='merchant-update-callback'),
    
    # Admin management endpoints
    path('admin/merchants/', AdminMerchantListView.as_view(), name='admin-merchants'),
    path('admin/merchants/<int:merchant_id>/', AdminMerchantDetailView.as_view(), name='admin-merchant-detail'),
    path('admin/merchants/<int:merchant_id>/toggle-status/', AdminMerchantToggleStatusView.as_view(), name='admin-merchant-toggle'),
    path('admin/merchants/<int:merchant_id>/regenerate-keys/', AdminMerchantRegenerateKeysView.as_view(), name='admin-merchant-regenerate'),
    path('admin/merchants/<int:merchant_id>/transactions/', AdminMerchantTransactionsView.as_view(), name='admin-merchant-transactions'),
    
    # Credentials generation - PDF only
    path('admin/merchants/<int:merchant_id>/credentials/pdf/', MerchantCredentialsPDFView.as_view(), name='merchant-credentials-pdf'),
    path('admin/merchants/<int:merchant_id>/print/', MerchantCredentialsPrintView.as_view(), name='merchant-print'),
]