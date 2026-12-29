from django.conf import settings

class DeliveryError(Exception):
    pass

def console_sender(phone, code):
    if not settings.DEBUG:
        raise DeliveryError('Console OTP delivery is disabled.')
    print(f'[Development OTP] {phone}: {code}', flush=True)

def disabled_sender(phone, code):
    raise DeliveryError('OTP delivery has not been configured.')
