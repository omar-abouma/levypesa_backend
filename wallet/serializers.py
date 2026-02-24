from rest_framework import serializers
from .models import Transaction, User, Wallet, Receipt  # Add Receipt import


# Serializer for handling deposit requests
class DepositSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=15)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)


# Serializer for handling transfer serializer request
class TransferSerializer(serializers.Serializer):
    sender_phone = serializers.CharField(max_length=15)
    receiver_phone = serializers.CharField(max_length=15)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    pin = serializers.CharField(max_length=6)


# Serializer for transaction history
class TransactionSerializer(serializers.ModelSerializer):
    sender_phone = serializers.CharField(source='sender.user.phone_number', read_only=True)
    receiver_phone = serializers.CharField(source='receiver.user.phone_number', read_only=True)
    sender_name = serializers.CharField(source='sender.user.full_name', read_only=True)
    receiver_name = serializers.CharField(source='receiver.user.full_name', read_only=True)
    
    class Meta:
        model = Transaction
        fields = [
            'reference_number',
            'transaction_type',
            'amount',
            'status',
            'sender_phone',
            'receiver_phone',
            'sender_name',
            'receiver_name',
            'created_at',
            'completed_at',
            'checkout_request_id',
            'merchant_request_id',
            'response_code',
            'response_description'
        ]


class BalanceCheckSerializer(serializers.Serializer):
    """
    Serializer for balance check request
    """
    phone_number = serializers.CharField(max_length=15, help_text="User's phone number")


# ========== STK PUSH SERIALIZERS ==========

class STKPushSerializer(serializers.Serializer):
    """
    Initiate STK Push - like M-Pesa's /stkpush endpoint
    """
    sender_phone = serializers.CharField(max_length=15, help_text="Phone number sending money")
    receiver_phone = serializers.CharField(max_length=15, help_text="Phone number receiving money")
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, help_text="Amount to transfer")
    account_reference = serializers.CharField(
        max_length=50, required=False, default="LEVYPESA",
        help_text="Account reference (optional)"
    )


class STKPushConfirmSerializer(serializers.Serializer):
    """
    Confirm STK Push with PIN
    """
    checkout_request_id = serializers.CharField(max_length=100, help_text="Checkout request ID from initiate response")
    pin = serializers.CharField(max_length=6, help_text="User's 4-6 digit PIN")


class STKPushStatusSerializer(serializers.Serializer):
    """
    Check status of STK Push transaction
    """
    checkout_request_id = serializers.CharField(max_length=100, help_text="Checkout request ID to check")


class STKPushCancelSerializer(serializers.Serializer):
    """
    Cancel pending STK Push transaction
    """
    checkout_request_id = serializers.CharField(max_length=100, help_text="Checkout request ID to cancel")


# ========== USER REGISTRATION SERIALIZER (UPDATED WITH EMAIL) ==========
class UserRegistrationSerializer(serializers.Serializer):
    """
    Register a new user with optional email
    """
    phone_number = serializers.CharField(max_length=15)
    full_name = serializers.CharField(max_length=100)
    email = serializers.EmailField(required=False, allow_blank=True, help_text="User's email address for receipts")  # 👈 NEW
    pin = serializers.CharField(max_length=6, write_only=True)
    initial_balance = serializers.DecimalField(max_digits=12, decimal_places=2, default=0)


# ========== USER SERIALIZER (FOR LISTING USERS WITH EMAIL) ==========
class UserSerializer(serializers.ModelSerializer):
    """
    Serializer for User model
    """
    class Meta:
        model = User
        fields = ['id', 'phone_number', 'full_name', 'email', 'created_at']


# ========== RECEIPT SERIALIZERS ==========

class ReceiptSerializer(serializers.ModelSerializer):
    """
    Complete receipt serializer
    """
    transaction_reference = serializers.CharField(source='transaction.reference_number', read_only=True)
    transaction_type = serializers.CharField(source='transaction.transaction_type', read_only=True)
    
    class Meta:
        model = Receipt
        fields = [
            'id',
            'receipt_number',
            'transaction_reference',
            'transaction_type',
            'sender_name',
            'sender_phone',
            'sender_email',
            'receiver_name',
            'receiver_phone',
            'amount',
            'payment_date',
            'generated_at',
            'qr_code_data',
            'email_sent',
            'email_sent_at'
        ]
        read_only_fields = ['id', 'receipt_number', 'generated_at']


class ReceiptListSerializer(serializers.ModelSerializer):
    """
    Simplified serializer for listing receipts
    """
    transaction_reference = serializers.CharField(source='transaction.reference_number', read_only=True)
    
    class Meta:
        model = Receipt
        fields = [
            'receipt_number',
            'transaction_reference',
            'amount',
            'payment_date',
            'email_sent'
        ]


class ReceiptGenerateSerializer(serializers.Serializer):
    """
    Serializer for generating a receipt
    """
    transaction_reference = serializers.UUIDField()