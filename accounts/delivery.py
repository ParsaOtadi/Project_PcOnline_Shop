import logging
import json
import math
from urllib.error import URLError
from urllib.request import Request, urlopen

from django.conf import settings

logger = logging.getLogger(__name__)

class DeliveryError(Exception):
    pass

class DeliveryTimeout(DeliveryError):
    pass


def console_sender(phone, code, *, timeout=None):
    if not settings.DEBUG:
        raise DeliveryError('Console OTP delivery is disabled.')
    logger.warning('[Development OTP] %s: %s', phone, code)

def disabled_sender(phone, code, *, timeout=None):
    raise DeliveryError('OTP delivery has not been configured.')


def http_sender(phone, code, *, timeout):
    """POST JSON to an SMS gateway; a 2xx response means gateway acceptance."""
    if not math.isfinite(timeout) or timeout <= 0:
        raise DeliveryError('SMS timeout must be a finite positive number.')
    url = settings.OTP_SMS_URL
    if not url.startswith('https://'):
        raise DeliveryError('An HTTPS SMS gateway URL is required.')
    headers = {'Content-Type': 'application/json'}
    if settings.OTP_SMS_API_KEY:
        headers['Authorization'] = f'Bearer {settings.OTP_SMS_API_KEY}'
    request = Request(url, data=json.dumps({'phone': phone, 'code': code}).encode(),
                      headers=headers, method='POST')
    try:
        # No response body is needed to determine gateway acceptance.
        with urlopen(request, timeout=timeout):
            pass
    except TimeoutError as exc:
        raise DeliveryTimeout('SMS gateway timed out.') from exc
    except URLError as exc:
        if isinstance(exc.reason, TimeoutError):
            raise DeliveryTimeout('SMS gateway timed out.') from exc
        raise DeliveryError('SMS gateway request failed.') from exc
