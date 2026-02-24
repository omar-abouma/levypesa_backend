from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction as db_transaction
from datetime import datetime
import uuid

from wallet.models import User, Wallet, Transaction
from .services import MicroLevyService, NotificationService

# Initialize services
microlevy = MicroLevyService()
notifier = NotificationService()


class GatewayPaymentInitiateView(APIView):
    """
    Step 1: MicroLevy initiates payment
    POST /api/gateway/pay
    Body: {
        "trader_id": "TR-12345",
        "amount": 5000,
        "phone": "0772117784",
        "description": "Levy Payment"
    }
    """
    
    def post(self, request):
        # Get data from MicroLevy
        data = request.data
        trader_id = data.get('trader_id')
        amount = data.get('amount')
        phone = data.get('phone')
        description = data.get('description', 'Levy Payment')
        
        print(f"\n📥 Gateway: Payment request from MicroLevy")
        print(f"   Trader ID: {trader_id}")
        print(f"   Amount: {amount} TZS")
        print(f"   Phone: {phone}")
        
        # STEP 1: Validate trader with MicroLevy (optional, can be skipped in test mode)
        trader_info = microlevy.validate_trader(trader_id)
        if not trader_info and not microlevy.test_mode:
            return Response({
                'success': False,
                'error': 'Invalid trader',
                'code': 'TRADER_NOT_FOUND'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # STEP 2: Check if phone number exists in LevyPesa
        try:
            # Try to find user by phone number
            sender = User.objects.get(phone_number=phone)
            sender_wallet = Wallet.objects.get(user=sender)
            print(f"✅ User found: {sender.full_name}")
            print(f"💰 Current balance: {sender_wallet.balance}")
            
        except User.DoesNotExist:
            # User doesn't exist in LevyPesa
            print(f"❌ User with phone {phone} not found in LevyPesa")
            return Response({
                'success': False,
                'error': 'Phone number not registered with LevyPesa',
                'code': 'USER_NOT_FOUND',
                'message': 'Please register for mobile money services first'
            }, status=status.HTTP_404_NOT_FOUND)
            
        except Wallet.DoesNotExist:
            # User exists but no wallet (shouldn't happen)
            print(f"❌ Wallet not found for user {phone}")
            return Response({
                'success': False,
                'error': 'Wallet not configured',
                'code': 'WALLET_NOT_FOUND'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        # STEP 3: Check if user has sufficient balance
        if sender_wallet.balance < amount:
            print(f"❌ Insufficient balance: {sender_wallet.balance} < {amount}")
            return Response({
                'success': False,
                'error': 'Insufficient balance',
                'current_balance': float(sender_wallet.balance),
                'required': float(amount),
                'code': 'INSUFFICIENT_BALANCE'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # STEP 4: Get Levy collection account (receiver) - Updated to 0777465359
        try:
            receiver = User.objects.get(phone_number='0777465359')  # Levy collection account
            receiver_wallet = Wallet.objects.get(user=receiver)
            print(f"✅ Levy collection account found: {receiver.full_name}")
        except User.DoesNotExist:
            # Create levy collection account if it doesn't exist
            print(f"⚠️ Levy collection account not found, creating...")
            receiver = User.objects.create(
                phone_number='0777465359',
                full_name='Levy Collection Account',
                pin='0000'
            )
            receiver_wallet = Wallet.objects.create(user=receiver, balance=0)
            print(f"✅ Created levy collection account: 0777465359")
        except Wallet.DoesNotExist:
            # Create wallet if it doesn't exist
            receiver_wallet = Wallet.objects.create(user=receiver, balance=0)
            print(f"✅ Created wallet for levy collection account")
        
        # STEP 5: Generate unique checkout ID
        checkout_id = f"LEVY_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6].upper()}"
        
        # STEP 6: Create PENDING transaction (PIN not yet verified)
        transaction = Transaction.objects.create(
            transaction_type='STK_PUSH',
            status='PENDING',
            sender=sender_wallet,
            receiver=receiver_wallet,
            amount=amount,
            checkout_request_id=checkout_id,
            merchant_request_id=f"MR_{uuid.uuid4().hex[:8].upper()}",
            response_code='0',
            response_description='Waiting for PIN verification'
        )
        
        print(f"✅ Pending transaction created: {checkout_id}")
        
        # STEP 7: Notify MicroLevy about pending payment (optional)
        microlevy.notify_payment_pending(trader_id, checkout_id, amount)
        
        # STEP 8: Return checkout ID to MicroLevy
        return Response({
            'success': True,
            'message': 'Payment initiated. Please enter PIN to complete.',
            'data': {
                'checkout_id': checkout_id,
                'amount': float(amount),
                'phone': phone,
                'trader_id': trader_id,
                'requires_pin': True,
                'expires_in': 60,  # seconds
                'timestamp': datetime.now().isoformat()
            }
        }, status=status.HTTP_200_OK)


class GatewayPaymentConfirmView(APIView):
    """
    Step 2: MicroLevy sends PIN for confirmation
    POST /api/gateway/pay/confirm
    Body: {
        "checkout_id": "LEVY_20260220_ABC123",
        "pin": "1234",
        "trader_id": "TR-12345"
    }
    """
    
    def post(self, request):
        checkout_id = request.data.get('checkout_id')
        pin = request.data.get('pin')
        trader_id = request.data.get('trader_id')
        
        print(f"\n🔐 Gateway: PIN confirmation received")
        print(f"   Checkout ID: {checkout_id}")
        print(f"   Trader ID: {trader_id}")
        
        if not checkout_id or not pin:
            return Response({
                'success': False,
                'error': 'Missing checkout_id or pin',
                'code': 'MISSING_FIELDS'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            # Find the pending transaction
            transaction = Transaction.objects.get(
                checkout_request_id=checkout_id,
                status='PENDING'
            )
            
            sender_wallet = transaction.sender
            sender_user = sender_wallet.user
            receiver_wallet = transaction.receiver
            
            print(f"   User: {sender_user.full_name} ({sender_user.phone_number})")
            print(f"   Amount: {transaction.amount}")
            
            # STEP 1: Verify PIN
            if not sender_user.check_pin(pin):
                # Wrong PIN - mark transaction as failed
                transaction.status = 'FAILED'
                transaction.response_code = '1032'
                transaction.response_description = 'Invalid PIN'
                transaction.completed_at = datetime.now()
                transaction.save()
                
                print(f"❌ Invalid PIN for user {sender_user.phone_number}")
                
                return Response({
                    'success': False,
                    'error': 'Invalid PIN',
                    'code': 'INVALID_PIN',
                    'message': 'The PIN you entered is incorrect'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            print(f"✅ PIN verified successfully")
            
            # STEP 2: Double-check balance (in case it changed)
            if sender_wallet.balance < transaction.amount:
                transaction.status = 'FAILED'
                transaction.response_code = '1031'
                transaction.response_description = 'Insufficient balance'
                transaction.completed_at = datetime.now()
                transaction.save()
                
                print(f"❌ Insufficient balance: {sender_wallet.balance} < {transaction.amount}")
                
                return Response({
                    'success': False,
                    'error': 'Insufficient balance',
                    'current_balance': float(sender_wallet.balance),
                    'required': float(transaction.amount),
                    'code': 'INSUFFICIENT_BALANCE'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # STEP 3: Process payment (atomic transaction)
            with db_transaction.atomic():
                # Deduct from sender
                sender_wallet.balance -= transaction.amount
                sender_wallet.save()
                
                # Add to receiver (levy collection)
                receiver_wallet.balance += transaction.amount
                receiver_wallet.save()
                
                # Update transaction status
                transaction.status = 'SUCCESS'
                transaction.response_code = '0'
                transaction.response_description = 'Payment completed successfully'
                transaction.completed_at = datetime.now()
                transaction.save()
            
            print(f"✅ Payment processed successfully")
            print(f"   New balance for {sender_user.phone_number}: {sender_wallet.balance}")
            print(f"   New balance for {receiver_wallet.user.phone_number}: {receiver_wallet.balance}")
            
            # STEP 4: Notify MicroLevy about success (optional)
            microlevy.notify_payment_success(
                trader_id,
                checkout_id,
                str(transaction.reference_number),
                float(transaction.amount)
            )
            
            # STEP 5: Request receipt generation (optional)
            receipt = microlevy.request_receipt_generation(
                trader_id,
                str(transaction.reference_number),
                float(transaction.amount)
            )
            
            # STEP 6: Send notification to trader
            notifier.send_payment_notification(
                sender_user.phone_number,
                f"Payment of {transaction.amount} TZS completed successfully",
                float(transaction.amount),
                str(transaction.reference_number)
            )
            
            # STEP 7: Return success response to MicroLevy
            return Response({
                'success': True,
                'message': 'Payment completed successfully',
                'data': {
                    'reference_number': transaction.reference_number,
                    'amount': float(transaction.amount),
                    'sender_phone': sender_user.phone_number,
                    'receiver_phone': receiver_wallet.user.phone_number,
                    'new_balance': float(sender_wallet.balance),
                    'trader_id': trader_id,
                    'timestamp': transaction.completed_at,
                    'receipt': receipt or {
                        'number': f"RCP-{str(transaction.reference_number)[:8].upper()}",
                        'date': transaction.completed_at.strftime('%Y-%m-%d %H:%M:%S'),
                        'amount': float(transaction.amount)
                    }
                }
            }, status=status.HTTP_200_OK)
            
        except Transaction.DoesNotExist:
            print(f"❌ Transaction not found: {checkout_id}")
            return Response({
                'success': False,
                'error': 'Transaction not found',
                'code': 'TRANSACTION_NOT_FOUND',
                'message': 'No pending transaction found with this checkout ID'
            }, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            print(f"❌ Unexpected error: {str(e)}")
            return Response({
                'success': False,
                'error': 'Internal server error',
                'code': 'SERVER_ERROR',
                'message': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class GatewayPaymentStatusView(APIView):
    """
    Step 3: Check payment status
    GET /api/gateway/pay/status/<checkout_id>/
    """
    
    def get(self, request, checkout_id):
        try:
            transaction = Transaction.objects.get(checkout_request_id=checkout_id)
            
            status_info = {
                'PENDING': {
                    'message': 'Waiting for PIN entry',
                    'next_step': 'Enter PIN to complete payment'
                },
                'SUCCESS': {
                    'message': 'Payment completed successfully',
                    'next_step': 'Payment complete'
                },
                'FAILED': {
                    'message': 'Payment failed',
                    'next_step': 'Please try again'
                },
                'CANCELLED': {
                    'message': 'Payment cancelled',
                    'next_step': 'Initiate new payment'
                }
            }
            
            status_data = status_info.get(transaction.status, {
                'message': 'Unknown status',
                'next_step': 'Contact support'
            })
            
            return Response({
                'success': True,
                'checkout_id': checkout_id,
                'status': transaction.status,
                'message': status_data['message'],
                'next_step': status_data['next_step'],
                'data': {
                    'amount': float(transaction.amount) if transaction.amount else None,
                    'reference': transaction.reference_number,
                    'sender_phone': transaction.sender.user.phone_number if transaction.sender else None,
                    'receiver_phone': transaction.receiver.user.phone_number if transaction.receiver else None,
                    'created_at': transaction.created_at,
                    'completed_at': transaction.completed_at
                }
            }, status=status.HTTP_200_OK)
            
        except Transaction.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Transaction not found',
                'code': 'NOT_FOUND',
                'checkout_id': checkout_id
            }, status=status.HTTP_404_NOT_FOUND)


class GatewayWebhookMicroLevyView(APIView):
    """
    Webhook for MicroLevy to send updates
    POST /api/gateway/webhook/microlevy
    """
    
    def post(self, request):
        event_type = request.data.get('event')
        data = request.data.get('data', {})
        
        print(f"\n📡 Webhook received from MicroLevy:")
        print(f"   Event: {event_type}")
        print(f"   Data: {data}")
        
        # Handle different event types
        if event_type == 'trader.updated':
            # Update trader info in LevyPesa if needed
            phone = data.get('phone')
            name = data.get('name')
            if phone:
                try:
                    user = User.objects.get(phone_number=phone)
                    user.full_name = name
                    user.save()
                    print(f"✅ Trader {phone} updated in LevyPesa")
                except User.DoesNotExist:
                    print(f"ℹ️ Trader {phone} not found in LevyPesa - ignoring")
                    
        elif event_type == 'levy.calculated':
            # Store levy calculation if needed
            print(f"📊 Levy calculation received: {data}")
            
        elif event_type == 'receipt.generated':
            # Receipt is ready
            print(f"🧾 Receipt generated in MicroLevy: {data}")
        
        return Response({
            'received': True,
            'event': event_type,
            'timestamp': datetime.now().isoformat()
        })


class GatewayInfoView(APIView):
    """
    Gateway information endpoint
    GET /api/gateway/info
    """
    
    def get(self, request):
        # Get counts for stats
        user_count = User.objects.count()
        transaction_count = Transaction.objects.count()
        
        return Response({
            'name': 'LevyPesa Payment Gateway',
            'version': '1.0.0',
            'description': 'Mobile Money Payment Gateway for MicroLevy System',
            'status': 'operational',
            'collection_account': '0777465359',
            'statistics': {
                'total_users': user_count,
                'total_transactions': transaction_count,
                'pending_transactions': Transaction.objects.filter(status='PENDING').count()
            },
            'endpoints': {
                'initiate_payment': {
                    'url': '/api/gateway/pay',
                    'method': 'POST',
                    'description': 'Start a new payment'
                },
                'confirm_payment': {
                    'url': '/api/gateway/pay/confirm',
                    'method': 'POST',
                    'description': 'Confirm payment with PIN'
                },
                'check_status': {
                    'url': '/api/gateway/pay/status/<checkout_id>/',
                    'method': 'GET',
                    'description': 'Get payment status'
                },
                'webhook': {
                    'url': '/api/gateway/webhook/microlevy',
                    'method': 'POST',
                    'description': 'Receive updates from MicroLevy'
                },
                'info': {
                    'url': '/api/gateway/info',
                    'method': 'GET',
                    'description': 'Gateway information'
                }
            },
            'services': {
                'wallet': 'Active',
                'stk_push': 'Active',
                'notifications': 'Active',
                'microlevy_integration': 'Connected' if not microlevy.test_mode else 'Test Mode'
            },
            'timestamp': datetime.now().isoformat()
        })