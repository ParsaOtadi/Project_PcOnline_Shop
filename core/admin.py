from django.contrib import admin
from django.db.models import Count, OuterRef, Subquery, IntegerField
from django.db.models.functions import Coalesce
from django.urls import reverse
from django.utils.html import format_html

from .models import Advertisement, AdvertisementImage, AdvertisementReport, AdvertisementSpecification


class AdvertisementImageInline(admin.TabularInline):
    model = AdvertisementImage
    extra = 1


class AdvertisementSpecificationInline(admin.TabularInline):
    model = AdvertisementSpecification
    extra = 1


@admin.register(Advertisement)
class AdvertisementAdmin(admin.ModelAdmin):
    list_display = ('title', 'brand', 'category', 'price', 'province', 'city', 'condition', 'owner', 'status', 'created_at')
    list_filter = ('category', 'condition', 'province', 'city', 'brand', 'is_demo', 'status')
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


@admin.register(AdvertisementReport)
class AdvertisementReportAdmin(admin.ModelAdmin):
    list_display = ('advertisement_link', 'reporter', 'reason', 'status', 'report_count', 'created_at')
    list_filter = ('status', 'reason', 'created_at')
    search_fields = ('advertisement__title', 'reporter__phone', 'description')
    fields = ('advertisement_link', 'reporter', 'reason', 'description', 'status', 'created_at')
    readonly_fields = ('advertisement_link', 'reporter', 'reason', 'description', 'status', 'created_at')
    list_display_links = ('reason',)
    list_select_related = ('advertisement', 'reporter')
    actions = ['dismiss_reports', 'confirm_reports']

    def has_add_permission(self, request):
        return False

    def get_queryset(self, request):
        counts = AdvertisementReport.objects.filter(advertisement_id=OuterRef('advertisement_id')).order_by().values('advertisement_id').annotate(total=Count('reporter', distinct=True)).values('total')
        return super().get_queryset(request).annotate(reporter_count=Coalesce(Subquery(counts, output_field=IntegerField()), 0)).order_by('-reporter_count', '-created_at')

    @admin.display(description='تعداد گزارش‌دهندگان', ordering='reporter_count')
    def report_count(self, report):
        return report.reporter_count

    @admin.display(description='آگهی', ordering='advertisement__title')
    def advertisement_link(self, report):
        return format_html('<a href="{}">{}</a>', reverse('admin:core_advertisement_change', args=[report.advertisement_id]), report.advertisement)

    @admin.action(permissions=['change'], description='رد گزارش‌های انتخاب‌شده')
    def dismiss_reports(self, request, queryset):
        count = queryset.filter(status=AdvertisementReport.Status.PENDING).update(status=AdvertisementReport.Status.DISMISSED)
        self.message_user(request, f'{count} گزارش رد شد.')

    @admin.action(permissions=['change'], description='تأیید تخلف گزارش‌های انتخاب‌شده')
    def confirm_reports(self, request, queryset):
        count = queryset.filter(status=AdvertisementReport.Status.PENDING).update(status=AdvertisementReport.Status.CONFIRMED)
        self.message_user(request, f'{count} گزارش تأیید شد.')
