from django.db import models
from django.contrib.auth.hashers import make_password, check_password
from decimal import Decimal
import uuid


class User(models.Model):
    full_name = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=15, unique=True)
    email = models.EmailField(max_length=100, blank=True, null=True)  # Add email field
    pin = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)

    def set_pin(self, raw_pin):
        self.pin = make_password(raw_pin)

    def check_pin(self, raw_pin):
        return check_password(raw_pin, self.pin)

    # 🔒 Auto-hash PIN if not hashed
    def save(self, *args, **kwargs):
        if self.pin and not self.pin.startswith("pbkdf2_"):
            self.set_pin(self.pin)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.phone_number} - {self.full_name}"


class Wallet(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00")
    )
    status = models.CharField(max_length=20, default="ACTIVE")

    def __str__(self):
        return f"{self.user.phone_number} Wallet"


class Transaction(models.Model):

    TRANSACTION_TYPES = (
        ('DEPOSIT', 'Deposit'),
        ('TRANSFER', 'Transfer'),
        ('STK_PUSH', 'STK Push'),
    )

    STATUS_CHOICES = (
        ('PENDING', 'Pending'),
        ('SUCCESS', 'Success'),
        ('FAILED', 'Failed'),
        ('CANCELLED', 'Cancelled'),
    )

    reference_number = models.UUIDField(
        default=uuid.uuid4,
        editable=False,
        unique=True
    )

    sender = models.ForeignKey(
        Wallet,
        on_delete=models.SET_NULL,
        null=True,
        related_name="sent_transactions"
    )

    receiver = models.ForeignKey(
        Wallet,
        on_delete=models.SET_NULL,
        null=True,
        related_name="received_transactions"
    )

    amount = models.DecimalField(max_digits=12, decimal_places=2)
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")
    created_at = models.DateTimeField(auto_now_add=True)
    
    # STK PUSH FIELDS
    checkout_request_id = models.CharField(
        max_length=100, 
        unique=True, 
        null=True, 
        blank=True
    )
    
    merchant_request_id = models.CharField(
        max_length=100, 
        null=True, 
        blank=True
    )
    
    response_code = models.CharField(
        max_length=10, 
        null=True, 
        blank=True
    )
    
    response_description = models.TextField(
        null=True, 
        blank=True
    )
    
    completed_at = models.DateTimeField(
        null=True, 
        blank=True
    )
    
    # ========== FIELD MPYA KWA AJILI YA GATEWAY ==========
    sender_phone = models.CharField(
        max_length=15, 
        null=True, 
        blank=True, 
        help_text="Phone number of sender (for gateway transactions)"
    )

    def __str__(self):
        return str(self.reference_number)
    
    class Meta:
        ordering = ['-created_at']


# ========== RECEIPT MODEL ==========
class Receipt(models.Model):
    """
    Receipt model for storing payment receipts
    """
    receipt_number = models.CharField(max_length=50, unique=True)
    transaction = models.OneToOneField(
        Transaction, 
        on_delete=models.CASCADE,
        related_name='receipt',
        help_text="The transaction this receipt belongs to"
    )
    sender_name = models.CharField(max_length=100)
    sender_phone = models.CharField(max_length=15)
    sender_email = models.EmailField(max_length=100, blank=True, null=True)
    receiver_name = models.CharField(max_length=100)
    receiver_phone = models.CharField(max_length=15)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_date = models.DateTimeField()
    generated_at = models.DateTimeField(auto_now_add=True)
    
    # Receipt metadata
    qr_code_data = models.TextField(blank=True, null=True, help_text="Base64 encoded QR code")
    pdf_file = models.FileField(upload_to='receipts/', blank=True, null=True)
    email_sent = models.BooleanField(default=False)
    email_sent_at = models.DateTimeField(blank=True, null=True)
    
    class Meta:
        ordering = ['-generated_at']
        verbose_name = "Receipt"
        verbose_name_plural = "Receipts"
    
    def __str__(self):
        return f"Receipt {self.receipt_number} - {self.amount} TZS"
    
    def generate_receipt_number(self):
        """Generate a unique receipt number"""
        import random
        import string
        from datetime import datetime
        timestamp = datetime.now().strftime('%Y%m%d')
        random_chars = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        return f"RCP-{timestamp}-{random_chars}"
    
    def save(self, *args, **kwargs):
        if not self.receipt_number:
            self.receipt_number = self.generate_receipt_number()
        super().save(*args, **kwargs)



