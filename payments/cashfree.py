import json
import logging
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings


logger = logging.getLogger(__name__)


class CashfreeAPIError(Exception):
    pass


def create_cashfree_order(payment):
    if not all((settings.CASHFREE_APP_ID, settings.CASHFREE_SECRET_KEY, settings.CASHFREE_URL)):
        raise CashfreeAPIError('Cashfree credentials and API URL must be configured.')

    payload = {
        'order_id': payment.order_id,
        'order_amount': float(payment.amount),
        'order_currency': 'INR',
        'customer_details': {
            'customer_id': f'intern_{payment.pk}',
            'customer_name': payment.full_name,
            'customer_email': payment.email,
            'customer_phone': payment.phone,
        },
    }
    order_meta = {}
    if settings.CASHFREE_RETURN_URL:
        order_meta['return_url'] = settings.CASHFREE_RETURN_URL.format(
            order_id=payment.order_id
        )
    if settings.CASHFREE_WEBHOOK_URL:
        order_meta['notify_url'] = settings.CASHFREE_WEBHOOK_URL
    if order_meta:
        payload['order_meta'] = order_meta

    base_url = settings.CASHFREE_URL.rstrip('/')
    api_url = base_url if base_url.endswith('/orders') else f'{base_url}/orders'
    request = Request(
        api_url,
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'accept': 'application/json',
            'content-type': 'application/json',
            'x-api-version': settings.CASHFREE_API_VERSION,
            'x-client-id': settings.CASHFREE_APP_ID,
            'x-client-secret': settings.CASHFREE_SECRET_KEY,
        },
        method='POST',
    )

    try:
        with urlopen(request, timeout=15) as response:
            response_data = json.loads(response.read().decode('utf-8'))
    except HTTPError as exc:
        logger.error('Cashfree order request failed with HTTP status %s.', exc.code)
        raise CashfreeAPIError('Cashfree could not create the payment order.') from exc
    except URLError as exc:
        logger.error('Cashfree order request could not reach the API.')
        raise CashfreeAPIError('Cashfree API is currently unavailable.') from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        logger.error('Cashfree returned an invalid order response.')
        raise CashfreeAPIError('Cashfree returned an invalid response.') from exc

    if not isinstance(response_data, dict):
        logger.error('Cashfree returned an invalid order response.')
        raise CashfreeAPIError('Cashfree returned an invalid response.')

    session_id = response_data.get('payment_session_id')
    if not isinstance(session_id, str) or not session_id:
        logger.error('Cashfree order response did not contain a payment session.')
        raise CashfreeAPIError('Cashfree returned an invalid response.')

    return session_id
