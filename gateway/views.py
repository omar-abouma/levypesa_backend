import uuid
import requests
import threading
import qrcode
import base64
import json
from io import BytesIO
from datetime import datetime
from django.utils import timezone
from django.db import transaction as db_transaction
from django.core.mail import EmailMessage
from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from wallet.models import User, Wallet, Transaction, Receipt
from .models import MerchantProject


# ========== EMAIL HELPER FUNCTION ==========

def send_transaction_email(user, transaction, receipt, role):
    """Send transaction confirmation email to user"""
    try:
        if not user.email:
            print(f"⚠️ No email for {user.full_name}, skipping notification")
            return False
            
        print(f"\n📧 ===== SENDING TRANSACTION EMAIL =====")
        print(f"To: {user.email}")
        print(f"Name: {user.full_name}")
        print(f"Role: {role}")
        print(f"Amount: {transaction.amount} TZS")
        
        sender_name = transaction.sender.user.full_name if transaction.sender else "Customer"
        sender_phone = transaction.sender.user.phone_number if transaction.sender else transaction.sender_phone or "N/A"
        receiver_name = transaction.receiver.user.full_name if transaction.receiver else "Merchant"
        receiver_phone = transaction.receiver.user.phone_number if transaction.receiver else "N/A"
        new_balance = user.wallet.balance
        
        if role == 'sender' or role == 'payer':
            subject = f"📤 You sent {transaction.amount} TZS via LevyPesa"
            greeting = f"You have successfully sent {transaction.amount} TZS"
            icon = "📤"
        elif role == 'receiver':
            subject = f"💰 You received {transaction.amount} TZS via LevyPesa"
            greeting = f"You have received {transaction.amount} TZS"
            icon = "💰"
        else:
            subject = f"LevyPesa Transaction - {transaction.amount} TZS"
            greeting = f"Transaction of {transaction.amount} TZS completed"
            icon = "✓"
        
        html_message = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <style>
                body {{ font-family: 'Segoe UI', Arial, sans-serif; line-height: 1.6; color: #333; margin: 0; padding: 0; background-color: #f5f5f5; }}
                .container {{ max-width: 600px; margin: 20px auto; background: white; border-radius: 15px; overflow: hidden; box-shadow: 0 10px 30px rgba(0,0,0,0.1); }}
                .header {{ background: linear-gradient(135deg, #4CAF50 0%, #45a049 100%); color: white; padding: 30px; text-align: center; }}
                .header h1 {{ margin: 0; font-size: 32px; }}
                .header p {{ margin: 5px 0 0; opacity: 0.9; }}
                .content {{ padding: 30px; }}
                .amount-box {{ background: #f8f9fa; border-radius: 10px; padding: 20px; text-align: center; margin-bottom: 25px; border: 2px dashed #4CAF50; }}
                .amount {{ color: #4CAF50; font-size: 42px; font-weight: bold; }}
                .amount-label {{ color: #666; font-size: 14px; text-transform: uppercase; letter-spacing: 1px; }}
                .details {{ background: #f8f9fa; border-radius: 10px; padding: 20px; margin-bottom: 25px; }}
                .detail-row {{ display: flex; justify-content: space-between; padding: 12px 0; border-bottom: 1px solid #e0e0e0; }}
                .detail-row:last-child {{ border-bottom: none; }}
                .label {{ font-weight: 600; color: #555; }}
                .value {{ color: #333; font-weight: 500; }}
                .receipt-number {{ font-family: monospace; font-size: 14px; background: #e8f5e9; padding: 4px 8px; border-radius: 4px; }}
                .role-badge {{ display: inline-block; padding: 5px 20px; background: #4CAF50; color: white; border-radius: 25px; font-size: 14px; font-weight: 600; margin-bottom: 20px; }}
                .footer {{ text-align: center; padding: 20px; background: #f5f5f5; color: #666; font-size: 12px; }}
                .button {{ display: inline-block; padding: 12px 30px; background: #4CAF50; color: white; text-decoration: none; border-radius: 25px; margin: 10px; font-weight: 600; }}
                .button:hover {{ background: #45a049; }}
                .balance-box {{ background: #e8f5e9; border-radius: 10px; padding: 15px; margin: 20px 0; text-align: center; }}
                .balance {{ font-size: 24px; font-weight: bold; color: #4CAF50; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>{icon} LevyPesa</h1>
                    <p>Mobile Money Transaction</p>
                </div>
                
                <div class="content">
                    <div style="text-align: center;">
                        <span class="role-badge">{role.upper()}</span>
                    </div>
                    
                    <p style="text-align: center; font-size: 18px;">Dear <strong>{user.full_name}</strong>,</p>
                    <p style="text-align: center;">{greeting}</p>
                    
                    <div class="amount-box">
                        <div class="amount-label">Transaction Amount</div>
                        <div class="amount">{transaction.amount} TZS</div>
                    </div>
                    
                    <div class="details">
                        <div class="detail-row">
                            <span class="label">Transaction Type:</span>
                            <span class="value"><strong>{transaction.transaction_type}</strong></span>
                        </div>
                        <div class="detail-row">
                            <span class="label">Reference Number:</span>
                            <span class="value receipt-number">{transaction.reference_number}</span>
                        </div>
                        <div class="detail-row">
                            <span class="label">Date & Time:</span>
                            <span class="value">{transaction.completed_at.strftime('%Y-%m-%d %H:%M:%S')}</span>
                        </div>
                        <div class="detail-row">
                            <span class="label">From:</span>
                            <span class="value">{sender_name} ({sender_phone})</span>
                        </div>
                        <div class="detail-row">
                            <span class="label">To:</span>
                            <span class="value">{receiver_name} ({receiver_phone})</span>
                        </div>
                        <div class="detail-row">
                            <span class="label">Receipt Number:</span>
                            <span class="value receipt-number">{receipt.receipt_number}</span>
                        </div>
                    </div>
                    
                    <div class="balance-box">
                        <div class="amount-label">Your New Balance</div>
                        <div class="balance">{new_balance} TZS</div>
                    </div>
                    
                    <div style="text-align: center; margin: 30px 0;">
                        <a href="http://127.0.0.1:8000/api/receipts/{receipt.receipt_number}/view/" class="button" style="margin-right: 10px;">📄 View Receipt</a>
                        <a href="http://127.0.0.1:8000/api/receipts/{receipt.receipt_number}/download/" class="button button-secondary">📥 Download PDF</a>
                    </div>
                </div>
                
                <div class="footer">
                    <p>Thank you for using LevyPesa!</p>
                    <p>This is an automated message, please do not reply.</p>
                    <p style="margin-top: 15px;">© 2026 LevyPesa. All rights reserved.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        email_message = EmailMessage(
            subject=subject,
            body=html_message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[user.email],
        )
        email_message.content_subtype = "html"
        email_message.send()
        
        print(f"✅ Email sent successfully to {user.email} ({role})")
        return True
        
    except Exception as e:
        print(f"❌ Error sending email to {user.email}: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


# ========== RECEIPT HELPER FUNCTION ==========

def generate_receipt_for_transaction(transaction):
    """Generate a receipt for a transaction from gateway"""
    try:
        if hasattr(transaction, 'receipt') and transaction.receipt:
            print(f"Receipt already exists for transaction {transaction.reference_number}")
            return transaction.receipt
        
        sender = transaction.sender.user if transaction.sender else None
        receiver = transaction.receiver.user if transaction.receiver else None
        
        sender_phone = getattr(transaction, 'sender_phone', None)
        if not sender_phone and sender:
            sender_phone = sender.phone_number
        if not sender_phone:
            sender_phone = 'N/A'
        
        qr_data = f"""
        LEVYPESA RECEIPT
        Ref: {transaction.reference_number}
        Amount: {transaction.amount} TZS
        Date: {transaction.completed_at or transaction.created_at}
        From: {sender.full_name if sender else 'Customer'} ({sender_phone})
        To: {receiver.full_name if receiver else 'Merchant'} ({receiver.phone_number if receiver else 'N/A'})
        Status: SUCCESS
        """.strip()
        
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(qr_data)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        
        buffer = BytesIO()
        img.save(buffer, format="PNG")
        qr_base64 = base64.b64encode(buffer.getvalue()).decode()
        
        receipt = Receipt.objects.create(
            transaction=transaction,
            sender_name=sender.full_name if sender else 'Customer',
            sender_phone=sender_phone,
            sender_email=sender.email if sender and sender.email else None,
            receiver_name=receiver.full_name if receiver else 'Merchant',
            receiver_phone=receiver.phone_number if receiver else 'N/A',
            amount=transaction.amount,
            payment_date=transaction.completed_at or transaction.created_at,
            qr_code_data=qr_base64
        )
        
        print(f"✅ Receipt generated for gateway transaction: {receipt.receipt_number}")
        return receipt
        
    except Exception as e:
        print(f"❌ Error generating receipt: {e}")
        import traceback
        traceback.print_exc()
        return None


# ========== CALLBACK HELPER FUNCTION ==========

def send_callback(url, payload):
    try:
        response = requests.post(url, json=payload, timeout=10)
        print(f"--- CALLBACK LOG ---")
        print(f"Target URL: {url}")
        print(f"Payload: {payload}")
        print(f"Response Code: {response.status_code}")
        print(f"--------------------")
    except Exception as e:
        print(f"--- CALLBACK ERROR ---")
        print(f"Failed to send callback to {url}: {str(e)}")
        print(f"-----------------------")


# ============================================================
# GATEWAY API VIEWS (with CSRF exempt for external systems)
# ============================================================

@method_decorator(csrf_exempt, name='dispatch')
class InitiatePaymentView(APIView):
    def post(self, request):
        api_key = request.headers.get('X-API-KEY')
        try:
            project = MerchantProject.objects.get(api_key=api_key, is_active=True)
        except MerchantProject.DoesNotExist:
            return Response({'error': 'Invalid API Key'}, status=status.HTTP_401_UNAUTHORIZED)

        phone = request.data.get('phone')
        amount = request.data.get('amount')
        merchant_ref = request.data.get('reference')

        try:
            customer = User.objects.get(phone_number=phone)
            customer_wallet = Wallet.objects.get(user=customer)
        except User.DoesNotExist:
            return Response({'error': 'USER_NOT_FOUND'}, status=status.HTTP_404_NOT_FOUND)

        checkout_id = f"CHKT_{uuid.uuid4().hex[:12].upper()}"
        
        Transaction.objects.create(
            transaction_type='STK_PUSH',
            status='PENDING',
            sender=customer_wallet,
            receiver=project.collection_wallet,
            amount=amount,
            checkout_request_id=checkout_id,
            merchant_request_id=merchant_ref,
            sender_phone=phone
        )

        return Response({
            'success': True, 
            'checkout_id': checkout_id, 
            'customer_name': customer.full_name
        })


@method_decorator(csrf_exempt, name='dispatch')
class ConfirmPaymentView(APIView):
    def post(self, request):
        checkout_id = request.data.get('checkout_id')
        pin = request.data.get('pin')

        try:
            with db_transaction.atomic():
                txn = Transaction.objects.select_for_update().get(
                    checkout_request_id=checkout_id, 
                    status='PENDING'
                )
                sender_wallet = txn.sender
                
                if not sender_wallet.user.check_pin(pin):
                    txn.status = 'FAILED'
                    txn.save()
                    return Response({'error': 'Invalid PIN'}, status=status.HTTP_403_FORBIDDEN)

                if sender_wallet.balance < txn.amount:
                    return Response({'error': 'Insufficient balance'}, status=status.HTTP_400_BAD_REQUEST)

                sender_wallet.balance -= txn.amount
                sender_wallet.save()

                receiver_wallet = txn.receiver
                receiver_wallet.balance += txn.amount
                receiver_wallet.save()

                txn.status = 'SUCCESS'
                txn.completed_at = timezone.now()
                txn.save()
                
                receipt = generate_receipt_for_transaction(txn)
                
                email_sent = False
                if sender_wallet.user.email and receipt:
                    email_sent = send_transaction_email(
                        sender_wallet.user, txn, receipt, 'payer'
                    )

                try:
                    project = MerchantProject.objects.get(collection_wallet=receiver_wallet)
                    
                    if project.callback_url:
                        callback_data = {
                            'status': 'SUCCESS',
                            'checkout_id': txn.checkout_request_id,
                            'merchant_reference': txn.merchant_request_id,
                            'amount': float(txn.amount),
                            'customer_phone': sender_wallet.user.phone_number,
                            'timestamp': txn.completed_at.isoformat(),
                            'receipt_number': receipt.receipt_number if receipt else None,
                            'transaction_reference': str(txn.reference_number)
                        }
                        threading.Thread(
                            target=send_callback, 
                            args=(project.callback_url, callback_data)
                        ).start()
                except MerchantProject.DoesNotExist:
                    pass

                response_data = {
                    'success': True, 
                    'message': 'Malipo yamekamilika',
                    'transaction': {
                        'reference_number': str(txn.reference_number),
                        'amount': float(txn.amount),
                        'status': txn.status,
                        'completed_at': txn.completed_at.isoformat()
                    }
                }
                
                if receipt:
                    response_data['receipt'] = {
                        'receipt_number': receipt.receipt_number,
                        'view_url': f'/api/receipts/{receipt.receipt_number}/view/',
                        'download_url': f'/api/receipts/{receipt.receipt_number}/download/'
                    }
                    response_data['email_sent'] = email_sent
                
                return Response(response_data)

        except Transaction.DoesNotExist:
            return Response({'error': 'Transaction not found'}, status=status.HTTP_404_NOT_FOUND)


# ========== MERCHANT MANAGEMENT VIEWS ==========

@method_decorator(csrf_exempt, name='dispatch')
class MerchantRegisterView(APIView):
    def post(self, request):
        name = request.data.get('name')
        phone = request.data.get('phone')
        email = request.data.get('email', '')
        callback_url = request.data.get('callback_url', '')
        
        print(f"\n📝 MERCHANT REGISTRATION REQUEST:")
        print(f"Name: {name}")
        print(f"Phone: {phone}")
        print(f"Email: {email}")
        print(f"Callback URL: {callback_url}")
        
        if not name:
            return Response({'error': 'Business name is required'}, status=status.HTTP_400_BAD_REQUEST)
        if not phone:
            return Response({'error': 'Phone number is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            with db_transaction.atomic():
                if User.objects.filter(phone_number=phone).exists():
                    return Response({'error': f'User with phone {phone} already exists'}, status=status.HTTP_400_BAD_REQUEST)
                
                print(f"✅ Creating user: {name}")
                
                from django.contrib.auth.hashers import make_password
                user = User.objects.create(
                    full_name=name,
                    phone_number=phone,
                    email=email if email else '',
                    pin=make_password('1234')
                )
                
                print(f"✅ User created: {user.id}")
                
                wallet, wallet_created = Wallet.objects.get_or_create(
                    user=user,
                    defaults={'balance': 0, 'status': 'ACTIVE'}
                )
                
                if wallet_created:
                    print(f"✅ Wallet created: {wallet.id}")
                else:
                    print(f"✅ Wallet already existed: {wallet.id}")
                
                project = MerchantProject.objects.create(
                    name=name,
                    owner=user,
                    collection_wallet=wallet,
                    callback_url=callback_url if callback_url else '',
                    is_active=True
                )
                
                print(f"✅ Merchant project created: {project.id}")
                print(f"   Client ID: {project.client_id}")
                print(f"   API Key: {project.api_key[:20]}...")
                
                return Response({
                    'success': True,
                    'message': 'Merchant registered successfully',
                    'client_id': project.client_id,
                    'api_key': project.api_key,
                    'secret_key': project.secret_key,
                    'merchant': {
                        'id': project.id,
                        'name': project.name,
                        'phone': phone,
                        'email': email
                    }
                }, status=status.HTTP_201_CREATED)
                
        except Exception as e:
            print(f"❌ Registration error: {str(e)}")
            import traceback
            traceback.print_exc()
            return Response({'error': f'Registration failed: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class MerchantBalanceView(APIView):
    def get(self, request):
        api_key = request.headers.get('X-API-KEY')
        if not api_key:
            return Response({'error': 'API Key required'}, status=status.HTTP_401_UNAUTHORIZED)
        
        try:
            project = MerchantProject.objects.get(api_key=api_key, is_active=True)
            return Response({
                'success': True,
                'merchant_name': project.name,
                'client_id': project.client_id,
                'balance': float(project.collection_wallet.balance),
                'currency': 'TZS',
                'last_updated': timezone.now().isoformat()
            })
        except MerchantProject.DoesNotExist:
            return Response({'error': 'Invalid API Key'}, status=status.HTTP_401_UNAUTHORIZED)


class MerchantTransactionsView(APIView):
    def get(self, request):
        api_key = request.headers.get('X-API-KEY')
        if not api_key:
            return Response({'error': 'API Key required'}, status=status.HTTP_401_UNAUTHORIZED)
        
        try:
            project = MerchantProject.objects.get(api_key=api_key, is_active=True)
            
            transactions = Transaction.objects.filter(
                receiver=project.collection_wallet,
                status='SUCCESS'
            ).select_related('sender__user', 'receiver__user').order_by('-created_at')[:50]
            
            data = []
            total_amount = 0
            
            for txn in transactions:
                txn_amount = float(txn.amount)
                total_amount += txn_amount
                
                data.append({
                    'reference_number': str(txn.reference_number),
                    'amount': txn_amount,
                    'status': txn.status,
                    'customer_phone': txn.sender.user.phone_number if txn.sender else 'N/A',
                    'customer_name': txn.sender.user.full_name if txn.sender else 'N/A',
                    'created_at': txn.created_at.isoformat(),
                    'completed_at': txn.completed_at.isoformat() if txn.completed_at else None,
                    'receipt_number': txn.receipt.receipt_number if hasattr(txn, 'receipt') else None,
                    'checkout_id': txn.checkout_request_id,
                    'merchant_reference': txn.merchant_request_id
                })
            
            return Response({
                'success': True,
                'merchant_name': project.name,
                'total_transactions': len(data),
                'total_amount': total_amount,
                'currency': 'TZS',
                'transactions': data
            })
            
        except MerchantProject.DoesNotExist:
            return Response({'error': 'Invalid API Key'}, status=status.HTTP_401_UNAUTHORIZED)


class MerchantInfoView(APIView):
    def get(self, request):
        api_key = request.headers.get('X-API-KEY')
        if not api_key:
            return Response({'error': 'API Key required'}, status=status.HTTP_401_UNAUTHORIZED)
        
        try:
            project = MerchantProject.objects.get(api_key=api_key, is_active=True)
            return Response({
                'success': True,
                'merchant': {
                    'name': project.name,
                    'client_id': project.client_id,
                    'callback_url': project.callback_url,
                    'is_active': project.is_active,
                    'created_at': project.created_at.isoformat(),
                    'balance': float(project.collection_wallet.balance)
                }
            })
        except MerchantProject.DoesNotExist:
            return Response({'error': 'Invalid API Key'}, status=status.HTTP_401_UNAUTHORIZED)


class MerchantUpdateCallbackView(APIView):
    def post(self, request):
        api_key = request.headers.get('X-API-KEY')
        callback_url = request.data.get('callback_url')
        
        if not api_key:
            return Response({'error': 'API Key required'}, status=status.HTTP_401_UNAUTHORIZED)
        if not callback_url:
            return Response({'error': 'callback_url is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            project = MerchantProject.objects.get(api_key=api_key, is_active=True)
            project.callback_url = callback_url
            project.save()
            
            return Response({
                'success': True,
                'message': 'Callback URL updated successfully',
                'callback_url': project.callback_url
            })
        except MerchantProject.DoesNotExist:
            return Response({'error': 'Invalid API Key'}, status=status.HTTP_401_UNAUTHORIZED)


# ========== TEST CALLBACK VIEW ==========

@method_decorator(csrf_exempt, name='dispatch')
class TestCallbackView(APIView):
    def post(self, request):
        print("\n" + "="*50)
        print("📞 CALLBACK IMEPOKELEWA!")
        print("="*50)
        print(f"⏰ Muda: {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"📦 Data iliyopokelewa:")
        print(json.dumps(request.data, indent=2))
        print("="*50 + "\n")
        
        return Response({
            'status': 'received',
            'message': 'Callback imepokelewa vizuri',
            'timestamp': timezone.now().isoformat()
        }, status=200)
    
    def get(self, request):
        return Response({
            'name': 'LevyPesa Callback Tester',
            'description': 'Tumia POST kwenye hii URL kupokea callbacks',
            'methods': ['POST'],
            'example_payload': {
                'status': 'SUCCESS',
                'checkout_id': 'CHKT_ABC123',
                'merchant_reference': 'ORDER-001',
                'amount': 1000.0,
                'customer_phone': '0777465359',
                'timestamp': '2024-01-15T10:30:00',
                'receipt_number': 'RCPT_20240115_ABC123',
                'transaction_reference': 'TXN_20240115_123456'
            }
        })


# ============================================================
# ADMIN MANAGEMENT VIEWS
# ============================================================

class AdminMerchantListView(APIView):
    def get(self, request):
        merchants = MerchantProject.objects.all().select_related('owner', 'collection_wallet')
        
        data = []
        for merchant in merchants:
            data.append({
                'id': merchant.id,
                'name': merchant.name,
                'client_id': merchant.client_id,
                'api_key': merchant.api_key,
                'secret_key': merchant.secret_key,
                'callback_url': merchant.callback_url,
                'is_active': merchant.is_active,
                'created_at': merchant.created_at.isoformat(),
                'owner_phone': merchant.owner.phone_number,
                'owner_email': merchant.owner.email,
                'balance': float(merchant.collection_wallet.balance) if merchant.collection_wallet else 0
            })
        
        return Response(data, status=status.HTTP_200_OK)


class AdminMerchantDetailView(APIView):
    def get_merchant(self, merchant_id):
        try:
            return MerchantProject.objects.get(id=merchant_id)
        except MerchantProject.DoesNotExist:
            return None
    
    def get(self, request, merchant_id):
        merchant = self.get_merchant(merchant_id)
        if not merchant:
            return Response({'error': 'Merchant not found'}, status=status.HTTP_404_NOT_FOUND)
        
        data = {
            'id': merchant.id,
            'name': merchant.name,
            'client_id': merchant.client_id,
            'api_key': merchant.api_key,
            'secret_key': merchant.secret_key,
            'callback_url': merchant.callback_url,
            'is_active': merchant.is_active,
            'created_at': merchant.created_at.isoformat(),
            'owner_phone': merchant.owner.phone_number,
            'owner_email': merchant.owner.email,
            'balance': float(merchant.collection_wallet.balance) if merchant.collection_wallet else 0
        }
        return Response(data, status=status.HTTP_200_OK)
    
    def put(self, request, merchant_id):
        merchant = self.get_merchant(merchant_id)
        if not merchant:
            return Response({'error': 'Merchant not found'}, status=status.HTTP_404_NOT_FOUND)
        
        name = request.data.get('name')
        callback_url = request.data.get('callback_url')
        is_active = request.data.get('is_active')
        
        if name:
            merchant.name = name
            merchant.owner.full_name = name
            merchant.owner.save()
        
        if callback_url is not None:
            merchant.callback_url = callback_url
        
        if is_active is not None:
            merchant.is_active = is_active
        
        merchant.save()
        
        return Response({
            'success': True,
            'message': 'Merchant updated successfully',
            'merchant': {
                'id': merchant.id,
                'name': merchant.name,
                'callback_url': merchant.callback_url,
                'is_active': merchant.is_active
            }
        }, status=status.HTTP_200_OK)
    
    def delete(self, request, merchant_id):
        merchant = self.get_merchant(merchant_id)
        if not merchant:
            return Response({'error': 'Merchant not found'}, status=status.HTTP_404_NOT_FOUND)
        
        from wallet.models import Transaction
        has_transactions = Transaction.objects.filter(receiver=merchant.collection_wallet).exists()
        
        if has_transactions:
            return Response({
                'error': 'Cannot delete merchant with existing transactions. Deactivate instead.'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        merchant.delete()
        return Response({'success': True, 'message': 'Merchant deleted successfully'}, status=status.HTTP_200_OK)


class AdminMerchantToggleStatusView(APIView):
    def post(self, request, merchant_id):
        try:
            merchant = MerchantProject.objects.get(id=merchant_id)
            merchant.is_active = not merchant.is_active
            merchant.save()
            
            return Response({
                'success': True,
                'message': f'Merchant {merchant.name} is now {"active" if merchant.is_active else "inactive"}',
                'is_active': merchant.is_active
            }, status=status.HTTP_200_OK)
        except MerchantProject.DoesNotExist:
            return Response({'error': 'Merchant not found'}, status=status.HTTP_404_NOT_FOUND)


class AdminMerchantRegenerateKeysView(APIView):
    def post(self, request, merchant_id):
        try:
            merchant = MerchantProject.objects.get(id=merchant_id)
            
            import secrets
            merchant.client_id = f"LP_CID_{secrets.token_hex(4).upper()}"
            merchant.api_key = f"lp_sk_{secrets.token_urlsafe(32)}"
            merchant.secret_key = secrets.token_urlsafe(64)
            merchant.save()
            
            return Response({
                'success': True,
                'message': 'API keys regenerated successfully',
                'api_key': merchant.api_key,
                'client_id': merchant.client_id,
                'secret_key': merchant.secret_key
            }, status=status.HTTP_200_OK)
        except MerchantProject.DoesNotExist:
            return Response({'error': 'Merchant not found'}, status=status.HTTP_404_NOT_FOUND)


class AdminMerchantTransactionsView(APIView):
    def get(self, request, merchant_id):
        try:
            merchant = MerchantProject.objects.get(id=merchant_id)
        except MerchantProject.DoesNotExist:
            return Response({'error': 'Merchant not found'}, status=status.HTTP_404_NOT_FOUND)
        
        from wallet.models import Transaction
        
        transactions = Transaction.objects.filter(
            receiver=merchant.collection_wallet,
            status='SUCCESS'
        ).select_related('sender__user', 'receiver__user').order_by('-created_at')[:100]
        
        data = []
        for txn in transactions:
            data.append({
                'reference_number': str(txn.reference_number),
                'amount': float(txn.amount),
                'status': txn.status,
                'customer_phone': txn.sender.user.phone_number if txn.sender else 'N/A',
                'customer_name': txn.sender.user.full_name if txn.sender else 'N/A',
                'created_at': txn.created_at.isoformat(),
                'completed_at': txn.completed_at.isoformat() if txn.completed_at else None,
                'receipt_number': txn.receipt.receipt_number if hasattr(txn, 'receipt') else None,
                'checkout_id': txn.checkout_request_id,
                'merchant_reference': txn.merchant_request_id
            })
        
        return Response(data, status=status.HTTP_200_OK)


# ============================================================
# CREDENTIALS GENERATION VIEWS (Simple - Uses Template)
# ============================================================

class MerchantCredentialsPDFView(APIView):
    """Download merchant credentials as PDF"""
    
    def get(self, request, merchant_id):
        try:
            merchant = MerchantProject.objects.get(id=merchant_id)
            balance = merchant.collection_wallet.balance if merchant.collection_wallet else 0
            base_url = "https://api.levypesa.com/v1"
            
            context = {
                'merchant': {
                    'id': merchant.id,
                    'name': merchant.name,
                    'client_id': merchant.client_id,
                    'api_key': merchant.api_key,
                    'secret_key': merchant.secret_key,
                    'callback_url': merchant.callback_url,
                    'is_active': merchant.is_active,
                    'created_at': merchant.created_at,
                    'owner_phone': merchant.owner.phone_number,
                    'owner_email': merchant.owner.email,
                    'balance': float(balance)
                },
                'base_url': base_url,
                'endpoints': [
                    {'method': 'POST', 'path': '/payments/initiate/', 'description': 'Kuanzisha malipo'},
                    {'method': 'POST', 'path': '/payments/confirm/', 'description': 'Kukamilisha malipo'},
                    {'method': 'GET', 'path': '/merchant/balance/', 'description': 'Kuangalia salio'},
                    {'method': 'GET', 'path': '/merchant/transactions/', 'description': 'Historia ya miamala'},
                ],
                'generated_at': timezone.now(),
            }
            
            html_string = render_to_string('gateway/credentials_template.html', context)
            
            from weasyprint import HTML
            pdf_file = HTML(string=html_string).write_pdf()
            response = HttpResponse(pdf_file, content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="levypesa_credentials_{merchant.name}_{merchant.client_id}.pdf"'
            return response
                
        except MerchantProject.DoesNotExist:
            return HttpResponse("Merchant not found", status=404)
        except ImportError:
            return HttpResponse("Please install weasyprint: pip install weasyprint", status=500)
        except Exception as e:
            return HttpResponse(f"Error: {str(e)}", status=500)


class MerchantCredentialsPrintView(APIView):
    """View merchant credentials for printing"""
    
    def get(self, request, merchant_id):
        try:
            merchant = MerchantProject.objects.get(id=merchant_id)
            balance = merchant.collection_wallet.balance if merchant.collection_wallet else 0
            base_url = "https://api.levypesa.com/v1"
            
            context = {
                'merchant': {
                    'id': merchant.id,
                    'name': merchant.name,
                    'client_id': merchant.client_id,
                    'api_key': merchant.api_key,
                    'secret_key': merchant.secret_key,
                    'callback_url': merchant.callback_url,
                    'is_active': merchant.is_active,
                    'created_at': merchant.created_at,
                    'owner_phone': merchant.owner.phone_number,
                    'owner_email': merchant.owner.email,
                    'balance': float(balance)
                },
                'base_url': base_url,
                'endpoints': [
                    {'method': 'POST', 'path': '/payments/initiate/', 'description': 'Kuanzisha malipo'},
                    {'method': 'POST', 'path': '/payments/confirm/', 'description': 'Kukamilisha malipo'},
                    {'method': 'GET', 'path': '/merchant/balance/', 'description': 'Kuangalia salio'},
                    {'method': 'GET', 'path': '/merchant/transactions/', 'description': 'Historia ya miamala'},
                ],
                'generated_at': timezone.now()
            }
            
            html_string = render_to_string('gateway/credentials_template.html', context)
            return HttpResponse(html_string, content_type='text/html')
            
        except MerchantProject.DoesNotExist:
            return HttpResponse("Merchant not found", status=404)