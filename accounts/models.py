import uuid
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from .validators import normalize_phone

class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, phone, password=None, **extra_fields):
        user = self.model(phone=normalize_phone(phone), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        if not extra_fields['is_staff'] or not extra_fields['is_superuser'] or not password:
            raise ValueError('Superuser requires staff status, superuser status and a password.')
        return self.create_user(phone, password, **extra_fields)

    def get_by_natural_key(self, username):
        from django.core.exceptions import ValidationError
        try:
            phone = normalize_phone(username)
        except ValidationError:
            raise self.model.DoesNotExist from None
        return self.get(phone=phone)

class User(AbstractUser):
    username = None
    phone = models.CharField('شماره موبایل', max_length=13, unique=True)
    objects = UserManager()
    USERNAME_FIELD = 'phone'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    def clean(self):
        super().clean()
        self.phone = normalize_phone(self.phone)

    def save(self, *args, **kwargs):
        self.phone = normalize_phone(self.phone)
        super().save(*args, **kwargs)

class OTPChallenge(models.Model):
    phone = models.CharField(max_length=13, unique=True)
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed = models.BooleanField(default=False)

class OTPRequest(models.Model):
    class DeliveryStatus(models.TextChoices):
        UNKNOWN = 'unknown', 'نامشخص'
        PENDING = 'pending', 'در انتظار ارسال'
        SENT = 'sent', 'پذیرفته‌شده توسط سرویس ارسال'
        FAILED = 'failed', 'ارسال ناموفق'
        TIMED_OUT = 'timed_out', 'پایان مهلت ارسال'

    phone = models.CharField(max_length=13, db_index=True)
    ip_address = models.GenericIPAddressField(null=True)
    requested_at = models.DateTimeField(auto_now_add=True, db_index=True)
    delivery_status = models.CharField(
        max_length=16, choices=DeliveryStatus.choices, default=DeliveryStatus.PENDING,
    )

    class Meta:
        indexes = [models.Index(fields=['ip_address', 'requested_at'])]
