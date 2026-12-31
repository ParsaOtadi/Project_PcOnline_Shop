from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST, require_http_methods

from .forms import (
    AdvertisementCreateForm, AdvertisementFilterForm,
    AdvertisementPresetSpecificationForm, AdvertisementSpecificationFormSet,
)
from .models import Advertisement, AdvertisementImage, Category, CATEGORY_ICONS, Favorite


def home(request):
    selected = request.GET.get('category')
    if selected in Category.values:
        return redirect(f'{reverse("core:advertisements")}?category={selected}')
    if request.GET.get('all') == '1':
        return redirect('core:advertisements')
    ads = Advertisement.objects.filter(is_approved=True)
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
    ads = Advertisement.objects.filter(is_approved=True).prefetch_related('images')
    if form.is_valid():
        filters = form.cleaned_data
        if filters['q']:
            query = filters['q']
            ads = ads.filter(Q(title__icontains=query) | Q(brand__icontains=query) |
                             Q(description__icontains=query) | Q(specifications__value__icontains=query)).distinct()
        for field in ('category', 'city', 'brand', 'condition'):
            if filters[field]:
                ads = ads.filter(**{field: filters[field]})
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
    ad = get_object_or_404(Advertisement.objects.filter(is_approved=True).prefetch_related('images', 'specifications'), pk=pk)
    return render(request, 'core/advertisement_detail.html', {
        'ad': ad, 'is_favorite': ad.pk in favorite_ids(request),
    })


def favorites(request):
    ads = Advertisement.objects.filter(is_approved=True, pk__in=favorite_ids(request)).prefetch_related('images')
    page = Paginator(ads, 12).get_page(request.GET.get('page'))
    return render(request, 'core/favorites.html', {'page': page})


@login_required
def my_advertisements(request):
    ads = Advertisement.objects.filter(owner=request.user).prefetch_related('images')
    page = Paginator(ads, 12).get_page(request.GET.get('page'))
    return render(request, 'core/my_advertisements.html', {'page': page})


@require_POST
def update_favorite(request, pk):
    ad = get_object_or_404(Advertisement, pk=pk, is_approved=True)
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
        return redirect('core:favorites')
    return redirect('core:advertisement_detail', pk=pk)


@require_http_methods(['GET', 'POST'])
def advertisement_create(request):
    if not request.user.is_authenticated:
        messages.warning(request, 'ابتدا وارد حساب کاربری خود شوید.')
        return redirect_to_login(request.path)

    submitted = request.method == 'POST'
    form = AdvertisementCreateForm(request.POST if submitted else None, request.FILES if submitted else None)
    specifications = AdvertisementSpecificationFormSet(request.POST if submitted else None, prefix='specifications')
    selected_category = form['category'].value()
    preset_groups = {
        category.value: AdvertisementPresetSpecificationForm(
            category, request.POST if submitted and selected_category == category.value else None,
        )
        for category in Category
    }
    selected_preset = preset_groups.get(selected_category)
    if submitted and all((
        form.is_valid(), specifications.is_valid(),
        selected_preset is not None and selected_preset.is_valid(),
    )):
        with transaction.atomic():
            ad = form.save(commit=False)
            ad.owner = request.user
            ad.save()
            for position, image in enumerate(form.cleaned_data['images']):
                AdvertisementImage.objects.create(advertisement=ad, image=image, position=position)
            specifications.instance = ad
            all_specifications = selected_preset.filled_specifications() + specifications.save(commit=False)
            for position, specification in enumerate(all_specifications):
                specification.advertisement = ad
                specification.position = position
                specification.save()
        messages.success(request, 'آگهی شما با موفقیت ثبت شد. پس از تأیید نمایش داده می‌شود.')
        return redirect('core:advertisements')

    return render(request, 'core/advertisement_create.html', {
        'form': form,
        'specifications': specifications,
        'preset_groups': preset_groups,
        'selected_category': selected_category,
        'selected_preset': selected_preset,
    })
