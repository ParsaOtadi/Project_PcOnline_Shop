import re
from django.core.exceptions import ValidationError

DIGITS = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789')

def normalize_phone(value):
    value = re.sub(r'[\s\-()]', '', str(value).translate(DIGITS))
    match = re.fullmatch(r'(?:\+98|0098|98|0)?(9[0-9]{9})', value)
    if not match:
        raise ValidationError('شماره موبایل ایران را به‌درستی وارد کنید.')
    return '+98' + match.group(1)
