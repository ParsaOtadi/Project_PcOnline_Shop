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
    list_display = ('title', 'brand', 'category', 'price', 'city', 'condition', 'created_at')
    list_filter = ('category', 'condition', 'city', 'brand', 'is_demo')
    search_fields = ('title', 'description', 'brand')
    inlines = [AdvertisementImageInline, AdvertisementSpecificationInline]
