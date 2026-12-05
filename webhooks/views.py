import base64
import hashlib
import hmac
import json
import logging

from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from payments.models import PaymentOrder
from payments.services import (
    StudentAccountProvisioningError,
    apply_cashfree_payment_status,
)


logger = logging.getLogger(__name__)


def is_valid_cashfree_signature(raw_body, timestamp, signature):
    if not settings.CASHFREE_SECRET_KEY or not timestamp or not signature:
        return False

    signed_payload = timestamp.encode('utf-8') + raw_body
    expected_signature = base64.b64encode(
        hmac.new(
            settings.CASHFREE_SECRET_KEY.encode('utf-8'),
            signed_payload,
            hashlib.sha256,
        ).digest()
    ).decode('ascii')
    return hmac.compare_digest(expected_signature, signature)


class CashfreeWebhookView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        raw_body = request.body
        timestamp = request.headers.get('x-webhook-timestamp', '')
        signature = request.headers.get('x-webhook-signature', '')
        if not is_valid_cashfree_signature(raw_body, timestamp, signature):
            return Response(
                {'error': 'Invalid webhook signature.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            event = json.loads(raw_body)
        except (UnicodeDecodeError, json.JSONDecodeError):
            return Response(
                {'error': 'Invalid webhook payload.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(event, dict):
            return Response(
                {'error': 'Invalid webhook payload.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        data = event.get('data')
        if not isinstance(data, dict):
            return Response(
                {'error': 'Webhook is missing order or payment details.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        order_data = data.get('order')
        payment_data = data.get('payment')
        if not isinstance(order_data, dict) or not isinstance(payment_data, dict):
            return Response(
                {'error': 'Webhook is missing order or payment details.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        order_id = order_data.get('order_id')
        payment_status = payment_data.get('payment_status')
        if not isinstance(order_id, str) or not isinstance(payment_status, str):
            return Response(
                {'error': 'Webhook is missing order or payment details.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        raw_transaction_id = payment_data.get('cf_payment_id')
        transaction_id = (
            str(raw_transaction_id)
            if isinstance(raw_transaction_id, (str, int))
            and not isinstance(raw_transaction_id, bool)
            and raw_transaction_id
            else None
        )

        try:
            payment = apply_cashfree_payment_status(
                order_id,
                payment_status,
                transaction_id=transaction_id,
            )
        except PaymentOrder.DoesNotExist:
            return Response(
                {'error': 'Payment order not found.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        except StudentAccountProvisioningError:
            logger.exception(
                'Could not provision a student account for order %s.',
                order_id,
            )
            return Response(
                {'error': 'Student account provisioning failed.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(
            {'order_id': payment.order_id, 'payment_status': payment.payment_status},
            status=status.HTTP_200_OK,
        )
