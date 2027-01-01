import secrets
import uuid
from datetime import timedelta
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.module_loading import import_string
from .delivery import DeliveryTimeout
from .models import OTPChallenge, OTPRequest

class OTPError(Exception):
    pass

def code_digest(token, code):
    return salted_hmac('accounts.otp', f'{token}:{code}', algorithm='sha256').hexdigest()

def request_code(phone, ip_address):
    # Commit the reservation before contacting the external SMS service.
    with transaction.atomic(durable=True):
        now = timezone.now()
        recent = OTPRequest.objects.filter(requested_at__gte=now - timedelta(seconds=settings.OTP_REQUEST_WINDOW_SECONDS))
        if recent.filter(phone=phone).count() >= settings.OTP_PHONE_REQUEST_LIMIT or (
            ip_address and recent.filter(ip_address=ip_address).count() >= settings.OTP_IP_REQUEST_LIMIT
        ):
            raise OTPError('تعداد درخواست‌ها بیش از حد مجاز است. کمی بعد تلاش کنید.')
        challenge = OTPChallenge.objects.select_for_update().filter(phone=phone).first()
        if challenge and challenge.expires_at > now:
            raise OTPError('برای درخواست مجدد تا پایان زمان اعتبار کد صبر کنید.')
        code = f'{secrets.randbelow(100000):05d}'
        token = uuid.uuid4()
        challenge, _ = OTPChallenge.objects.update_or_create(phone=phone, defaults={
            'token': token, 'code_hash': code_digest(token, code),
            'expires_at': now + timedelta(seconds=settings.OTP_TTL_SECONDS),
            'attempts': 0, 'consumed': False,
        })
        request = OTPRequest.objects.create(phone=phone, ip_address=ip_address)
    try:
        import_string(settings.OTP_SENDER)(phone, code, timeout=settings.OTP_SMS_TIMEOUT_SECONDS)
    except Exception as exc:
        status = (OTPRequest.DeliveryStatus.TIMED_OUT
                  if isinstance(exc, (DeliveryTimeout, TimeoutError))
                  else OTPRequest.DeliveryStatus.FAILED)
        with transaction.atomic():
            OTPRequest.objects.filter(pk=request.pk).update(delivery_status=status)
            # A slow failure must not invalidate a newer challenge for this phone.
            OTPChallenge.objects.filter(pk=challenge.pk, token=token).update(
                consumed=True, expires_at=timezone.now(),
            )
        raise OTPError('ارسال کد فعلاً امکان‌پذیر نیست. بعداً تلاش کنید.') from exc
    OTPRequest.objects.filter(pk=request.pk).update(delivery_status=OTPRequest.DeliveryStatus.SENT)
    return challenge

def verify_code(phone, token, code):
    error = None
    with transaction.atomic():
        challenge = OTPChallenge.objects.select_for_update().filter(phone=phone, token=token).first()
        if not challenge or challenge.consumed:
            raise OTPError('کد معتبر نیست. کد جدید درخواست کنید.')
        if challenge.expires_at <= timezone.now():
            raise OTPError('زمان اعتبار کد به پایان رسیده است.')
        if challenge.attempts >= settings.OTP_MAX_ATTEMPTS:
            raise OTPError('تعداد تلاش‌های مجاز به پایان رسیده است.')
        if not constant_time_compare(challenge.code_hash, code_digest(challenge.token, code)):
            challenge.attempts += 1
            challenge.save(update_fields=['attempts'])
            error = 'کد وارد شده نادرست است.'
        else:
            challenge.consumed = True
            challenge.save(update_fields=['consumed'])
    if error:
        raise OTPError(error)
