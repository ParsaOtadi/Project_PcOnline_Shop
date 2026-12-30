from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from .models import Advertisement, AdvertisementImage, AdvertisementSpecification, Favorite


class AdvertisementTests(TestCase):
    fixtures = ['sample_ads']

    def test_home_and_listing_pagination(self):
        response = self.client.get(reverse('core:home'))
        self.assertEqual(len(response.context['advertisements']), 12)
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


class AdvertisementCreateTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(phone='09121112233', password='testPassword123!')
        self.url = reverse('core:advertisement_create')
        self.data = {
            'title': 'کارت گرافیک آزمایشی',
            'category': 'gpu',
            'brand': 'ASUS',
            'condition': 'used',
            'city': 'تهران',
            'price': '15000000',
            'description': 'کارت گرافیک سالم',
            'specifications-TOTAL_FORMS': '3',
            'specifications-INITIAL_FORMS': '0',
            'specifications-0-name': 'حافظه',
            'specifications-0-value': '۱۲ گیگابایت',
        }

    def test_guest_is_redirected_with_message(self):
        for response in (self.client.get(self.url, follow=True), self.client.post(self.url, self.data, follow=True)):
            self.assertContains(response, 'ابتدا وارد حساب کاربری خود شوید.')
            self.assertContains(response, 'data-toast="warning"')
        self.assertEqual(self.client.session['auth_next'], self.url)
        self.assertFalse(Advertisement.objects.exists())

    def test_create_with_images_and_specifications(self):
        from io import BytesIO
        from tempfile import TemporaryDirectory
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        from PIL import Image

        self.client.force_login(self.user)
        self.assertContains(self.client.get(self.url), 'آگهی جدید ثبت کنید')
        output = BytesIO()
        Image.new('RGB', (20, 20), 'red').save(output, 'PNG')
        self.data['images'] = [
            SimpleUploadedFile(name, output.getvalue(), content_type='image/png')
            for name in ('first.png', 'second.png')
        ]
        self.data['owner'] = '9999'
        self.data['is_approved'] = 'false'
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            response = self.client.post(self.url, self.data, follow=True)
            self.assertContains(response, 'آگهی شما با موفقیت ثبت شد.')
            ad = Advertisement.objects.get()
            self.assertEqual(ad.owner, self.user)
            self.assertTrue(ad.is_approved)
            self.assertEqual(list(ad.images.values_list('position', flat=True)), [0, 1])
            self.assertTrue(all(photo.image.storage.exists(photo.image.name) for photo in ad.images.all()))
            self.assertEqual(ad.specifications.get().value, '۱۲ گیگابایت')
            self.assertContains(response, ad.title)

    def test_invalid_form_and_unapproved_visibility(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, {**self.data, 'price': '-1'})
        self.assertTrue(response.context['form'].errors)
        self.assertFalse(Advertisement.objects.exists())
        self.client.post(self.url, self.data)
        ad = Advertisement.objects.get()
        self.client.post(reverse('core:update_favorite', args=[ad.pk]), {'action': 'add'})
        ad.is_approved = False
        ad.save()
        for url in ('core:home', 'core:advertisements', 'core:favorites'):
            self.assertNotContains(self.client.get(reverse(url)), ad.title)
        self.assertEqual(self.client.get(reverse('core:advertisement_detail', args=[ad.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('core:update_favorite', args=[ad.pk]), {'action': 'add'}).status_code, 404)
        self.assertNotIn(('تهران', 'تهران'), self.client.get(reverse('core:advertisements')).context['form'].fields['city'].choices)

    def test_category_specific_presets_and_custom_specifications(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        groups = response.context['preset_groups']
        self.assertEqual(set(groups), {
            'cpu', 'gpu', 'motherboard', 'ram', 'storage',
            'power', 'case', 'monitor', 'laptop', 'accessories',
        })
        self.assertEqual([field.label for field in groups['gpu']], ['مدل', 'حافظه گرافیکی', 'رابط'])
        self.assertEqual([field.label for field in groups['motherboard']], ['چیپ‌ست', 'سوکت', 'فرم‌فکتور'])

        response = self.client.post(self.url, {
            **self.data,
            'preset-gpu-model': 'RTX 3060',
            'preset-gpu-memory': '12GB',
            'preset-gpu-interface': '   ',
            'preset-motherboard-socket': 'AM4',
        })
        self.assertRedirects(response, reverse('core:advertisements'))
        ad = Advertisement.objects.get()
        self.assertEqual(list(ad.specifications.values_list('name', 'value', 'position')), [
            ('مدل', 'RTX 3060', 0),
            ('حافظه گرافیکی', '12GB', 1),
            ('حافظه', '۱۲ گیگابایت', 2),
        ])

    def test_all_specifications_are_optional(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, {
            **self.data, 'specifications-TOTAL_FORMS': '0',
        })
        self.assertRedirects(response, reverse('core:advertisements'))
        self.assertFalse(Advertisement.objects.get().specifications.exists())

    def test_presets_keep_values_after_validation_error(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, {
            **self.data,
            'preset-gpu-model': 'RTX 3060',
            'preset-gpu-memory': 'x' * 251,
            'specifications-0-value': '',
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Advertisement.objects.exists())
        self.assertEqual(response.context['selected_category'], 'gpu')
        self.assertEqual(response.context['selected_preset']['model'].value(), 'RTX 3060')
        self.assertIn('memory', response.context['selected_preset'].errors)
        self.assertIn('value', response.context['specifications'].forms[0].errors)
