from django.urls import path
from . import views

urlpatterns = [
    # ============================================================
    # ADMIN AUTHENTICATION (for LevyPesa Frontend)
    # ============================================================
    # Main admin endpoints
    path('admin-login/', views.AdminLoginView.as_view(), name='admin-login'),
    path('admin-logout/', views.AdminLogoutView.as_view(), name='admin-logout'),
    path('admin-check/', views.AdminCheckView.as_view(), name='admin-check'),
    
    # Alternative auth endpoints (for frontend compatibility)
    path('auth/login/', views.AdminLoginView.as_view(), name='auth-login'),
    path('auth/logout/', views.AdminLogoutView.as_view(), name='auth-logout'),
    path('auth/check/', views.AdminCheckView.as_view(), name='auth-check'),
    
    # ============================================================
    # USER MANAGEMENT
    # ============================================================
    path('users/register', views.UserRegistrationAPIView.as_view(), name='user-register'),
    path('users/', views.ListUsersAPIView.as_view(), name='user-list'),
    
    # ============================================================
    # CORE TRANSACTIONS
    # ============================================================
    path('deposit/', views.DepositAPIView.as_view(), name='deposit'),
    path('transfer/', views.TransferAPIView.as_view(), name='transfer'),
    path('balance/<str:phone_number>/', views.BalanceCheckAPIView.as_view(), name='balance-check'),
    path('history/<str:phone_number>/', views.TransactionHistoryAPIView.as_view(), name='transaction-history'),
    path('transaction/<uuid:reference_number>/', views.TransactionDetailAPIView.as_view(), name='transaction-detail'),
    
    # ============================================================
    # STK PUSH ENDPOINTS (M-Pesa Style)
    # ============================================================
    path('stkpush/', views.STKPushInitiateAPIView.as_view(), name='stkpush-initiate'),
    path('stkpush/confirm/', views.STKPushConfirmAPIView.as_view(), name='stkpush-confirm'),
    path('stkpush/status/<str:checkout_id>/', views.STKPushStatusAPIView.as_view(), name='stkpush-status'),
    path('stkpush/cancel/<str:checkout_id>/', views.STKPushCancelAPIView.as_view(), name='stkpush-cancel'),
    
    # ============================================================
    # RECEIPT ENDPOINTS
    # ============================================================
    # API endpoints (JSON)
    path('receipts/<str:receipt_number>/', views.ReceiptDetailView.as_view(), name='receipt-detail'),
    path('receipts/transaction/<str:reference_number>/', views.ReceiptByTransactionView.as_view(), name='receipt-by-transaction'),
    path('receipts/user/<str:phone_number>/', views.ReceiptListByPhoneView.as_view(), name='receipts-by-user'),
    path('receipts/<str:receipt_number>/qrcode/', views.ReceiptQRCodeView.as_view(), name='receipt-qrcode'),
    path('receipts/generate/', views.ReceiptGenerateView.as_view(), name='receipt-generate'),
    path('receipts/<str:receipt_number>/email-status/', views.ReceiptEmailStatusView.as_view(), name='receipt-email-status'),
    
    # View/Download endpoints (HTML/File)
    path('receipts/<str:receipt_number>/view/', views.ReceiptViewHTMLView.as_view(), name='receipt-view'),
    path('receipts/<str:receipt_number>/download/', views.ReceiptDownloadView.as_view(), name='receipt-download'),
    path('receipts/<str:receipt_number>/print/', views.ReceiptPrintView.as_view(), name='receipt-print'),
    path('receipts/<str:receipt_number>/email/', views.ReceiptEmailView.as_view(), name='receipt-email'),
    path('receipts/bulk-download/', views.ReceiptBulkDownloadView.as_view(), name='receipt-bulk-download'),
]