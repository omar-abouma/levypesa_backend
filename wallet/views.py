from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction as db_transaction
from django.db.models import Q
from django.shortcuts import render, get_object_or_404
from django.http import HttpResponse, FileResponse
from django.template.loader import render_to_string
from django.core.mail import EmailMessage
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User as AuthUser
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
import uuid
import qrcode
import base64
from io import BytesIO
from datetime import datetime
import os
import zipfile

from .models import User, Wallet, Transaction, Receipt
from .serializers import (
    DepositSerializer, TransferSerializer, TransactionSerializer,
    BalanceCheckSerializer, STKPushSerializer, STKPushConfirmSerializer,
    UserRegistrationSerializer, ReceiptSerializer, ReceiptListSerializer
)


# ========== ADMIN AUTHENTICATION VIEWS ==========

@method_decorator(csrf_exempt, name='dispatch')
class AdminLoginView(APIView):
    """
    Admin Login for LevyPesa Frontend
    Uses Django's built-in User model (username/password)
    POST /api/admin-login/
    """
    
    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        
        if not username or not password:
            return Response({
                'success': False,
                'error': 'Username and password are required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Authenticate using Django's built-in auth
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            # Check if user has admin/staff permissions
            if user.is_staff or user.is_superuser:
                # Create session
                login(request, user)
                
                return Response({
                    'success': True,
                    'message': 'Login successful',
                    'user': {
                        'id': user.id,
                        'username': user.username,
                        'email': user.email,
                        'first_name': user.first_name,
                        'last_name': user.last_name,
                        'is_staff': user.is_staff,
                        'is_superuser': user.is_superuser
                    }
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'success': False,
                    'error': 'You do not have admin permissions'
                }, status=status.HTTP_403_FORBIDDEN)
        else:
            return Response({
                'success': False,
                'error': 'Invalid username or password'
            }, status=status.HTTP_401_UNAUTHORIZED)


@method_decorator(csrf_exempt, name='dispatch')
class AdminLogoutView(APIView):
    """
    Admin Logout
    POST /api/admin-logout/
    """
    
    def post(self, request):
        logout(request)
        return Response({
            'success': True,
            'message': 'Logged out successfully'
        }, status=status.HTTP_200_OK)


class AdminCheckView(APIView):
    """
    Check if admin is authenticated
    GET /api/admin-check/
    """
    
    def get(self, request):
        if request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser):
            return Response({
                'authenticated': True,
                'user': {
                    'id': request.user.id,
                    'username': request.user.username,
                    'email': request.user.email,
                    'is_staff': request.user.is_staff
                }
            }, status=status.HTTP_200_OK)
        else:
            return Response({
                'authenticated': False
            }, status=status.HTTP_200_OK)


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
        
        # Get sender and receiver details
        sender_name = transaction.sender.user.full_name if transaction.sender else "Cash Deposit"
        sender_phone = transaction.sender.user.phone_number if transaction.sender else "N/A"
        receiver_name = transaction.receiver.user.full_name if transaction.receiver else "Unknown"
        receiver_phone = transaction.receiver.user.phone_number if transaction.receiver else "N/A"
        
        # Get user's new balance
        new_balance = user.wallet.balance
        
        # Customize subject based on role
        if role == 'sender':
            subject = f"📤 You sent {transaction.amount} TZS via LevyPesa"
            greeting = f"You have successfully sent {transaction.amount} TZS"
            icon = "📤"
        elif role == 'receiver':
            subject = f"💰 You received {transaction.amount} TZS via LevyPesa"
            greeting = f"You have received {transaction.amount} TZS"
            icon = "💰"
        elif role == 'depositor':
            subject = f"📥 Deposit of {transaction.amount} TZS successful"
            greeting = f"You have deposited {transaction.amount} TZS"
            icon = "📥"
        elif role == 'payer':
            subject = f"📱 Payment of {transaction.amount} TZS completed"
            greeting = f"You have paid {transaction.amount} TZS"
            icon = "📱"
        else:
            subject = f"LevyPesa Transaction - {transaction.amount} TZS"
            greeting = f"Transaction of {transaction.amount} TZS completed"
            icon = "✓"
        
        # Create HTML email content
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
                .button-secondary {{ background: #2196F3; }}
                .button-secondary:hover {{ background: #1976D2; }}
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
        
        # Create email message
        email_message = EmailMessage(
            subject=subject,
            body=html_message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[user.email],
        )
        email_message.content_subtype = "html"
        
        # Send email
        email_message.send()
        
        print(f"✅ Email sent successfully to {user.email} ({role})")
        return True
        
    except Exception as e:
        print(f"❌ Error sending email to {user.email}: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


class UserRegistrationAPIView(APIView):
    """
    Register a new user
    POST /api/users/register/
    """
    
    def post(self, request):
        serializer = UserRegistrationSerializer(data=request.data)
        
        if serializer.is_valid():
            phone_number = serializer.validated_data['phone_number']
            full_name = serializer.validated_data['full_name']
            email = serializer.validated_data.get('email', '')
            pin = serializer.validated_data['pin']
            initial_balance = serializer.validated_data.get('initial_balance', 0)
            
            if User.objects.filter(phone_number=phone_number).exists():
                return Response(
                    {"error": "User with this phone number already exists"},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            try:
                with db_transaction.atomic():
                    user = User.objects.create(
                        phone_number=phone_number,
                        full_name=full_name,
                        email=email,
                        pin=pin
                    )
                    
                    wallet, created = Wallet.objects.get_or_create(
                        user=user,
                        defaults={'balance': initial_balance}
                    )
                    
                    if not created and initial_balance > 0:
                        wallet.balance = initial_balance
                        wallet.save()
                    
                    if initial_balance > 0:
                        transaction = Transaction.objects.create(
                            sender=None,
                            receiver=wallet,
                            amount=initial_balance,
                            transaction_type='DEPOSIT',
                            status='SUCCESS',
                            completed_at=datetime.now()
                        )
                        
                        receipt = generate_receipt_for_transaction(transaction)
                        
                        # Send email to user
                        if user.email and receipt:
                            send_transaction_email(user, transaction, receipt, 'depositor')
                
                return Response({
                    "message": "User created successfully",
                    "user": {
                        "phone_number": user.phone_number,
                        "full_name": user.full_name,
                        "email": user.email,
                        "balance": float(wallet.balance),
                        "status": wallet.status
                    }
                }, status=status.HTTP_201_CREATED)
                
            except Exception as e:
                return Response(
                    {"error": str(e)},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DepositAPIView(APIView):
    """
    Deposit money to user wallet
    POST /api/deposit/
    """
    
    def post(self, request):
        serializer = DepositSerializer(data=request.data)

        if serializer.is_valid():
            phone_number = serializer.validated_data['phone_number']
            amount = serializer.validated_data['amount']

            try:
                user = User.objects.get(phone_number=phone_number)

                with db_transaction.atomic():
                    wallet = Wallet.objects.select_for_update().get(user=user)

                    wallet.balance += amount
                    wallet.save()

                    transaction = Transaction.objects.create(
                        sender=None,
                        receiver=wallet,
                        amount=amount,
                        transaction_type='DEPOSIT',
                        status='SUCCESS',
                        completed_at=datetime.now()
                    )
                    
                    receipt = generate_receipt_for_transaction(transaction)
                    
                    # Send email to user
                    email_sent = False
                    if user.email and receipt:
                        email_sent = send_transaction_email(user, transaction, receipt, 'depositor')

                return Response({
                    "message": "Deposit successful",
                    "reference_number": transaction.reference_number,
                    "new_balance": wallet.balance,
                    "receipt": {
                        "receipt_number": receipt.receipt_number if receipt else None,
                        "url": f"/api/receipts/{receipt.receipt_number}/view/" if receipt else None
                    },
                    "email_sent": email_sent
                }, status=status.HTTP_200_OK)

            except User.DoesNotExist:
                return Response(
                    {"error": "User not found"},
                    status=status.HTTP_404_NOT_FOUND
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class TransferAPIView(APIView):
    """
    Transfer money between users
    POST /api/transfer/
    """
    
    def post(self, request):
        serializer = TransferSerializer(data=request.data)

        if serializer.is_valid():
            sender_phone = serializer.validated_data['sender_phone']
            receiver_phone = serializer.validated_data['receiver_phone']
            amount = serializer.validated_data['amount']
            pin = serializer.validated_data['pin']

            if sender_phone == receiver_phone:
                return Response(
                    {"error": "Cannot transfer to yourself"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            try:
                with db_transaction.atomic():
                    sender_user = User.objects.get(phone_number=sender_phone)
                    receiver_user = User.objects.get(phone_number=receiver_phone)

                    sender_wallet = Wallet.objects.select_for_update().get(user=sender_user)
                    receiver_wallet = Wallet.objects.select_for_update().get(user=receiver_user)

                    if not sender_user.check_pin(pin):
                        return Response(
                            {"error": "Invalid PIN"},
                            status=status.HTTP_400_BAD_REQUEST
                        )

                    if sender_wallet.balance < amount:
                        return Response(
                            {"error": "Insufficient balance"},
                            status=status.HTTP_400_BAD_REQUEST
                        )

                    sender_wallet.balance -= amount
                    receiver_wallet.balance += amount

                    sender_wallet.save()
                    receiver_wallet.save()

                    transaction = Transaction.objects.create(
                        sender=sender_wallet,
                        receiver=receiver_wallet,
                        amount=amount,
                        transaction_type='TRANSFER',
                        status='SUCCESS',
                        completed_at=datetime.now()
                    )
                    
                    receipt = generate_receipt_for_transaction(transaction)
                    
                    # Send emails to both parties
                    email_sent_sender = False
                    email_sent_receiver = False
                    
                    if sender_user.email and receipt:
                        email_sent_sender = send_transaction_email(sender_user, transaction, receipt, 'sender')
                    
                    if receiver_user.email and receipt:
                        email_sent_receiver = send_transaction_email(receiver_user, transaction, receipt, 'receiver')

                return Response({
                    "message": "Transfer successful",
                    "reference_number": transaction.reference_number,
                    "sender_new_balance": sender_wallet.balance,
                    "receipt": {
                        "receipt_number": receipt.receipt_number if receipt else None,
                        "url": f"/api/receipts/{receipt.receipt_number}/view/" if receipt else None
                    },
                    "email_sent": {
                        "sender": email_sent_sender,
                        "receiver": email_sent_receiver
                    }
                }, status=status.HTTP_200_OK)

            except User.DoesNotExist:
                return Response(
                    {"error": "Sender or Receiver not found"},
                    status=status.HTTP_404_NOT_FOUND
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class BalanceCheckAPIView(APIView):
    """
    Check wallet balance
    GET /api/balance/{phone_number}/
    """
    
    def get(self, request, phone_number):
        try:
            user = User.objects.get(phone_number=phone_number)
            wallet = Wallet.objects.get(user=user)
            
            return Response({
                "phone_number": user.phone_number,
                "full_name": user.full_name,
                "email": user.email,
                "balance": float(wallet.balance),
                "status": wallet.status,
                "account_created": user.created_at,
                "message": "Balance retrieved successfully"
            }, status=status.HTTP_200_OK)
            
        except User.DoesNotExist:
            return Response(
                {"error": f"User with phone {phone_number} not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        except Wallet.DoesNotExist:
            return Response(
                {"error": f"Wallet for user {phone_number} not found"},
                status=status.HTTP_404_NOT_FOUND
            )


class TransactionHistoryAPIView(APIView):
    """
    Get transaction history for a user
    GET /api/history/{phone_number}/
    """
    
    def get(self, request, phone_number):
        try:
            user = User.objects.get(phone_number=phone_number)
            wallet = Wallet.objects.get(user=user)
            
            transactions = Transaction.objects.filter(
                Q(sender=wallet) | Q(receiver=wallet)
            ).select_related(
                'sender__user', 
                'receiver__user'
            ).order_by('-created_at')
            
            serializer = TransactionSerializer(transactions, many=True)
            
            total_sent = 0
            total_received = 0
            successful = 0
            failed = 0
            
            for t in transactions:
                if t.status == 'SUCCESS':
                    if t.sender == wallet:
                        total_sent += float(t.amount)
                    if t.receiver == wallet:
                        total_received += float(t.amount)
                    successful += 1
                elif t.status == 'FAILED':
                    failed += 1
            
            transactions_data = serializer.data
            for i, t in enumerate(transactions_data):
                try:
                    receipt = Receipt.objects.get(transaction__reference_number=t['reference_number'])
                    transactions_data[i]['receipt'] = {
                        'receipt_number': receipt.receipt_number,
                        'url': f"/api/receipts/{receipt.receipt_number}/view/"
                    }
                except Receipt.DoesNotExist:
                    transactions_data[i]['receipt'] = None
            
            return Response({
                'phone_number': phone_number,
                'full_name': user.full_name,
                'email': user.email,
                'wallet_balance': float(wallet.balance),
                'statistics': {
                    'total_transactions': transactions.count(),
                    'total_sent': total_sent,
                    'total_received': total_received,
                    'successful_transactions': successful,
                    'failed_transactions': failed
                },
                'transactions': transactions_data
            }, status=status.HTTP_200_OK)
            
        except User.DoesNotExist:
            return Response(
                {"error": f"User with phone {phone_number} not found"},
                status=status.HTTP_404_NOT_FOUND
            )
        except Wallet.DoesNotExist:
            return Response(
                {"error": f"Wallet for user {phone_number} not found"},
                status=status.HTTP_404_NOT_FOUND
            )


class TransactionDetailAPIView(APIView):
    """
    Get details of a specific transaction
    GET /api/transaction/{reference_number}/
    """
    
    def get(self, request, reference_number):
        try:
            transaction = Transaction.objects.select_related(
                'sender__user', 
                'receiver__user'
            ).get(reference_number=reference_number)
            
            serializer = TransactionSerializer(transaction)
            
            data = serializer.data
            data['sender_wallet_id'] = transaction.sender.id if transaction.sender else None
            data['receiver_wallet_id'] = transaction.receiver.id if transaction.receiver else None
            
            try:
                receipt = Receipt.objects.get(transaction=transaction)
                data['receipt'] = {
                    'receipt_number': receipt.receipt_number,
                    'url': f"/api/receipts/{receipt.receipt_number}/view/",
                    'download_url': f"/api/receipts/{receipt.receipt_number}/download/"
                }
            except Receipt.DoesNotExist:
                data['receipt'] = None
            
            return Response(data, status=status.HTTP_200_OK)
            
        except Transaction.DoesNotExist:
            return Response(
                {"error": f"Transaction {reference_number} not found"},
                status=status.HTTP_404_NOT_FOUND
            )


# ========== STK PUSH VIEWS ==========

class STKPushInitiateAPIView(APIView):
    """
    Step 1: Initiate STK Push - Returns checkout_id
    POST /api/stkpush/
    """
    
    def post(self, request):
        serializer = STKPushSerializer(data=request.data)
        
        if serializer.is_valid():
            sender_phone = serializer.validated_data['sender_phone']
            receiver_phone = serializer.validated_data['receiver_phone']
            amount = serializer.validated_data['amount']
            account_reference = serializer.validated_data.get('account_reference', 'LEVYPESA')
            
            if sender_phone == receiver_phone:
                return Response(
                    {"error": "Cannot transfer to yourself"},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            try:
                sender_user = User.objects.get(phone_number=sender_phone)
                receiver_user = User.objects.get(phone_number=receiver_phone)
                
                sender_wallet = Wallet.objects.get(user=sender_user)
                
                if sender_wallet.balance < amount:
                    return Response(
                        {
                            "error": "Insufficient balance",
                            "current_balance": float(sender_wallet.balance),
                            "required_amount": float(amount)
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                checkout_id = f"ws_CO_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:8].upper()}"
                merchant_id = f"MR_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6].upper()}"
                
                transaction = Transaction.objects.create(
                    transaction_type='STK_PUSH',
                    status='PENDING',
                    sender=sender_wallet,
                    receiver=Wallet.objects.get(user=receiver_user),
                    amount=amount,
                    checkout_request_id=checkout_id,
                    merchant_request_id=merchant_id,
                    response_code='0',
                    response_description='STK Push sent. Please enter PIN to complete transaction.'
                )
                
                print(f"\n📱 STK PUSH INITIATED:")
                print(f"   From: {sender_phone}")
                print(f"   To: {receiver_phone}")
                print(f"   Amount: {amount} TZS")
                print(f"   Checkout ID: {checkout_id}")
                
                return Response({
                    "message": "STK Push initiated successfully",
                    "checkout_request_id": checkout_id,
                    "merchant_request_id": merchant_id,
                    "response_code": "0",
                    "response_description": "Success. Request accepted for processing",
                    "customer_message": "Please enter PIN to complete transaction",
                    "amount": float(amount),
                    "sender_phone": sender_phone,
                    "receiver_phone": receiver_phone,
                    "expires_in": 60
                }, status=status.HTTP_200_OK)
                
            except User.DoesNotExist:
                return Response(
                    {"error": "Sender or Receiver not found"},
                    status=status.HTTP_404_NOT_FOUND
                )
            except Wallet.DoesNotExist:
                return Response(
                    {"error": "Wallet not found"},
                    status=status.HTTP_404_NOT_FOUND
                )
            
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class STKPushConfirmAPIView(APIView):
    """
    Step 2: Confirm STK Push with PIN
    POST /api/stkpush/confirm/
    """
    
    def post(self, request):
        serializer = STKPushConfirmSerializer(data=request.data)
        
        if serializer.is_valid():
            checkout_id = serializer.validated_data['checkout_request_id']
            pin = serializer.validated_data['pin']
            
            try:
                transaction = Transaction.objects.get(
                    checkout_request_id=checkout_id,
                    status='PENDING'
                )
                
                sender_wallet = transaction.sender
                sender_user = sender_wallet.user
                receiver_wallet = transaction.receiver
                receiver_user = receiver_wallet.user
                
                if not sender_user.check_pin(pin):
                    transaction.status = 'FAILED'
                    transaction.response_code = '1032'
                    transaction.response_description = 'Invalid PIN'
                    transaction.completed_at = datetime.now()
                    transaction.save()
                    
                    print(f"\n❌ STK Push Failed: Invalid PIN for {sender_user.phone_number}")
                    
                    return Response(
                        {
                            "error": "Invalid PIN",
                            "checkout_request_id": checkout_id,
                            "response_code": "1032",
                            "response_description": "Invalid PIN"
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                if sender_wallet.balance < transaction.amount:
                    transaction.status = 'FAILED'
                    transaction.response_code = '1031'
                    transaction.response_description = 'Insufficient balance'
                    transaction.completed_at = datetime.now()
                    transaction.save()
                    
                    print(f"\n❌ STK Push Failed: Insufficient balance for {sender_user.phone_number}")
                    
                    return Response(
                        {
                            "error": "Insufficient balance",
                            "checkout_request_id": checkout_id,
                            "current_balance": float(sender_wallet.balance),
                            "required_amount": float(transaction.amount),
                            "response_code": "1031",
                            "response_description": "Insufficient balance"
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                with db_transaction.atomic():
                    sender_wallet.balance -= transaction.amount
                    receiver_wallet.balance += transaction.amount
                    
                    sender_wallet.save()
                    receiver_wallet.save()
                    
                    transaction.status = 'SUCCESS'
                    transaction.response_code = '0'
                    transaction.response_description = 'Transaction completed successfully'
                    transaction.completed_at = datetime.now()
                    transaction.save()
                
                print(f"\n✅ STK Push Successful:")
                print(f"   From: {sender_user.phone_number}")
                print(f"   Amount: {transaction.amount} TZS")
                print(f"   Reference: {transaction.reference_number}")
                
                receipt = generate_receipt_for_transaction(transaction)
                
                # Send emails to both parties
                email_sent_sender = False
                email_sent_receiver = False
                
                if sender_user.email and receipt:
                    email_sent_sender = send_transaction_email(sender_user, transaction, receipt, 'payer')
                
                if receiver_user.email and receipt:
                    email_sent_receiver = send_transaction_email(receiver_user, transaction, receipt, 'receiver')
                
                return Response({
                    "message": "Transaction completed successfully",
                    "checkout_request_id": checkout_id,
                    "reference_number": transaction.reference_number,
                    "amount": float(transaction.amount),
                    "sender_phone": sender_user.phone_number,
                    "receiver_phone": receiver_wallet.user.phone_number,
                    "new_balance": float(sender_wallet.balance),
                    "response_code": "0",
                    "response_description": "Success. Transaction completed",
                    "receipt": {
                        "receipt_number": receipt.receipt_number if receipt else None,
                        "view_url": f"/api/receipts/{receipt.receipt_number}/view/" if receipt else None,
                        "download_url": f"/api/receipts/{receipt.receipt_number}/download/" if receipt else None
                    },
                    "email_sent": {
                        "sender": email_sent_sender,
                        "receiver": email_sent_receiver
                    }
                }, status=status.HTTP_200_OK)
                
            except Transaction.DoesNotExist:
                return Response(
                    {
                        "error": "Transaction not found",
                        "message": f"No pending transaction with checkout_id: {checkout_id}"
                    },
                    status=status.HTTP_404_NOT_FOUND
                )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class STKPushStatusAPIView(APIView):
    """
    Check STK Push transaction status
    GET /api/stkpush/status/{checkout_id}/
    """
    
    def get(self, request, checkout_id):
        try:
            transaction = Transaction.objects.get(checkout_request_id=checkout_id)
            
            status_messages = {
                'PENDING': 'Transaction pending. Waiting for PIN entry.',
                'SUCCESS': 'Transaction completed successfully',
                'FAILED': 'Transaction failed',
                'CANCELLED': 'Transaction cancelled by user'
            }
            
            response_data = {
                "checkout_request_id": checkout_id,
                "status": transaction.status,
                "message": status_messages.get(transaction.status, 'Unknown status'),
                "amount": float(transaction.amount) if transaction.amount else None,
                "reference_number": transaction.reference_number,
                "sender_phone": transaction.sender.user.phone_number if transaction.sender else None,
                "receiver_phone": transaction.receiver.user.phone_number if transaction.receiver else None,
                "response_code": transaction.response_code,
                "response_description": transaction.response_description,
                "created_at": transaction.created_at,
                "completed_at": transaction.completed_at
            }
            
            if transaction.status == 'SUCCESS':
                try:
                    receipt = Receipt.objects.get(transaction=transaction)
                    response_data["receipt"] = {
                        "receipt_number": receipt.receipt_number,
                        "view_url": f"/api/receipts/{receipt.receipt_number}/view/"
                    }
                except Receipt.DoesNotExist:
                    pass
            
            return Response(response_data, status=status.HTTP_200_OK)
            
        except Transaction.DoesNotExist:
            return Response(
                {
                    "error": "Transaction not found",
                    "checkout_request_id": checkout_id
                },
                status=status.HTTP_404_NOT_FOUND
            )


class STKPushCancelAPIView(APIView):
    """
    Cancel pending STK Push transaction
    POST /api/stkpush/cancel/{checkout_id}/
    """
    
    def post(self, request, checkout_id):
        try:
            transaction = Transaction.objects.get(
                checkout_request_id=checkout_id,
                status='PENDING'
            )
            
            transaction.status = 'CANCELLED'
            transaction.response_code = '1037'
            transaction.response_description = 'Transaction cancelled by user'
            transaction.completed_at = datetime.now()
            transaction.save()
            
            print(f"\n❌ STK Push Cancelled: {checkout_id}")
            
            return Response({
                "message": "Transaction cancelled successfully",
                "checkout_request_id": checkout_id,
                "status": "CANCELLED"
            }, status=status.HTTP_200_OK)
            
        except Transaction.DoesNotExist:
            return Response(
                {
                    "error": "Pending transaction not found",
                    "checkout_request_id": checkout_id
                },
                status=status.HTTP_404_NOT_FOUND
            )


class ListUsersAPIView(APIView):
    """
    Get all users
    GET /api/users/
    """
    
    def get(self, request):
        users = User.objects.all().select_related('wallet')
        user_list = []
        
        for user in users:
            try:
                wallet = Wallet.objects.get(user=user)
                user_list.append({
                    'phone_number': user.phone_number,
                    'full_name': user.full_name,
                    'email': user.email,
                    'balance': float(wallet.balance),
                    'status': wallet.status,
                    'created_at': user.created_at
                })
            except Wallet.DoesNotExist:
                pass
        
        return Response(user_list, status=status.HTTP_200_OK)


# ========== RECEIPT HELPER FUNCTIONS ==========

def generate_receipt_for_transaction(transaction):
    """Generate a receipt for a transaction"""
    try:
        if hasattr(transaction, 'receipt') and transaction.receipt:
            return transaction.receipt
        
        sender = transaction.sender.user if transaction.sender else None
        receiver = transaction.receiver.user if transaction.receiver else None
        
        qr_data = f"""
        LEVYPESA RECEIPT
        Ref: {transaction.reference_number}
        Amount: {transaction.amount} TZS
        Date: {transaction.completed_at or transaction.created_at}
        From: {sender.full_name if sender else 'Cash Deposit'}
        To: {receiver.full_name if receiver else 'Unknown'}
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
            sender_name=sender.full_name if sender else 'Cash Deposit',
            sender_phone=sender.phone_number if sender else 'N/A',
            sender_email=sender.email if sender and sender.email else None,
            receiver_name=receiver.full_name if receiver else 'Unknown',
            receiver_phone=receiver.phone_number if receiver else 'N/A',
            amount=transaction.amount,
            payment_date=transaction.completed_at or transaction.created_at,
            qr_code_data=qr_base64
        )
        
        print(f"✅ Receipt generated: {receipt.receipt_number}")
        return receipt
        
    except Exception as e:
        print(f"❌ Error generating receipt: {e}")
        import traceback
        traceback.print_exc()
        return None


# ========== RECEIPT VIEWS ==========

class ReceiptDetailView(APIView):
    """
    Get receipt details by receipt number
    GET /api/receipts/<receipt_number>/
    """
    
    def get(self, request, receipt_number):
        try:
            receipt = Receipt.objects.get(receipt_number=receipt_number)
            serializer = ReceiptSerializer(receipt)
            
            data = serializer.data
            data['view_url'] = f"/api/receipts/{receipt_number}/view/"
            data['download_url'] = f"/api/receipts/{receipt_number}/download/"
            data['qr_url'] = f"/api/receipts/{receipt_number}/qrcode/"
            
            return Response({
                'success': True,
                'data': data
            }, status=status.HTTP_200_OK)
            
        except Receipt.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Receipt not found',
                'code': 'RECEIPT_NOT_FOUND'
            }, status=status.HTTP_404_NOT_FOUND)


class ReceiptByTransactionView(APIView):
    """
    Get receipt by transaction reference
    GET /api/receipts/transaction/<str:reference_number>/
    """
    
    def get(self, request, reference_number):
        try:
            try:
                transaction = Transaction.objects.get(reference_number=reference_number)
            except Transaction.DoesNotExist:
                return Response({
                    'success': False,
                    'error': 'Transaction not found',
                    'code': 'TRANSACTION_NOT_FOUND'
                }, status=status.HTTP_404_NOT_FOUND)
            
            try:
                receipt = Receipt.objects.get(transaction=transaction)
                serializer = ReceiptSerializer(receipt)
                
                data = serializer.data
                data['view_url'] = f"/api/receipts/{receipt.receipt_number}/view/"
                data['download_url'] = f"/api/receipts/{receipt.receipt_number}/download/"
                
                return Response({
                    'success': True,
                    'data': data
                }, status=status.HTTP_200_OK)
                
            except Receipt.DoesNotExist:
                return Response({
                    'success': False,
                    'error': 'Receipt not found for this transaction',
                    'code': 'RECEIPT_NOT_FOUND'
                }, status=status.HTTP_404_NOT_FOUND)
                
        except Exception as e:
            return Response({
                'success': False,
                'error': str(e),
                'code': 'SERVER_ERROR'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ReceiptListByPhoneView(APIView):
    """
    Get all receipts for a user by phone number
    GET /api/receipts/user/<str:phone_number>/
    """
    
    def get(self, request, phone_number):
        print(f"\n🔍 ===== RECEIPT LIST BY PHONE =====")
        print(f"Phone: {phone_number}")
        
        try:
            try:
                user = User.objects.get(phone_number=phone_number)
                print(f"✅ User found: {user.full_name}")
            except User.DoesNotExist:
                return Response({
                    'success': False,
                    'error': 'User not found',
                    'code': 'USER_NOT_FOUND'
                }, status=status.HTTP_404_NOT_FOUND)
            
            receipts = Receipt.objects.filter(
                sender_phone=phone_number
            ).order_by('-payment_date')
            
            print(f"📊 Found {receipts.count()} receipts")
            
            serializer = ReceiptListSerializer(receipts, many=True)
            
            data = []
            for item in serializer.data:
                receipt_data = dict(item)
                receipt_data['view_url'] = f"/api/receipts/{item['receipt_number']}/view/"
                receipt_data['download_url'] = f"/api/receipts/{item['receipt_number']}/download/"
                data.append(receipt_data)
            
            return Response({
                'success': True,
                'count': receipts.count(),
                'data': data
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            print(f"❌ Error in ReceiptListByPhoneView: {str(e)}")
            import traceback
            traceback.print_exc()
            return Response({
                'success': False,
                'error': str(e),
                'code': 'SERVER_ERROR'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ReceiptQRCodeView(APIView):
    """
    Get QR code for receipt
    GET /api/receipts/<receipt_number>/qrcode/
    """
    
    def get(self, request, receipt_number):
        try:
            receipt = Receipt.objects.get(receipt_number=receipt_number)
            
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
            buffer.seek(0)
            
            return HttpResponse(buffer, content_type='image/png')
            
        except Receipt.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Receipt not found',
                'code': 'RECEIPT_NOT_FOUND'
            }, status=status.HTTP_404_NOT_FOUND)


class ReceiptGenerateView(APIView):
    """
    Generate a receipt for a transaction
    POST /api/receipts/generate/
    """
    
    def post(self, request):
        transaction_ref = request.data.get('transaction_reference')
        
        if not transaction_ref:
            return Response({
                'success': False,
                'error': 'Transaction reference is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            transaction = Transaction.objects.get(reference_number=transaction_ref)
            receipt = generate_receipt_for_transaction(transaction)
            
            if receipt:
                serializer = ReceiptSerializer(receipt)
                return Response({
                    'success': True,
                    'message': 'Receipt generated successfully',
                    'data': serializer.data
                }, status=status.HTTP_201_CREATED)
            else:
                return Response({
                    'success': False,
                    'error': 'Failed to generate receipt'
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                
        except Transaction.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Transaction not found'
            }, status=status.HTTP_404_NOT_FOUND)


class ReceiptEmailStatusView(APIView):
    """
    Update email sent status for a receipt
    POST /api/receipts/<receipt_number>/email-status/
    """
    
    def post(self, request, receipt_number):
        try:
            receipt = Receipt.objects.get(receipt_number=receipt_number)
            
            email_sent = request.data.get('email_sent', True)
            receipt.email_sent = email_sent
            receipt.email_sent_at = datetime.now() if email_sent else None
            receipt.save()
            
            return Response({
                'success': True,
                'message': 'Email status updated',
                'email_sent': receipt.email_sent,
                'email_sent_at': receipt.email_sent_at
            }, status=status.HTTP_200_OK)
            
        except Receipt.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Receipt not found',
                'code': 'RECEIPT_NOT_FOUND'
            }, status=status.HTTP_404_NOT_FOUND)


class ReceiptViewHTMLView(APIView):
    """
    View receipt in HTML format
    GET /api/receipts/<receipt_number>/view/
    """
    
    def get(self, request, receipt_number):
        print(f"\n🔍 ===== VIEW RECEIPT =====")
        print(f"Receipt number: {receipt_number}")
        
        try:
            receipt = Receipt.objects.get(receipt_number=receipt_number)
            print(f"✅ Receipt found: {receipt.receipt_number}")
            
            transaction = receipt.transaction
            print(f"✅ Transaction found: {transaction.reference_number}")
            
            context = {
                'receipt': receipt,
                'transaction': transaction,
            }
            
            print(f"📤 Rendering template: receipts/receipt_view.html")
            return render(request, 'receipts/receipt_view.html', context)
            
        except Receipt.DoesNotExist:
            print(f"❌ Receipt not found: {receipt_number}")
            return HttpResponse(f"Receipt {receipt_number} not found", status=404)
        except Exception as e:
            print(f"❌ Error rendering receipt: {str(e)}")
            import traceback
            traceback.print_exc()
            
            html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <title>LevyPesa Receipt</title>
                <style>
                    body {{ font-family: Arial; padding: 20px; }}
                    .receipt {{ max-width: 600px; margin: 0 auto; border: 1px solid #ddd; padding: 20px; }}
                    .header {{ text-align: center; color: #4CAF50; }}
                    .details {{ margin: 20px 0; }}
                    .row {{ display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid #eee; }}
                    .label {{ font-weight: bold; }}
                    .amount {{ color: #4CAF50; font-size: 24px; text-align: center; margin: 20px 0; }}
                </style>
            </head>
            <body>
                <div class="receipt">
                    <div class="header">
                        <h1>LEVYPESA</h1>
                        <h3>Payment Receipt</h3>
                    </div>
                    <div class="amount">
                        {receipt.amount} TZS
                    </div>
                    <div class="details">
                        <div class="row"><span class="label">Receipt Number:</span> <span>{receipt.receipt_number}</span></div>
                        <div class="row"><span class="label">Transaction Ref:</span> <span>{transaction.reference_number}</span></div>
                        <div class="row"><span class="label">Date:</span> <span>{receipt.payment_date}</span></div>
                        <div class="row"><span class="label">From:</span> <span>{receipt.sender_name} ({receipt.sender_phone})</span></div>
                        <div class="row"><span class="label">To:</span> <span>{receipt.receiver_name} ({receipt.receiver_phone})</span></div>
                    </div>
                    <div style="text-align: center; margin-top: 20px;">
                        <button onclick="window.print()">Print Receipt</button>
                        <button onclick="window.close()">Close</button>
                    </div>
                </div>
            </body>
            </html>
            """
            return HttpResponse(html)


class ReceiptDownloadView(APIView):
    """
    Download receipt as PDF
    GET /api/receipts/<receipt_number>/download/
    """
    
    def get(self, request, receipt_number):
        try:
            receipt = Receipt.objects.get(receipt_number=receipt_number)
            transaction = receipt.transaction
            
            context = {
                'receipt': receipt,
                'transaction': transaction,
                'site_url': request.build_absolute_uri('/')[:-1],
                'download_view': True
            }
            
            html = render_to_string('receipts/receipt_view.html', context)
            
            response = HttpResponse(html, content_type='text/html')
            response['Content-Disposition'] = f'attachment; filename="receipt_{receipt.receipt_number}.html"'
            
            return response
            
        except Receipt.DoesNotExist:
            return HttpResponse("Receipt not found", status=404)


class ReceiptPrintView(APIView):
    """
    Print receipt
    GET /api/receipts/<receipt_number>/print/
    """
    
    def get(self, request, receipt_number):
        try:
            receipt = Receipt.objects.get(receipt_number=receipt_number)
            transaction = receipt.transaction
            
            context = {
                'receipt': receipt,
                'transaction': transaction,
                'site_url': request.build_absolute_uri('/')[:-1],
                'print_view': True
            }
            
            return render(request, 'receipts/receipt_view.html', context)
            
        except Receipt.DoesNotExist:
            return HttpResponse("Receipt not found", status=404)


class ReceiptEmailView(APIView):
    """
    Send receipt via email (manual trigger)
    POST /api/receipts/<receipt_number>/email/
    """
    
    def post(self, request, receipt_number):
        print(f"\n📧 ===== MANUAL RECEIPT EMAIL =====")
        print(f"Receipt number: {receipt_number}")
        
        try:
            receipt = Receipt.objects.get(receipt_number=receipt_number)
            print(f"✅ Receipt found: {receipt.receipt_number}")
            
            if not receipt.sender_email:
                print(f"❌ No email address for this receipt")
                return Response({
                    'success': False,
                    'error': 'No email address available for this receipt',
                    'code': 'NO_EMAIL'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            print(f"📧 Sending to: {receipt.sender_email}")
            
            # Get the user from receipt
            try:
                user = User.objects.get(phone_number=receipt.sender_phone)
            except User.DoesNotExist:
                user = None
            
            if user:
                success = send_transaction_email(user, receipt.transaction, receipt, 'receipt')
            else:
                success = send_transaction_email(
                    email=receipt.sender_email,
                    name=receipt.sender_name,
                    transaction=receipt.transaction,
                    receipt=receipt,
                    transaction_type='RECEIPT'
                )
            
            if success:
                return Response({
                    'success': True,
                    'message': f'Receipt sent to {receipt.sender_email}'
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'success': False,
                    'error': 'Failed to send email'
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                
        except Receipt.DoesNotExist:
            print(f"❌ Receipt not found: {receipt_number}")
            return Response({
                'success': False,
                'error': 'Receipt not found'
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            print(f"❌ Error: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ReceiptBulkDownloadView(APIView):
    """
    Download multiple receipts as ZIP
    POST /api/receipts/bulk-download/
    """
    
    def post(self, request):
        receipt_numbers = request.data.get('receipt_numbers', [])
        
        if not receipt_numbers:
            return Response({
                'success': False,
                'error': 'No receipt numbers provided'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            zip_buffer = BytesIO()
            with zipfile.ZipFile(zip_buffer, 'w') as zip_file:
                for receipt_number in receipt_numbers:
                    try:
                        receipt = Receipt.objects.get(receipt_number=receipt_number)
                        transaction = receipt.transaction
                        
                        context = {
                            'receipt': receipt,
                            'transaction': transaction,
                            'bulk_download': True
                        }
                        
                        html_content = render_to_string('receipts/receipt_view.html', context)
                        zip_file.writestr(f'receipt_{receipt.receipt_number}.html', html_content)
                        
                    except Receipt.DoesNotExist:
                        continue
            
            zip_buffer.seek(0)
            
            response = HttpResponse(zip_buffer, content_type='application/zip')
            response['Content-Disposition'] = 'attachment; filename="receipts.zip"'
            
            return response
            
        except Exception as e:
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)