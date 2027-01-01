import warnings

from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image


def validate_advertisement_image(file):
    if file.size > 5 * 1024 * 1024:
        raise ValidationError('حجم هر تصویر باید حداکثر ۵ مگابایت باشد.', code='image_size')
    position = file.tell()
    try:
        file.seek(0)
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(file, formats=('JPEG', 'PNG', 'WEBP')) as image:
                width, height = image.size
                if (width > settings.AD_IMAGE_MAX_WIDTH or height > settings.AD_IMAGE_MAX_HEIGHT
                        or width * height > settings.AD_IMAGE_MAX_PIXELS):
                    raise ValidationError(
                        'عرض تصویر حداکثر %(width)s و ارتفاع آن حداکثر %(height)s پیکسل '
                        'و تعداد کل پیکسل‌ها حداکثر %(pixels)s باشد.',
                        code='image_dimensions',
                        params={'width': settings.AD_IMAGE_MAX_WIDTH,
                                'height': settings.AD_IMAGE_MAX_HEIGHT,
                                'pixels': settings.AD_IMAGE_MAX_PIXELS},
                    )
                if getattr(image, 'is_animated', False):
                    raise ValidationError('تصاویر متحرک مجاز نیستند.', code='animated_image')
                image.verify()
    except (Image.DecompressionBombWarning, Image.DecompressionBombError) as exc:
        raise ValidationError('ابعاد تصویر بیش از حد مجاز است.', code='image_dimensions') from exc
    except (OSError, ValueError) as exc:
        raise ValidationError('یک تصویر سالم با فرمت JPG، PNG یا WEBP انتخاب کنید.', code='invalid_image') from exc
    finally:
        file.seek(position)
