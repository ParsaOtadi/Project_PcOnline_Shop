from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from .models import Advertisement, AdvertisementImage, AdvertisementSpecification, Favorite


class AdvertisementTests(TestCase):
    fixtures = ['sample_ads']

    def test_home_and_listing_pagination(self):
        response = self.client.get(reverse('core:home'))
        self.assertEqual(len(response.context['advertisements']), 8)
        self.assertEqual(len(response.context['categories']), 10)
        self.assertContains(response, reverse('core:advertisements'))
        self.assertRedirects(self.client.get('/?all=1'), reverse('core:advertisements'))
        response = self.client.get(reverse('core:advertisements'))
        self.assertEqual(response.context['page'].paginator.count, 20)
        self.assertEqual(len(response.context['page']), 12)
        self.assertEqual(len(self.client.get('/ads/?page=2').context['page']), 8)

    def test_search_combined_filters_and_sorting(self):
        response = self.client.get('/ads/', {'q': '3060', 'category': 'gpu', 'brand': 'ASUS', 'city': 'اصفهان',
                                             'condition': 'used', 'min_price': 18000000, 'max_price': 19000000})
        self.assertEqual([ad.pk for ad in response.context['page']], [2])
        response = self.client.get('/ads/', {'category': 'gpu', 'sort': 'cheap'})
        self.assertEqual([ad.pk for ad in response.context['page']], [12, 2])
        response = self.client.get('/ads/', {'category': 'gpu', 'sort': 'expensive'})
        self.assertEqual([ad.pk for ad in response.context['page']], [2, 12])
        response = self.client.get('/ads/', {'min_price': 100, 'max_price': 10})
        self.assertTrue(response.context['form'].errors)
        self.assertEqual(response.context['page'].paginator.count, 0)
        self.assertEqual(self.client.get('/ads/', {'q': 'notfound'}).context['page'].paginator.count, 0)

    def test_fixture_images_and_dynamic_specifications(self):
        self.assertEqual(Advertisement.objects.count(), 20)
        self.assertEqual(AdvertisementImage.objects.count(), 40)
        self.assertEqual(AdvertisementSpecification.objects.count(), 60)
        for ad in Advertisement.objects.prefetch_related('images', 'specifications'):
            self.assertEqual(len(ad.images.all()), 2)
            self.assertEqual(len(ad.specifications.all()), 3)
            self.assertTrue(all(photo.image.storage.exists(photo.image.name) for photo in ad.images.all()))
        response = self.client.get('/ads/1/')
        self.assertContains(response, 'data-gallery-thumb', count=2)
        self.assertContains(response, 'LGA 1700')
        self.assertEqual(self.client.get('/ads/999/').status_code, 404)

    def test_guest_favorite_add_remove_and_post_only(self):
        url = reverse('core:update_favorite', args=[1])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertRedirects(self.client.post(url, {'action': 'add'}), '/ads/1/')
        self.client.post(url, {'action': 'add'})
        self.assertEqual(self.client.session['favorite_ads'], [1])
        self.assertTrue(self.client.get('/ads/1/').context['is_favorite'])
        self.assertEqual(self.client.get('/favorites/').context['page'].paginator.count, 1)
        self.assertRedirects(self.client.post(url, {'action': 'remove', 'from': 'favorites'}), '/favorites/')
        self.assertFalse(self.client.get('/ads/1/').context['is_favorite'])

    def test_authenticated_favorites_are_unique_and_private(self):
        user = User.objects.create_user(phone='09121112233', password='testPassword123!')
        other = User.objects.create_user(phone='09121112244', password='testPassword123!')
        self.client.force_login(user)
        url = reverse('core:update_favorite', args=[2])
        self.client.post(url, {'action': 'add'})
        self.client.post(url, {'action': 'add'})
        self.assertEqual(Favorite.objects.filter(user=user).count(), 1)
        self.client.force_login(other)
        self.assertFalse(self.client.get('/ads/2/').context['is_favorite'])
        self.assertEqual(self.client.get('/favorites/').context['page'].paginator.count, 0)
        self.client.post(url, {'action': 'remove'})
        self.assertTrue(Favorite.objects.filter(user=user, advertisement_id=2).exists())
        self.client.force_login(user)
        self.client.post(url, {'action': 'remove'})
        self.assertFalse(Favorite.objects.filter(user=user).exists())
