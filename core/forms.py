from django import forms
from django.conf import settings

from .models import Advertisement, AdvertisementReport, AdvertisementSpecification, Category
from .provinces import CITY_PROVINCES, PROVINCE_CHOICES
from .validators import validate_advertisement_image


class AdvertisementReportForm(forms.Form):
    reason = forms.ChoiceField(label='دلیل گزارش', choices=AdvertisementReport.Reason.choices)
    description = forms.CharField(label='توضیحات تکمیلی', required=False, max_length=1000)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('reason') == AdvertisementReport.Reason.OTHER and not cleaned.get('description'):
            self.add_error('description', 'لطفاً دلیل گزارش خود را توضیح دهید.')
        return cleaned


class AdvertisementFilterForm(forms.Form):
    q = forms.CharField(label='جست‌وجو', required=False, max_length=150,
                        widget=forms.TextInput(attrs={'placeholder': 'نام قطعه، مدل یا برند…', 'class': 'pr-11'}))
    category = forms.ChoiceField(label='دسته‌بندی', required=False,
                                 choices=[('', 'همه دسته‌بندی‌ها'), *Category.choices])
    province = forms.ChoiceField(label='استان', required=False,
                                 choices=[('', 'همه استان‌ها'), *PROVINCE_CHOICES])
    brand = forms.ChoiceField(label='برند', required=False)
    condition = forms.ChoiceField(label='وضعیت کالا', required=False,
                                 choices=[('', 'همه وضعیت‌ها'), *Advertisement.Condition.choices])
    min_price = forms.IntegerField(label='حداقل قیمت (تومان)', required=False, min_value=0,
                                    max_value=10**15, widget=forms.TextInput(attrs={'inputmode': 'numeric', 'placeholder': 'از'}))
    max_price = forms.IntegerField(label='حداکثر قیمت (تومان)', required=False, min_value=0,
                                    max_value=10**15, widget=forms.TextInput(attrs={'inputmode': 'numeric', 'placeholder': 'تا'}))
    sort = forms.ChoiceField(label='مرتب‌سازی', required=False,
                             choices=[('', 'جدیدترین'), ('cheap', 'ارزان‌ترین'), ('expensive', 'گران‌ترین')])

    def __init__(self, data=None, *args, **kwargs):
        if data is not None and 'province' not in data and data.get('city'):
            data = data.copy()
            data['province'] = CITY_PROVINCES.get(data['city'], data['city'])
        super().__init__(data, *args, **kwargs)
        ads = Advertisement.objects.filter(status=Advertisement.Status.APPROVED)
        brands = ads.exclude(brand='').order_by('brand').values_list('brand', flat=True).distinct()
        self.fields['brand'].choices = [('', 'همه برندها'), *((brand, brand) for brand in brands)]

    def clean(self):
        cleaned = super().clean()
        low, high = cleaned.get('min_price'), cleaned.get('max_price')
        if low is not None and high is not None and low > high:
            self.add_error('max_price', 'حداکثر قیمت باید از حداقل قیمت بیشتر یا برابر باشد.')
        return cleaned


class MultipleImageInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    widget = MultipleImageInput

    def clean(self, data, initial=None):
        files = data or []
        if self.required and not files:
            raise forms.ValidationError('حداقل یک تصویر انتخاب کنید.', code='required')
        if len(files) > 6:
            raise forms.ValidationError('حداکثر ۶ تصویر انتخاب کنید.')
        images = []
        for file in files:
            # Inspect dimensions before Django verifies the uploaded image.
            validate_advertisement_image(file)
            image = super().clean(file, initial)
            if image.image.format not in ('JPEG', 'PNG', 'WEBP'):
                raise forms.ValidationError('تصاویر باید با فرمت JPG، PNG یا WEBP باشند.')
            images.append(image)
        return images


class AdvertisementPriceField(forms.IntegerField):
    def to_python(self, value):
        if isinstance(value, str):
            value = value.replace(',', '').replace('٬', '')
        return super().to_python(value)


class AdvertisementCreateForm(forms.ModelForm):
    contact_phone = forms.BooleanField(label='تماس تلفنی', required=False, widget=forms.CheckboxInput(
        attrs={'class': 'contact-checkbox', 'aria-describedby': 'contact-hint phone-disclosure', 'data-contact-phone': ''}))
    contact_chat = forms.BooleanField(label='پیام در چت', required=False, initial=True, widget=forms.CheckboxInput(
        attrs={'class': 'contact-checkbox', 'aria-describedby': 'contact-hint contact-error', 'data-contact-chat': ''}))
    accepts_exchange = forms.TypedChoiceField(
        label='مایل به معاوضه هستید؟',
        choices=(('True', 'هستم'), ('False', 'نیستم')),
        coerce=lambda value: value == 'True',
        initial=False,
    )
    images = MultipleImageField(label='تصاویر کالا', required=True, widget=MultipleImageInput(
        attrs={'accept': 'image/jpeg,image/png,image/webp', 'data-ad-images': '', 'aria-describedby': 'ad-photos-hint'}))
    price = AdvertisementPriceField(label='قیمت (تومان)', min_value=0, max_value=10**15,
                               widget=forms.TextInput(attrs={'inputmode': 'numeric', 'placeholder': 'مثلاً ۱۵٬۰۰۰٬۰۰۰', 'data-ad-price': '', 'dir': 'ltr'}))

    class Meta:
        model = Advertisement
        fields = ('title', 'category', 'brand', 'condition', 'province', 'city', 'price', 'accepts_exchange', 'description',
                  'contact_phone', 'contact_chat')
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'مثلاً کارت گرافیک RTX 3060 ایسوس'}),
            'brand': forms.TextInput(attrs={'placeholder': 'مثلاً ASUS'}),
            'city': forms.TextInput(attrs={'placeholder': 'مثلاً تهران'}),
            'description': forms.Textarea(attrs={'rows': 6, 'placeholder': 'از وضعیت کالا، مدت استفاده، گارانتی و لوازم همراه بنویسید…'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['images'].help_text = (
            f'حداکثر عرض {settings.AD_IMAGE_MAX_WIDTH} و ارتفاع {settings.AD_IMAGE_MAX_HEIGHT} پیکسل؛ '
            f'حداکثر {settings.AD_IMAGE_MAX_PIXELS:,} پیکسل در مجموع. تصاویر متحرک مجاز نیستند.'
        )
        for field in ('category', 'condition', 'province'):
            self.fields[field].choices = [('', 'انتخاب کنید'), *self.fields[field].choices[1:]]

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get('contact_phone') and not cleaned.get('contact_chat'):
            self.add_error('contact_chat', 'حداقل یک روش ارتباط را انتخاب کنید.')
        if not cleaned.get('province') and 'province' not in self.errors:
            province = CITY_PROVINCES.get(cleaned.get('city', '').strip())
            if province:
                cleaned['province'] = province
            else:
                self.add_error('province', 'لطفاً استان را انتخاب کنید.')
        return cleaned


# Suggested specifications follow the hardware categories used in the marketplace.
CATEGORY_SPECIFICATIONS = {
    Category.CPU: (
        ('model', 'مدل', 'Core i5-12400F'),
        ('cores', 'هسته / رشته', '6 / 12'),
        ('socket', 'سوکت', 'LGA 1700'),
    ),
    Category.GPU: (
        ('model', 'مدل', 'RTX 3060'),
        ('memory', 'حافظه گرافیکی', '12GB GDDR6'),
        ('interface', 'رابط', 'PCIe 4.0'),
    ),
    Category.MOTHERBOARD: (
        ('chipset', 'چیپ‌ست', 'B760'),
        ('socket', 'سوکت', 'LGA 1700'),
        ('form_factor', 'فرم‌فکتور', 'Micro-ATX'),
    ),
    Category.RAM: (
        ('capacity', 'ظرفیت', '32GB (2×16GB)'),
        ('memory_type', 'نوع حافظه', 'DDR5'),
        ('frequency', 'فرکانس', '5200MHz'),
    ),
    Category.STORAGE: (
        ('capacity', 'ظرفیت', '1TB'),
        ('interface', 'رابط', 'NVMe PCIe 4.0'),
        ('form_factor', 'فرم‌فکتور', 'M.2 2280'),
    ),
    Category.POWER: (
        ('wattage', 'توان', '650W'),
        ('certification', 'گواهی', '80 Plus Bronze'),
        ('form_factor', 'فرم‌فکتور', 'ATX'),
        ('cables', 'کابل‌ها', 'ماژولار'),
    ),
    Category.CASE: (
        ('model', 'مدل', 'AK400'),
        ('type', 'نوع', 'کیس یا خنک‌کننده بادی'),
        ('fan_size', 'اندازه فن', '120mm'),
        ('panel', 'پنل', 'شیشه‌ای'),
        ('lighting', 'نورپردازی', 'RGB'),
    ),
    Category.MONITOR: (
        ('size', 'اندازه', '27 اینچ'),
        ('panel', 'پنل', 'IPS'),
        ('resolution', 'وضوح', 'QHD'),
        ('refresh_rate', 'نرخ نوسازی', '144Hz'),
    ),
    Category.LAPTOP: (
        ('series', 'سری', 'IdeaPad Gaming 3'),
        ('processor', 'پردازنده', 'Core i5'),
        ('ram', 'حافظه رم', '16GB'),
        ('graphics', 'کارت گرافیک', 'RTX 3050'),
        ('storage', 'حافظه ذخیره‌سازی', '512GB SSD'),
        ('usage', 'کاربری', 'گیمینگ'),
    ),
    Category.ACCESSORIES: (
        ('model', 'مدل', 'G502 HERO'),
        ('type', 'نوع', 'مکانیکال'),
        ('connection', 'اتصال', 'سیمی'),
    ),
}


class AdvertisementPresetSpecificationForm(forms.Form):
    def __init__(self, category, *args, **kwargs):
        super().__init__(*args, prefix=f'preset-{category}', **kwargs)
        for key, label, example in CATEGORY_SPECIFICATIONS[category]:
            self.fields[key] = forms.CharField(
                label=label, required=False, max_length=250,
                widget=forms.TextInput(attrs={'placeholder': f'مثلاً {example}', 'dir': 'auto'}),
            )

    def filled_specifications(self):
        return [
            AdvertisementSpecification(name=field.label, value=self.cleaned_data[key])
            for key, field in self.fields.items() if self.cleaned_data[key]
        ]


AdvertisementSpecificationFormSet = forms.inlineformset_factory(
    Advertisement, AdvertisementSpecification, fields=('name', 'value'), extra=0,
    max_num=10, validate_max=True, can_delete=False,
    widgets={
        'name': forms.TextInput(attrs={'placeholder': 'مثلاً حافظه'}),
        'value': forms.TextInput(attrs={'placeholder': 'مثلاً ۱۲ گیگابایت'}),
    },
)
