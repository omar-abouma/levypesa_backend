from django.db import models
import secrets

class MerchantProject(models.Model):
    name = models.CharField(max_length=255)
    owner = models.ForeignKey('wallet.User', on_delete=models.CASCADE)
    collection_wallet = models.OneToOneField(
        'wallet.Wallet', 
        on_delete=models.PROTECT, 
        related_name='merchant_project'
    )
    
    # API Credentials
    client_id = models.CharField(max_length=50, unique=True, editable=False)
    api_key = models.CharField(max_length=128, unique=True, editable=False)
    secret_key = models.CharField(max_length=128, unique=True, editable=False)
    
    callback_url = models.URLField(help_text="URL ya kurudisha majibu ya muamala")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.client_id:
            self.client_id = f"LP_CID_{secrets.token_hex(4).upper()}"
        if not self.api_key:
            self.api_key = f"lp_sk_{secrets.token_urlsafe(32)}"
        if not self.secret_key:
            self.secret_key = secrets.token_urlsafe(64)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.client_id})"