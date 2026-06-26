from rest_framework import serializers
from .models import MerchantProject
from wallet.models import Transaction

class MerchantProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = MerchantProject
        fields = ['name', 'client_id', 'callback_url', 'is_active']

class TransactionStatusSerializer(serializers.ModelSerializer):
    receiver_name = serializers.ReadOnlyField(source='receiver.merchant_project.name')
    
    class Meta:
        model = Transaction
        fields = ['id', 'amount', 'status', 'receiver_name', 'created_at', 'completed_at']