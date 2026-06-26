from django.contrib import admin
from .models import MerchantProject

@admin.register(MerchantProject)
class MerchantProjectAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner_phone', 'client_id', 'is_active', 'created_at')
    search_fields = ('name', 'client_id', 'owner__phone_number')
    list_filter = ('is_active', 'created_at')
    
    # Hizi ni read-only ili admin asizibadilishe kwa bahati mbaya
    readonly_fields = ('client_id', 'api_key', 'secret_key', 'created_at')

    fieldsets = (
        ('Taarifa za Mradi', {
            'fields': ('name', 'owner', 'collection_wallet', 'is_active')
        }),
        ('API Access (SIRI)', {
            'fields': ('client_id', 'api_key', 'secret_key'),
            'description': "API Keys zinazotumiwa na Projects (mfano: MicroLevy) kuunganishwa na LevyPesa."
        }),
        ('Mawasiliano', {
            'fields': ('callback_url', 'created_at')
        }),
    )

    def owner_phone(self, obj):
        return obj.owner.phone_number
    owner_phone.short_description = 'Owner Phone'