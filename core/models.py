import jdatetime

from django.db import models
from django.conf import settings
from django.utils import timezone

from .provinces import PROVINCE_CHOICES
from .validators import validate_advertisement_image


class Category(models.TextChoices):
    CPU = 'cpu', 'پردازنده'
    GPU = 'gpu', 'کارت گرافیک'
    MOTHERBOARD = 'motherboard', 'مادربرد'
    RAM = 'ram', 'حافظه رم'
    STORAGE = 'storage', 'حافظه ذخیره‌سازی'
    POWER = 'power', 'منبع تغذیه'
    CASE = 'case', 'کیس و خنک‌کننده'
    MONITOR = 'monitor', 'مانیتور'
    LAPTOP = 'laptop', 'لپ‌تاپ'
    ACCESSORIES = 'accessories', 'لوازم جانبی'


CATEGORY_ICONS = {
    Category.CPU: 'cpu', Category.GPU: 'gpu',
    Category.MOTHERBOARD: 'circuit-board', Category.RAM: 'memory-stick',
    Category.STORAGE: 'hard-drive', Category.POWER: 'power',
    Category.CASE: 'pc-case', Category.MONITOR: 'monitor',
    Category.LAPTOP: 'laptop', Category.ACCESSORIES: 'keyboard',
}


class Advertisement(models.Model):
    class Condition(models.TextChoices):
        NEW = 'new', 'نو'
        USED = 'used', 'کارکرده'

    class Status(models.TextChoices):
        PENDING = 'pending', 'در انتظار تأیید'
        APPROVED = 'approved', 'تأیید شده'
        REJECTED = 'rejected', 'رد شده'

    title = models.CharField('عنوان', max_length=160)
    brand = models.CharField('برند', max_length=80, blank=True, db_index=True)
    category = models.CharField('دسته‌بندی', max_length=20, choices=Category.choices)
    price = models.PositiveBigIntegerField('قیمت (تومان)')
    city = models.CharField('شهر', max_length=80)
    province = models.CharField('استان', max_length=40, choices=PROVINCE_CHOICES, blank=True, db_index=True)
    condition = models.CharField('وضعیت کالا', max_length=10, choices=Condition.choices)
    accepts_exchange = models.BooleanField('مایل به معاوضه هستید؟', default=False)
    contact_phone = models.BooleanField('تماس تلفنی', default=False)
    contact_chat = models.BooleanField('پیام در چت', default=True)
    description = models.TextField('توضیحات')
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                              related_name='advertisements', null=True, blank=True, verbose_name='ثبت‌کننده')
    status = models.CharField('وضعیت آگهی', max_length=10, choices=Status.choices,
                              default=Status.PENDING, db_index=True)
    is_demo = models.BooleanField('آگهی نمونه', default=False)
    created_at = models.DateTimeField('زمان ثبت', default=timezone.now, db_index=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        verbose_name = 'آگهی'
        verbose_name_plural = 'آگهی‌ها'

    @property
    def icon(self):
        return CATEGORY_ICONS[self.category]

    @property
    def formatted_price(self):
        return f'{self.price:,}'.translate(str.maketrans('0123456789,', '۰۱۲۳۴۵۶۷۸۹٬'))

    @property
    def formatted_publication_date(self):
        elapsed = (timezone.now() - self.created_at).total_seconds()
        if elapsed < 60:
            return 'لحظاتی پیش'
        digits = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')
        if elapsed < 3600:
            return f'{int(elapsed // 60)} دقیقه پیش'.translate(digits)
        if elapsed < 86400:
            return f'{int(elapsed // 3600)} ساعت پیش'.translate(digits)

        local_date = timezone.localdate(self.created_at)
        jalali_date = jdatetime.date.fromgregorian(date=local_date)
        months = (
            'فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور',
            'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند',
        )
        return f'{jalali_date.day} {months[jalali_date.month - 1]}'.translate(digits)

    def __str__(self):
        return self.title


class AdvertisementImage(models.Model):
    advertisement = models.ForeignKey(Advertisement, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField('تصویر', upload_to='ads/%Y/%m/', validators=[validate_advertisement_image])
    position = models.PositiveSmallIntegerField('ترتیب', default=0)
    source_url = models.URLField('منبع تصویر', blank=True)
    credit = models.CharField('اعتبار تصویر', max_length=255, blank=True)

    class Meta:
        ordering = ['position', 'pk']
        verbose_name = 'تصویر آگهی'
        verbose_name_plural = 'تصاویر آگهی'


class AdvertisementSpecification(models.Model):
    advertisement = models.ForeignKey(Advertisement, on_delete=models.CASCADE, related_name='specifications')
    name = models.CharField('نام مشخصه', max_length=100)
    value = models.CharField('مقدار', max_length=250)
    position = models.PositiveSmallIntegerField('ترتیب', default=0)

    class Meta:
        ordering = ['position', 'pk']
        verbose_name = 'مشخصه فنی'
        verbose_name_plural = 'مشخصات فنی'


class Favorite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='favorite_ads')
    advertisement = models.ForeignKey(Advertisement, on_delete=models.CASCADE, related_name='favorites')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'advertisement'], name='unique_user_favorite')]


class AdvertisementReport(models.Model):
    class Reason(models.TextChoices):
        FRAUD = 'fraud', 'آگهی جعلی یا مشکوک به کلاهبرداری'
        PRICE = 'price', 'قیمت غیرواقعی'
        SPECIFICATIONS = 'specifications', 'مشخصات نادرست محصول'
        IMAGES = 'images', 'تصاویر نامرتبط یا گمراه‌کننده'
        DUPLICATE = 'duplicate', 'آگهی تکراری'
        PROHIBITED = 'prohibited', 'کالای غیرمجاز'
        OTHER = 'other', 'سایر موارد'

    class Status(models.TextChoices):
        PENDING = 'pending', 'در انتظار بررسی'
        DISMISSED = 'dismissed', 'رد شده'
        CONFIRMED = 'confirmed', 'تخلف تأیید شده'

    advertisement = models.ForeignKey(Advertisement, on_delete=models.CASCADE, related_name='reports', verbose_name='آگهی')
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='advertisement_reports', verbose_name='گزارش‌دهنده')
    reason = models.CharField('دلیل گزارش', max_length=20, choices=Reason.choices)
    description = models.TextField('توضیحات', max_length=1000, blank=True)
    status = models.CharField('وضعیت گزارش', max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    created_at = models.DateTimeField('زمان ثبت', auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        verbose_name = 'گزارش آگهی'
        verbose_name_plural = 'گزارش‌های آگهی'
        constraints = [models.UniqueConstraint(fields=['advertisement', 'reporter'], condition=models.Q(status='pending'), name='unique_pending_ad_report')]

    def __str__(self):
        return f'{self.advertisement} - {self.get_reason_display()}'
