from django import forms

from .models import Advertisement, Category


class AdvertisementFilterForm(forms.Form):
    q = forms.CharField(label='جست‌وجو', required=False, max_length=150,
                        widget=forms.TextInput(attrs={'placeholder': 'نام قطعه، مدل یا برند…', 'class': 'pr-11'}))
    category = forms.ChoiceField(label='دسته‌بندی', required=False,
                                 choices=[('', 'همه دسته‌بندی‌ها'), *Category.choices])
    city = forms.ChoiceField(label='شهر', required=False)
    brand = forms.ChoiceField(label='برند', required=False)
    condition = forms.ChoiceField(label='وضعیت کالا', required=False,
                                 choices=[('', 'همه وضعیت‌ها'), *Advertisement.Condition.choices])
    min_price = forms.IntegerField(label='حداقل قیمت (تومان)', required=False, min_value=0,
                                    max_value=10**15, widget=forms.TextInput(attrs={'inputmode': 'numeric', 'placeholder': 'از'}))
    max_price = forms.IntegerField(label='حداکثر قیمت (تومان)', required=False, min_value=0,
                                    max_value=10**15, widget=forms.TextInput(attrs={'inputmode': 'numeric', 'placeholder': 'تا'}))
    sort = forms.ChoiceField(label='مرتب‌سازی', required=False,
                             choices=[('', 'جدیدترین'), ('cheap', 'ارزان‌ترین'), ('expensive', 'گران‌ترین')])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        ads = Advertisement.objects.all()
        for field, label in [('city', 'همه شهرها'), ('brand', 'همه برندها')]:
            values = ads.exclude(**{field: ''}).order_by(field).values_list(field, flat=True).distinct()
            self.fields[field].choices = [('', label), *((value, value) for value in values)]

    def clean(self):
        cleaned = super().clean()
        low, high = cleaned.get('min_price'), cleaned.get('max_price')
        if low is not None and high is not None and low > high:
            self.add_error('max_price', 'حداکثر قیمت باید از حداقل قیمت بیشتر یا برابر باشد.')
        return cleaned
