from django.contrib import admin

from .models import Advertisement, AdvertisementImage, AdvertisementSpecification


class AdvertisementImageInline(admin.TabularInline):
    model = AdvertisementImage
    extra = 1


class AdvertisementSpecificationInline(admin.TabularInline):
    model = AdvertisementSpecification
    extra = 1


@admin.register(Advertisement)
class AdvertisementAdmin(admin.ModelAdmin):
    list_display = ('title', 'brand', 'category', 'price', 'city', 'condition', 'owner', 'status', 'created_at')
    list_filter = ('category', 'condition', 'city', 'brand', 'is_demo', 'status')
    list_editable = ('status',)
    search_fields = ('title', 'description', 'brand')
    inlines = [AdvertisementImageInline, AdvertisementSpecificationInline]
    actions = ['approve_advertisements', 'reject_advertisements', 'mark_pending']

    @admin.action(permissions=['change'], description='تأیید آگهی‌های انتخاب‌شده')
    def approve_advertisements(self, request, queryset):
        count = queryset.update(status=Advertisement.Status.APPROVED)
        self.message_user(request, f'{count} آگهی تأیید شد.')

    @admin.action(permissions=['change'], description='رد آگهی‌های انتخاب‌شده')
    def reject_advertisements(self, request, queryset):
        count = queryset.update(status=Advertisement.Status.REJECTED)
        self.message_user(request, f'{count} آگهی رد شد.')

    @admin.action(permissions=['change'], description='بازگرداندن آگهی‌ها به انتظار تأیید')
    def mark_pending(self, request, queryset):
        count = queryset.update(status=Advertisement.Status.PENDING)
        self.message_user(request, f'{count} آگهی در انتظار تأیید قرار گرفت.')
