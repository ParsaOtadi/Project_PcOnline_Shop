import logging

from django.conf import settings

logger = logging.getLogger(__name__)

class DeliveryError(Exception):
    pass

def console_sender(phone, code):
    if not settings.DEBUG:
        raise DeliveryError('Console OTP delivery is disabled.')
    logger.warning('[Development OTP] %s: %s', phone, code)

def disabled_sender(phone, code):
    raise DeliveryError('OTP delivery has not been configured.')
