import re
from django import forms
from .validators import DIGITS, normalize_phone

class PhoneForm(forms.Form):
    phone = forms.CharField(label='شماره موبایل', max_length=30, widget=forms.TextInput(attrs={
        'autocomplete': 'tel', 'inputmode': 'tel', 'placeholder': '0912 345 6789', 'dir': 'ltr',
    }))

    def clean_phone(self):
        return normalize_phone(self.cleaned_data['phone'])

class CodeForm(forms.Form):
    code = forms.CharField(label='کد تأیید', max_length=5, widget=forms.TextInput(attrs={
        'autocomplete': 'one-time-code', 'inputmode': 'numeric', 'placeholder': '•••••', 'dir': 'ltr',
    }))

    def clean_code(self):
        code = self.cleaned_data['code'].translate(DIGITS)
        if not re.fullmatch(r'[0-9]{5}', code):
            raise forms.ValidationError('کد تأیید باید پنج رقم باشد.')
        return code

class SignupForm(forms.Form):
    first_name = forms.CharField(label='نام', max_length=150, widget=forms.TextInput(attrs={'autocomplete': 'given-name'}))
    last_name = forms.CharField(label='نام خانوادگی', max_length=150, widget=forms.TextInput(attrs={'autocomplete': 'family-name'}))
