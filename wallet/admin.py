from django.contrib import admin
from .models import User, Wallet, Transaction, Receipt


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('id', 'full_name', 'phone_number', 'email', 'created_at')
    search_fields = ('phone_number', 'full_name', 'email')
    list_filter = ('created_at',)
    ordering = ('-created_at',)
    fieldsets = (
        ('Personal Information', {
            'fields': ('full_name', 'phone_number', 'email', 'pin')
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )
    readonly_fields = ('created_at',)


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'user_phone', 'balance', 'status')
    list_display_links = ('id', 'user')
    search_fields = ('user__phone_number', 'user__full_name', 'user__email')
    list_filter = ('status',)
    ordering = ('-id',)
    
    def user_phone(self, obj):
        return obj.user.phone_number
    user_phone.short_description = 'Phone Number'
    user_phone.admin_order_field = 'user__phone_number'


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = (
        'reference_number',
        'sender_info',
        'receiver_info',
        'amount',
        'transaction_type',
        'status',
        'created_at',
        'has_receipt'
    )
    list_display_links = ('reference_number',)
    search_fields = ('reference_number', 'sender__user__phone_number', 'receiver__user__phone_number')
    list_filter = ('transaction_type', 'status', 'created_at')
    ordering = ('-created_at',)
    readonly_fields = ('reference_number', 'created_at', 'completed_at', 'checkout_request_id')
    
    fieldsets = (
        ('Transaction Information', {
            'fields': ('reference_number', 'transaction_type', 'amount', 'status', 'created_at', 'completed_at')
        }),
        ('Parties Involved', {
            'fields': ('sender', 'receiver')
        }),
        ('STK Push Information', {
            'fields': ('checkout_request_id', 'merchant_request_id', 'response_code', 'response_description'),
            'classes': ('collapse',)
        }),
    )
    
    def sender_info(self, obj):
        if obj.sender:
            return f"{obj.sender.user.phone_number} - {obj.sender.user.full_name}"
        return "CASH DEPOSIT"
    sender_info.short_description = 'Sender'
    sender_info.admin_order_field = 'sender__user__phone_number'
    
    # HAPA PEKEE NDIPO PALIPOONGEZWA LOGIC YA GATEWAY
    def receiver_info(self, obj):
        if obj.receiver:
            # Ikiwa wallet hii ni ya Merchant wa Gateway, onyesha jina la project
            if hasattr(obj.receiver, 'merchant_project'):
                from django.utils.html import format_html
                return format_html('<span style="color: #26a69a; font-weight: bold;">[PROJ] {}</span>', 
                                   obj.receiver.merchant_project.name)
            
            return f"{obj.receiver.user.phone_number} - {obj.receiver.user.full_name}"
        return "Unknown"
    receiver_info.short_description = 'Receiver'
    receiver_info.admin_order_field = 'receiver__user__phone_number'
    
    def has_receipt(self, obj):
        try:
            if obj.receipt:
                return True
        except:
            pass
        return False
    has_receipt.short_description = 'Receipt'
    has_receipt.boolean = True


# ========== RECEIPT ADMIN ==========
@admin.register(Receipt)
class ReceiptAdmin(admin.ModelAdmin):
    list_display = (
        'receipt_number',
        'transaction_link',
        'sender_name',
        'sender_phone',
        'amount_display',
        'payment_date',
        'email_sent_status',
        'has_qr'
    )
    list_display_links = ('receipt_number', 'transaction_link')
    search_fields = ('receipt_number', 'sender_name', 'sender_phone', 'sender_email', 'receiver_name', 'receiver_phone')
    list_filter = ('email_sent', 'payment_date', 'generated_at')
    ordering = ('-payment_date',)
    readonly_fields = ('receipt_number', 'generated_at', 'qr_code_data', 'show_qr_code')
    
    fieldsets = (
        ('Receipt Information', {
            'fields': ('receipt_number', 'transaction', 'amount', 'payment_date', 'generated_at')
        }),
        ('Sender Information', {
            'fields': ('sender_name', 'sender_phone', 'sender_email')
        }),
        ('Receiver Information', {
            'fields': ('receiver_name', 'receiver_phone')
        }),
        ('QR Code', {
            'fields': ('show_qr_code', 'qr_code_data'),
            'classes': ('collapse',)
        }),
        ('Email Status', {
            'fields': ('email_sent', 'email_sent_at')
        }),
        ('PDF File', {
            'fields': ('pdf_file',),
            'classes': ('collapse',)
        }),
    )
    
    def transaction_link(self, obj):
        from django.utils.html import format_html
        return format_html('<a href="/admin/wallet/transaction/{}/change/">{}</a>', 
                          obj.transaction.id, 
                          str(obj.transaction.reference_number)[:8] + '...')
    transaction_link.short_description = 'Transaction'
    
    def amount_display(self, obj):
        from django.utils.html import format_html
        return format_html('<strong>{:.2f} TZS</strong>', obj.amount)
    amount_display.short_description = 'Amount'
    amount_display.admin_order_field = 'amount'
    
    def email_sent_status(self, obj):
        from django.utils.html import format_html
        if obj.email_sent:
            return format_html('<span style="color: green;">✓ Sent</span>')
        return format_html('<span style="color: red;">✗ Not Sent</span>')
    email_sent_status.short_description = 'Email Status'
    email_sent_status.admin_order_field = 'email_sent'
    
    def has_qr(self, obj):
        return bool(obj.qr_code_data)
    has_qr.short_description = 'QR Code'
    has_qr.boolean = True
    
    def show_qr_code(self, obj):
        """Display QR code in admin"""
        from django.utils.html import format_html
        if obj.qr_code_data:
            return format_html('<img src="data:image/png;base64,{}" style="width: 150px; height: 150px;" />', 
                              obj.qr_code_data)
        return "No QR Code Available"
    show_qr_code.short_description = 'QR Code Preview'
    
    # Custom actions
    actions = ['mark_email_sent', 'mark_email_not_sent', 'generate_qr_code']
    
    def mark_email_sent(self, request, queryset):
        from datetime import datetime
        updated = queryset.update(email_sent=True, email_sent_at=datetime.now())
        self.message_user(request, f"{updated} receipts marked as email sent.")
    mark_email_sent.short_description = "Mark selected receipts as email sent"
    
    def mark_email_not_sent(self, request, queryset):
        updated = queryset.update(email_sent=False, email_sent_at=None)
        self.message_user(request, f"{updated} receipts marked as email not sent.")
    mark_email_not_sent.short_description = "Mark selected receipts as email not sent"
    
    def generate_qr_code(self, request, queryset):
        import qrcode
        import base64
        from io import BytesIO
        
        count = 0
        for receipt in queryset:
            if not receipt.qr_code_data:
                qr_data = f"""
                LEVYPESA RECEIPT
                Receipt: {receipt.receipt_number}
                Amount: {receipt.amount} TZS
                Date: {receipt.payment_date}
                From: {receipt.sender_name}
                To: {receipt.receiver_name}
                Ref: {receipt.transaction.reference_number}
                """.strip()
                
                qr = qrcode.QRCode(version=1, box_size=10, border=5)
                qr.add_data(qr_data)
                qr.make(fit=True)
                img = qr.make_image(fill_color="black", back_color="white")
                
                buffer = BytesIO()
                img.save(buffer, format="PNG")
                qr_base64 = base64.b64encode(buffer.getvalue()).decode()
                
                receipt.qr_code_data = qr_base64
                receipt.save()
                count += 1
        
        self.message_user(request, f"QR codes generated for {count} receipts.")
    generate_qr_code.short_description = "Generate QR codes for selected receipts"


admin.site.site_header = "LevyPesa Administration"
admin.site.site_title = "LevyPesa Admin"
admin.site.index_title = "Welcome to LevyPesa Management System"