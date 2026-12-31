from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST, require_http_methods

from .forms import (
    AdvertisementReportForm,
    AdvertisementCreateForm, AdvertisementFilterForm,
    AdvertisementPresetSpecificationForm, AdvertisementSpecificationFormSet, CATEGORY_SPECIFICATIONS,
)
from .models import Advertisement, AdvertisementImage, AdvertisementReport, Category, CATEGORY_ICONS, Favorite
from .provinces import CITY_PROVINCES


def home(request):
    selected = request.GET.get('category')
    if selected in Category.values:
        return redirect(f'{reverse("core:advertisements")}?category={selected}')
    if request.GET.get('all') == '1':
        return redirect('core:advertisements')
    ads = Advertisement.objects.filter(status=Advertisement.Status.APPROVED)
    counts = dict(ads.values('category').annotate(count=Count('pk')).values_list('category', 'count'))
    categories = [
        {'value': category.value, 'label': category.label, 'icon': CATEGORY_ICONS[category],
         'count': counts.get(category.value, 0)}
        for category in Category
    ]
    return render(request, 'core/home.html', {
        'categories': categories,
        'advertisements': ads.prefetch_related('images')[:12],
        'visible_count': sum(counts.values()),
    })


def advertisements(request):
    form = AdvertisementFilterForm(request.GET)
    ads = Advertisement.objects.filter(status=Advertisement.Status.APPROVED).prefetch_related('images')
    if form.is_valid():
        filters = form.cleaned_data
        if filters['q']:
            query = filters['q']
            ads = ads.filter(Q(title__icontains=query) | Q(brand__icontains=query) |
                             Q(description__icontains=query) | Q(specifications__value__icontains=query)).distinct()
        for field in ('category', 'brand', 'condition'):
            if filters[field]:
                ads = ads.filter(**{field: filters[field]})
        if filters['province']:
            province = filters['province']
            legacy_cities = [city for city, mapped_province in CITY_PROVINCES.items() if mapped_province == province]
            ads = ads.filter(Q(province=province) | Q(province='', city__in=legacy_cities))
        if filters['min_price'] is not None:
            ads = ads.filter(price__gte=filters['min_price'])
        if filters['max_price'] is not None:
            ads = ads.filter(price__lte=filters['max_price'])
        if filters['sort'] == 'cheap':
            ads = ads.order_by('price', '-created_at', '-pk')
        elif filters['sort'] == 'expensive':
            ads = ads.order_by('-price', '-created_at', '-pk')
    else:
        ads = ads.none()
    page = Paginator(ads, 12).get_page(request.GET.get('page'))
    return render(request, 'core/advertisements.html', {'form': form, 'page': page})


def favorite_ids(request):
    if request.user.is_authenticated:
        return request.user.favorite_ads.values_list('advertisement_id', flat=True)
    return request.session.get('favorite_ads', [])


def advertisement_detail(request, pk):
    ad = get_object_or_404(Advertisement.objects.filter(status=Advertisement.Status.APPROVED).prefetch_related('images', 'specifications'), pk=pk)
    return render_advertisement_detail(request, ad, AdvertisementReportForm())


def render_advertisement_detail(request, ad, report_form, status=200):
    has_report = request.user.is_authenticated and ad.reports.filter(reporter=request.user, status=AdvertisementReport.Status.PENDING).exists()
    return render(request, 'core/advertisement_detail.html', {
        'ad': ad, 'is_favorite': ad.pk in favorite_ids(request),
        'report_form': report_form, 'has_report': has_report,
    }, status=status)


@require_POST
def advertisement_report(request, pk):
    ad = get_object_or_404(Advertisement, pk=pk, status=Advertisement.Status.APPROVED)
    detail_url = reverse('core:advertisement_detail', args=[pk])
    wants_json = request.headers.get('Accept') == 'application/json'
    if not request.user.is_authenticated:
        if wants_json:
            return JsonResponse({'message': 'برای ثبت گزارش دوباره وارد حساب کاربری خود شوید.'}, status=401)
        messages.warning(request, 'برای ثبت گزارش وارد حساب کاربری خود شوید.')
        return redirect_to_login(detail_url + '?report=1')
    if ad.owner_id == request.user.pk:
        if wants_json:
            return JsonResponse({'message': 'امکان گزارش آگهی خودتان وجود ندارد.'}, status=403)
        messages.error(request, 'امکان گزارش آگهی خودتان وجود ندارد.')
        return redirect(detail_url)
    form = AdvertisementReportForm(request.POST)
    if not form.is_valid():
        if wants_json:
            return JsonResponse({'message': ' '.join(error for errors in form.errors.values() for error in errors)}, status=400)
        return render_advertisement_detail(request, ad, form, status=400)
    _, created = AdvertisementReport.objects.get_or_create(
        advertisement=ad, reporter=request.user, status=AdvertisementReport.Status.PENDING,
        defaults=form.cleaned_data,
    )
    message = 'گزارش شما با موفقیت ثبت شد.' if created else 'گزارش شما قبلاً ثبت شده و در انتظار بررسی است.'
    if wants_json:
        return JsonResponse({'message': message, 'created': created}, status=201 if created else 200)
    messages.add_message(request, messages.SUCCESS if created else messages.INFO, message)
    return redirect(detail_url)


def favorites(request):
    ads = Advertisement.objects.filter(status=Advertisement.Status.APPROVED, pk__in=favorite_ids(request)).prefetch_related('images')
    page = Paginator(ads, 12).get_page(request.GET.get('page'))
    return render(request, 'core/favorites.html', {'page': page})


@login_required
def my_advertisements(request):
    ads = Advertisement.objects.filter(owner=request.user).prefetch_related('images')
    page = Paginator(ads, 12).get_page(request.GET.get('page'))
    return render(request, 'core/my_advertisements.html', {'page': page})


@login_required
@require_POST
def advertisement_delete(request, pk):
    ad = get_object_or_404(Advertisement, pk=pk, owner=request.user)
    ad.delete()
    messages.success(request, 'آگهی شما با موفقیت حذف شد.')
    return redirect_list_page(request, 'core:my_advertisements')


def redirect_list_page(request, name):
    url = reverse(name)
    page = request.POST.get('page', '')
    if page.isascii() and page.isdigit() and page != '1':
        url += f'?page={page}'
    return redirect(url)


@require_POST
def update_favorite(request, pk):
    ad = get_object_or_404(Advertisement, pk=pk, status=Advertisement.Status.APPROVED)
    action = request.POST.get('action')
    if action not in ('add', 'remove'):
        return redirect('core:advertisement_detail', pk=pk)
    if request.user.is_authenticated:
        if action == 'add':
            Favorite.objects.get_or_create(user=request.user, advertisement=ad)
        else:
            Favorite.objects.filter(user=request.user, advertisement=ad).delete()
    else:
        ids = set(favorite_ids(request))
        if action == 'add':
            ids.add(pk)
        else:
            ids.discard(pk)
        request.session['favorite_ads'] = sorted(ids)
    messages.success(request, 'آگهی به علاقه‌مندی‌ها اضافه شد.' if action == 'add' else 'آگهی از علاقه‌مندی‌ها حذف شد.')
    if request.POST.get('from') == 'favorites':
        return redirect_list_page(request, 'core:favorites')
    return redirect('core:advertisement_detail', pk=pk)


@require_http_methods(['GET', 'POST'])
def advertisement_create(request):
    if not request.user.is_authenticated:
        messages.warning(request, 'ابتدا وارد حساب کاربری خود شوید.')
        return redirect_to_login(request.path)

    return advertisement_form(request)


@login_required
@require_http_methods(['GET', 'POST'])
def advertisement_edit(request, pk):
    ad = get_object_or_404(Advertisement, pk=pk, owner=request.user)
    return advertisement_form(request, ad)


def advertisement_form(request, ad=None):
    editing = ad is not None
    submitted = request.method == 'POST'
    wants_json = submitted and request.headers.get('Accept') == 'application/json'
    removed_ids = set(request.POST.get('removed_images', '').split(',')) if submitted else set()
    old_images = list(ad.images.all()) if editing else []
    existing_images = [image for image in old_images if str(image.pk) not in removed_ids]
    removed_images = [image for image in old_images if str(image.pk) in removed_ids]

    preset_initial = {}
    custom_initial = []
    if editing:
        preset_keys = {label: key for key, label, _ in CATEGORY_SPECIFICATIONS.get(ad.category, ())}
        for specification in ad.specifications.all():
            key = preset_keys.get(specification.name)
            if key and key not in preset_initial:
                preset_initial[key] = specification.value
            else:
                custom_initial.append({'name': specification.name, 'value': specification.value})

    form = AdvertisementCreateForm(request.POST if submitted else None, request.FILES if submitted else None,
                                   instance=ad)
    if existing_images:
        form.fields['images'].required = False
    specifications = AdvertisementSpecificationFormSet(
        request.POST if submitted else None, prefix='specifications',
        initial=custom_initial if not submitted else None,
    )
    if not submitted:
        specifications.extra = len(custom_initial)
    selected_category = form['category'].value()
    preset_groups = {
        category.value: AdvertisementPresetSpecificationForm(
            category, request.POST if submitted and selected_category == category.value else None,
            initial=preset_initial if editing and category.value == ad.category else None,
        )
        for category in Category
    }
    selected_preset = preset_groups.get(selected_category)
    valid = submitted and all((
        form.is_valid(), specifications.is_valid(),
        selected_preset is not None and selected_preset.is_valid(),
    ))
    if valid and len(existing_images) + len(form.cleaned_data['images']) > 6:
        form.add_error('images', 'حداکثر ۶ تصویر انتخاب کنید.')
        valid = False

    if valid:
        with transaction.atomic():
            ad = form.save(commit=False)
            ad.owner = request.user
            ad.status = Advertisement.Status.PENDING
            ad.save()
            if editing:
                ad.images.filter(pk__in=[image.pk for image in removed_images]).delete()
                ad.specifications.all().delete()
                for position, image in enumerate(existing_images):
                    if image.position != position:
                        image.position = position
                        image.save(update_fields=['position'])
            for position, image in enumerate(form.cleaned_data['images'], start=len(existing_images)):
                AdvertisementImage.objects.create(advertisement=ad, image=image, position=position)
            specifications.instance = ad
            all_specifications = selected_preset.filled_specifications() + specifications.save(commit=False)
            for position, specification in enumerate(all_specifications):
                specification.advertisement = ad
                specification.position = position
                specification.save()
        if editing:
            messages.success(request, 'آگهی شما با موفقیت ویرایش شد و در انتظار تأیید مجدد است.')
        else:
            messages.success(request, 'آگهی شما با موفقیت ثبت شد. پس از تأیید نمایش داده می‌شود.')
        if wants_json:
            return JsonResponse({'redirect': reverse('core:my_advertisements')})
        return redirect('core:my_advertisements')

    if wants_json:
        errors = []
        error_forms = [form, *specifications.forms]
        if selected_preset is not None:
            error_forms.append(selected_preset)
        for error_form in error_forms:
            for field, field_errors in error_form.errors.items():
                label = error_form.fields[field].label if field in error_form.fields else ''
                errors.extend({'label': label, 'message': str(error)} for error in field_errors)
        errors.extend({'label': '', 'message': str(error)} for error in specifications.non_form_errors())
        return JsonResponse({'errors': errors}, status=400)

    return render(request, 'core/advertisement_create.html', {
        'editing': editing,
        'existing_images': existing_images,
        'removed_images': ','.join(str(image.pk) for image in removed_images),
        'form': form,
        'specifications': specifications,
        'preset_groups': preset_groups,
        'selected_category': selected_category,
        'selected_preset': selected_preset,
    })
