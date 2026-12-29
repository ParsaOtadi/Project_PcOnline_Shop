from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm
from .models import User

class AccountCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('phone', 'first_name', 'last_name')

class AccountChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = User

@admin.register(User)
class AccountAdmin(UserAdmin):
    add_form = AccountCreationForm
    form = AccountChangeForm
    model = User
    ordering = ('phone',)
    list_display = ('phone', 'first_name', 'last_name', 'is_staff', 'is_active')
    search_fields = ('phone', 'first_name', 'last_name')
    fieldsets = ((None, {'fields': ('phone', 'password')}),
                 ('اطلاعات شخصی', {'fields': ('first_name', 'last_name', 'email')}),
                 ('مجوزها', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
                 ('تاریخ‌ها', {'fields': ('last_login', 'date_joined')}))
    add_fieldsets = ((None, {'classes': ('wide',), 'fields': ('phone', 'first_name', 'last_name', 'password1', 'password2', 'is_staff', 'is_active')}),)
