# gateway/services.py
import requests
from datetime import datetime
from django.conf import settings

class MicroLevyService:
    """Handles communication with MicroLevy system"""
    
    def __init__(self):
        self.base_url = getattr(settings, 'MICROLEVY_URL', 'http://localhost:8001')
        self.api_key = getattr(settings, 'MICROLEVY_API_KEY', '')
        self.test_mode = True  # Set to False when MicroLevy is live
    
    def validate_trader(self, trader_id):
        """Check if trader exists in MicroLevy"""
        if self.test_mode:
            print(f"🔧 TEST MODE: Validating trader {trader_id}")
            return {
                'id': trader_id,
                'name': 'Test Trader',
                'phone': '0772117784',
                'email': 'trader@test.com'
            }
        try:
            response = requests.get(
                f"{self.base_url}/api/traders/{trader_id}",
                headers={'Authorization': f'Bearer {self.api_key}'},
                timeout=10
            )
            if response.status_code == 200:
                return response.json()
            return None
        except:
            return None
    
    def notify_payment_pending(self, trader_id, checkout_id, amount):
        """Notify MicroLevy about pending payment"""
        if self.test_mode:
            print(f"🔧 TEST MODE: Pending payment notification")
            print(f"   Trader: {trader_id}")
            print(f"   Checkout: {checkout_id}")
            print(f"   Amount: {amount}")
            return True
        return False
    
    def notify_payment_success(self, trader_id, checkout_id, reference, amount):
        """Notify MicroLevy about successful payment"""
        if self.test_mode:
            print(f"🔧 TEST MODE: Payment success notification")
            print(f"   Trader: {trader_id}")
            print(f"   Checkout: {checkout_id}")
            print(f"   Reference: {reference}")
            print(f"   Amount: {amount}")
            return True
        return False
    
    def request_receipt_generation(self, trader_id, reference, amount):
        """Ask MicroLevy to generate a receipt"""
        if self.test_mode:
            print(f"🔧 TEST MODE: Receipt generation request")
            return {
                'receipt_number': f"RCP-{reference[:8].upper()}",
                'reference': reference,
                'amount': amount,
                'date': datetime.now().isoformat(),
                'qr_code': 'base64_encoded_qr_data'
            }
        return None


class NotificationService:
    """Handle notifications to traders"""
    
    @staticmethod
    def send_payment_notification(phone, message, amount, reference):
        """Send SMS/Email notification"""
        print(f"\n📱 NOTIFICATION to {phone}:")
        print(f"   {message}")
        print(f"   Amount: {amount} TZS")
        print(f"   Reference: {reference}")
        
        # In production, integrate with SMS/Email service here
        # Example: send_sms(phone, message)
        # Example: send_email(phone, message)
        
        return True