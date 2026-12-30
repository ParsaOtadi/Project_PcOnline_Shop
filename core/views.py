from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import AdvertisementFilterForm
from .models import Advertisement, Category, CATEGORY_ICONS, Favorite


def home(request):
    selected = request.GET.get('category')
    if selected in Category.values:
        return redirect(f'{reverse("core:advertisements")}?category={selected}')
    if request.GET.get('all') == '1':
        return redirect('core:advertisements')
    ads = Advertisement.objects.all()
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
    ads = Advertisement.objects.prefetch_related('images')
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
    ad = get_object_or_404(Advertisement.objects.prefetch_related('images', 'specifications'), pk=pk)
    return render(request, 'core/advertisement_detail.html', {
        'ad': ad, 'is_favorite': ad.pk in favorite_ids(request),
    })


def favorites(request):
    ads = Advertisement.objects.filter(pk__in=favorite_ids(request)).prefetch_related('images')
    page = Paginator(ads, 12).get_page(request.GET.get('page'))
    return render(request, 'core/favorites.html', {'page': page})


@require_POST
def update_favorite(request, pk):
    ad = get_object_or_404(Advertisement, pk=pk)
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
