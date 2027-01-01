import os
import subprocess
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from django.db import transaction
from django.forms import modelform_factory
from django.test import SimpleTestCase, TestCase, override_settings
from PIL import Image
from django.urls import reverse

from accounts.models import User
from .models import Advertisement, AdvertisementImage, AdvertisementReport, AdvertisementSpecification, Favorite
from .provinces import PROVINCE_CHOICES
from .forms import MultipleImageField
from .validators import validate_advertisement_image


def image_upload(size=(20, 20), name='photo.png', format='PNG'):
    output = BytesIO()
    Image.new('RGB', size, 'red').save(output, format)
    return SimpleUploadedFile(name, output.getvalue(), content_type=f'image/{format.lower()}')


class AdvertisementImageCleanupTests(TestCase):
    def setUp(self):
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        self.media = Path(media.name)
        settings = override_settings(MEDIA_ROOT=media.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.ad = Advertisement.objects.create(
            title='Test', category='gpu', condition='used', price=100, city='تهران', description='Test',
        )

    def photo(self):
        return AdvertisementImage.objects.create(advertisement=self.ad, image=image_upload())

    def test_image_file_is_deleted_only_after_commit(self):
        photo = self.photo()
        path = Path(photo.image.path)
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            photo.delete()
            self.assertTrue(path.exists())
        self.assertEqual(len(callbacks), 1)
        self.assertFalse(path.exists())

    def test_bulk_ad_deletion_cleans_all_cascaded_images(self):
        paths = [Path(self.photo().image.path) for _ in range(2)]
        with self.captureOnCommitCallbacks(execute=True):
            Advertisement.objects.filter(pk=self.ad.pk).delete()
            self.assertTrue(all(path.exists() for path in paths))
        self.assertFalse(any(path.exists() for path in paths))

    def test_rollback_preserves_image_row_and_file(self):
        photo = self.photo()
        pk, path = photo.pk, Path(photo.image.path)
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            with self.assertRaises(RuntimeError):
                with transaction.atomic():
                    photo.delete()
                    raise RuntimeError('abort transaction')
        self.assertEqual(callbacks, [])
        self.assertTrue(AdvertisementImage.objects.filter(pk=pk).exists())
        self.assertTrue(path.exists())

    def test_shared_file_survives_until_last_reference_is_deleted(self):
        photo = self.photo()
        path = Path(photo.image.path)
        other = AdvertisementImage.objects.create(advertisement=self.ad, image=photo.image.name)
        with self.captureOnCommitCallbacks(execute=True):
            photo.delete()
        self.assertTrue(path.exists())
        with self.captureOnCommitCallbacks(execute=True):
            other.delete()
        self.assertFalse(path.exists())

    def test_reference_added_before_commit_prevents_deletion(self):
        photo = self.photo()
        path, name = Path(photo.image.path), photo.image.name
        with self.captureOnCommitCallbacks(execute=True):
            photo.delete()
            AdvertisementImage.objects.create(advertisement=self.ad, image=name)
        self.assertTrue(path.exists())

    def test_unsafe_and_unmanaged_paths_never_reach_storage_delete(self):
        names = ('../outside.png', 'ads/../../outside.png', '/ads/photo.png',
                 'ads\\..\\outside.png', 'C:/ads/photo.png', 'ads/../photo.png',
                 'other/photo.png', 'ads', '.', 'ads//photo.png', 'ads/./photo.png')
        storage = AdvertisementImage._meta.get_field('image').storage
        with patch.object(storage, 'delete') as delete:
            with self.captureOnCommitCallbacks(execute=True):
                for name in names:
                    AdvertisementImage.objects.create(advertisement=self.ad, image=name).delete()
        delete.assert_not_called()

    def test_directory_link_cannot_delete_file_outside_media_root(self):
        with TemporaryDirectory() as outside:
            target = Path(outside) / 'keep.png'
            target.write_bytes(b'keep')
            (self.media / 'ads').mkdir()
            link = self.media / 'ads' / 'linked'
            try:
                link.symlink_to(outside, target_is_directory=True)
            except OSError:
                if os.name != 'nt':
                    raise
                # Windows junctions exercise real path traversal without requiring
                # the privilege needed to create directory symlinks.
                result = subprocess.run(
                    ['powershell.exe', '-NoProfile', '-NonInteractive', '-Command',
                     'New-Item -ItemType Junction -Path $env:PC_SHOP_TEST_LINK '
                     '-Target $env:PC_SHOP_TEST_TARGET -ErrorAction Stop | Out-Null'],
                    env={**os.environ, 'PC_SHOP_TEST_LINK': str(link),
                         'PC_SHOP_TEST_TARGET': outside},
                    capture_output=True, text=True, timeout=15,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
            try:
                self.assertEqual(link.resolve(), Path(outside).resolve())
                self.assertEqual((link / 'keep.png').read_bytes(), b'keep')
                photo = AdvertisementImage.objects.create(advertisement=self.ad, image='ads/linked/keep.png')
                pk = photo.pk
                with patch.object(photo.image.storage, 'delete') as delete:
                    with self.captureOnCommitCallbacks(execute=True):
                        photo.delete()
                    delete.assert_not_called()
                self.assertFalse(AdvertisementImage.objects.filter(pk=pk).exists())
                self.assertEqual(target.read_bytes(), b'keep')
            finally:
                # Remove only the link, before its temporary target is cleaned up.
                if link.is_symlink():
                    link.unlink()
                else:
                    link.rmdir()

    def test_storage_path_resolving_outside_media_root_is_rejected(self):
        with TemporaryDirectory() as outside:
            target = Path(outside) / 'keep.png'
            target.write_bytes(b'keep')
            photo = AdvertisementImage.objects.create(advertisement=self.ad, image='ads/keep.png')
            storage = photo.image.storage
            with patch.object(storage, 'path', return_value=str(target)):
                with patch.object(storage, 'delete') as delete:
                    with self.captureOnCommitCallbacks(execute=True):
                        photo.delete()
            delete.assert_not_called()
            self.assertTrue(target.exists())

    def test_missing_file_does_not_break_deletion(self):
        photo = AdvertisementImage.objects.create(advertisement=self.ad, image='ads/missing.png')
        with self.captureOnCommitCallbacks(execute=True):
            photo.delete()
        self.assertFalse(AdvertisementImage.objects.exists())

    def test_storage_failure_is_logged_and_other_cleanup_still_runs(self):
        photos = [self.photo(), self.photo()]
        storage = photos[0].image.storage
        delete = storage.delete

        def fail_first(name):
            if name == photos[0].image.name:
                raise OSError('storage unavailable')
            delete(name)

        with patch.object(storage, 'delete', side_effect=fail_first):
            with self.assertLogs('django.test', level='ERROR'):
                with self.captureOnCommitCallbacks(execute=True):
                    for photo in photos:
                        photo.delete()
        self.assertFalse(AdvertisementImage.objects.exists())
        self.assertTrue(Path(photos[0].image.path).exists())
        self.assertFalse(Path(photos[1].image.path).exists())


@override_settings(AD_IMAGE_MAX_WIDTH=100, AD_IMAGE_MAX_HEIGHT=80, AD_IMAGE_MAX_PIXELS=6000)
class AdvertisementImageValidationTests(SimpleTestCase):
    def test_width_height_and_total_pixels_are_limited(self):
        for size in ((101, 20), (20, 81), (100, 61)):
            with self.subTest(size=size):
                with self.assertRaises(ValidationError) as error:
                    MultipleImageField().clean([image_upload(size)])
                self.assertEqual(error.exception.code, 'image_dimensions')

    def test_boundary_images_and_supported_formats_are_accepted(self):
        for size in ((100, 60), (75, 80)):
            for format in ('JPEG', 'PNG', 'WEBP'):
                with self.subTest(size=size, format=format):
                    file = image_upload(size, format=format)
                    self.assertEqual(MultipleImageField().clean([file]), [file])
                    self.assertEqual(file.tell(), 0)

    def test_small_file_with_excessive_dimensions_is_rejected(self):
        file = image_upload((6001, 1))
        self.assertLess(file.size, 5 * 1024 * 1024)
        with self.assertRaises(ValidationError) as error:
            MultipleImageField().clean([file])
        self.assertEqual(error.exception.code, 'image_dimensions')

    def test_corrupt_and_unsupported_images_are_rejected(self):
        for file in (SimpleUploadedFile('bad.png', b'not an image'), image_upload(format='GIF')):
            with self.assertRaises(ValidationError):
                MultipleImageField().clean([file])

    def test_pillow_bomb_warning_and_error_are_validation_errors(self):
        import warnings

        def warn(*args, **kwargs):
            warnings.warn('oversized', Image.DecompressionBombWarning)

        for effect in (warn, Image.DecompressionBombError('oversized')):
            with patch('core.validators.Image.open', side_effect=effect):
                with self.assertRaises(ValidationError) as error:
                    validate_advertisement_image(image_upload())
                self.assertEqual(error.exception.code, 'image_dimensions')

    def test_animated_image_is_rejected(self):
        output = BytesIO()
        Image.new('RGB', (20, 20), 'red').save(
            output, 'WEBP', save_all=True, append_images=[Image.new('RGB', (20, 20), 'blue')], duration=100,
        )
        with self.assertRaises(ValidationError) as error:
            MultipleImageField().clean([SimpleUploadedFile('animated.webp', output.getvalue())])
        self.assertEqual(error.exception.code, 'animated_image')

    def test_admin_model_form_uses_same_dimension_validator(self):
        form_class = modelform_factory(AdvertisementImage, fields=['image'])
        form = form_class(files={'image': image_upload((101, 20))})
        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors.as_data()['image'][0].code, 'image_dimensions')

    def test_validation_restores_original_file_position(self):
        file = image_upload()
        file.seek(4)
        validate_advertisement_image(file)
        self.assertEqual(file.tell(), 4)


class AdvertisementReportTests(TestCase):
    fixtures = ['sample_ads']

    def setUp(self):
        self.user = User.objects.create_user(phone='09121112233', password='testPassword123!')
        self.ad = Advertisement.objects.get(pk=1)
        self.url = reverse('core:advertisement_report', args=[self.ad.pk])
        self.detail = reverse('core:advertisement_detail', args=[self.ad.pk])

    def test_guest_cannot_report_and_reporting_requires_post(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        response = self.client.post(self.url, {'reason': 'fraud'})
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('accounts:login'), response.url)
        self.assertFalse(AdvertisementReport.objects.exists())

    def test_validation_and_one_pending_report_per_user(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, {'reason': 'other', 'description': '  '})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'data-report-auto-open', status_code=400)
        self.assertEqual(self.client.post(self.url, {'reason': 'invalid'}).status_code, 400)
        self.assertFalse(AdvertisementReport.objects.exists())
        self.assertRedirects(self.client.post(self.url, {'reason': 'other', 'description': 'جزئیات تخلف'}), self.detail)
        self.client.post(self.url, {'reason': 'fraud'})
        report = AdvertisementReport.objects.get()
        self.assertEqual(report.reporter, self.user)
        self.assertEqual(report.reason, 'other')
        self.assertTrue(self.client.get(self.detail).context['has_report'])
        report.status = AdvertisementReport.Status.DISMISSED
        report.save(update_fields=['status'])
        self.client.post(self.url, {'reason': 'fraud'})
        self.assertEqual(AdvertisementReport.objects.count(), 2)

    def test_json_report_submission_does_not_redirect(self):
        self.client.force_login(self.user)
        headers = {'HTTP_ACCEPT': 'application/json'}
        invalid = self.client.post(self.url, {'reason': 'other'}, **headers)
        self.assertEqual(invalid.status_code, 400)
        self.assertTrue(invalid.json()['message'])
        response = self.client.post(self.url, {'reason': 'fraud'}, **headers)
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.json()['created'])
        response = self.client.post(self.url, {'reason': 'fraud'}, **headers)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()['created'])
        self.assertEqual(AdvertisementReport.objects.count(), 1)

    def test_owner_and_unapproved_ad_cannot_be_reported(self):
        self.client.force_login(self.user)
        self.ad.owner = self.user
        self.ad.save(update_fields=['owner'])
        self.assertRedirects(self.client.post(self.url, {'reason': 'fraud'}), self.detail)
        self.ad.status = Advertisement.Status.PENDING
        self.ad.save(update_fields=['status'])
        self.assertEqual(self.client.post(self.url, {'reason': 'fraud'}).status_code, 404)
        self.assertFalse(AdvertisementReport.objects.exists())

    def test_admin_can_review_reports_with_distinct_reporter_count(self):
        admin = User.objects.create_superuser(phone='09121112244', password='testPassword123!')
        report = AdvertisementReport.objects.create(advertisement=self.ad, reporter=self.user, reason='fraud')
        AdvertisementReport.objects.create(advertisement=self.ad, reporter=admin, reason='price')
        self.client.force_login(admin)
        url = reverse('admin:core_advertisementreport_changelist')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['cl'].result_list[0].reporter_count, 2)
        self.assertContains(response, reverse('admin:core_advertisement_change', args=[self.ad.pk]))
        response = self.client.post(url, {'action': 'confirm_reports', '_selected_action': [report.pk]})
        self.assertEqual(response.status_code, 302)
        report.refresh_from_db()
        self.ad.refresh_from_db()
        self.assertEqual(report.status, AdvertisementReport.Status.CONFIRMED)
        self.assertEqual(self.ad.status, Advertisement.Status.APPROVED)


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

    def test_publication_date_in_persian(self):
        ad = Advertisement.objects.get(pk=1)
        ad.created_at = datetime(2026, 12, 29, 21, 30, tzinfo=timezone.utc)
        ad.save(update_fields=['created_at'])
        self.client.post(reverse('core:update_favorite', args=[ad.pk]), {'action': 'add'})
        cases = (
            (timedelta(seconds=10), 'لحظاتی پیش'),
            (timedelta(minutes=15), '۱۵ دقیقه پیش'),
            (timedelta(hours=3), '۳ ساعت پیش'),
            (timedelta(hours=23, minutes=59), '۲۳ ساعت پیش'),
            (timedelta(days=1), '۹ دی'),
            (timedelta(days=2), '۹ دی'),
        )
        for elapsed, expected in cases:
            with self.subTest(elapsed=elapsed), patch('core.models.timezone.now', return_value=ad.created_at + elapsed):
                self.assertEqual(ad.formatted_publication_date, expected)
                self.assertContains(self.client.get(reverse('core:advertisement_detail', args=[ad.pk])), expected)
                for page in ('core:home', 'core:advertisements', 'core:favorites'):
                    response = self.client.get(reverse(page))
                    self.assertContains(response, f'<i data-lucide="clock" class="size-3.5"></i>{expected}')

    def test_province_choices_and_filter(self):
        response = self.client.get('/ads/')
        choices = list(response.context['form'].fields['province'].choices)
        self.assertEqual(choices, [('', 'همه استان‌ها'), *PROVINCE_CHOICES])
        self.assertEqual(len(choices), 32)
        response = self.client.get('/ads/', {'province': 'فارس'})
        self.assertTrue(response.context['form'].is_valid())
        self.assertEqual({ad.city for ad in response.context['page']}, {'شیراز'})
        self.assertGreater(response.context['page'].paginator.count, 0)
        response = self.client.get('/ads/', {'province': 'ایلام'})
        self.assertTrue(response.context['form'].is_valid())
        self.assertEqual(response.context['page'].paginator.count, 0)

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

    def test_my_advertisements_are_private_and_include_pending_ads(self):
        user = User.objects.create_user(phone='09121112233', password='testPassword123!')
        other = User.objects.create_user(phone='09121112244', password='testPassword123!')
        Advertisement.objects.filter(pk=1).update(owner=user)
        Advertisement.objects.filter(pk=2).update(owner=user, status=Advertisement.Status.PENDING)
        Advertisement.objects.filter(pk=3).update(owner=other)
        url = reverse('core:my_advertisements')

        self.assertRedirects(self.client.get(url), f"{reverse('accounts:login')}?next={url}")
        self.client.force_login(user)
        response = self.client.get(url)
        self.assertEqual({ad.pk for ad in response.context['page']}, {1, 2})
        self.assertContains(response, 'data-lucide="pencil"', count=2)
        self.assertContains(response, 'در انتظار تأیید')
        self.assertNotContains(response, f'href="{reverse("core:advertisement_detail", args=[2])}"')
        self.assertContains(response, reverse('core:advertisement_edit', args=[2]))
        self.assertContains(response, f'href="{url}"', count=2)

        self.client.force_login(other)
        response = self.client.get(url)
        self.assertEqual([ad.pk for ad in response.context['page']], [3])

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
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        settings = override_settings(MEDIA_ROOT=media.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.data = {
            'title': 'کارت گرافیک آزمایشی',
            'category': 'gpu',
            'brand': 'ASUS',
            'condition': 'used',
            'city': 'تهران',
            'price': '15000000',
            'accepts_exchange': 'False',
            'contact_chat': 'on',
            'description': 'کارت گرافیک سالم',
            'specifications-TOTAL_FORMS': '3',
            'specifications-INITIAL_FORMS': '0',
            'specifications-0-name': 'حافظه',
            'specifications-0-value': '۱۲ گیگابایت',
        }

    def post_ad(self, data, **kwargs):
        data = data.copy()
        if 'images' not in data:
            output = BytesIO()
            Image.new('RGB', (20, 20), 'red').save(output, 'PNG')
            data['images'] = SimpleUploadedFile('photo.png', output.getvalue(), content_type='image/png')
        return self.client.post(self.url, data, **kwargs)

    def test_create_ad_with_province_and_city(self):
        self.client.force_login(self.user)
        self.post_ad({**self.data, 'city': 'کاشان', 'province': 'اصفهان'})
        ad = Advertisement.objects.get()
        self.assertEqual(ad.city, 'کاشان')
        self.assertEqual(ad.province, 'اصفهان')
        ad.status = Advertisement.Status.APPROVED
        ad.save(update_fields=['status'])
        response = self.client.get('/ads/', {'province': 'اصفهان'})
        self.assertEqual([item.pk for item in response.context['page']], [ad.pk])

    def test_image_is_required(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, self.data)
        self.assertIn('images', response.context['form'].errors)
        self.assertContains(response, 'حداقل یک تصویر انتخاب کنید.')
        self.assertFalse(Advertisement.objects.exists())

    def test_ajax_creation_returns_validation_errors_and_destination(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, self.data, HTTP_ACCEPT='application/json')
        self.assertEqual(response.status_code, 400)
        self.assertTrue(response.json()['errors'])
        self.assertFalse(Advertisement.objects.exists())
        response = self.post_ad(self.data, HTTP_ACCEPT='application/json')
        self.assertEqual(response.json(), {'redirect': reverse('core:my_advertisements')})
        self.assertEqual(Advertisement.objects.filter(owner=self.user).count(), 1)

    def test_formatted_price_is_saved_as_integer(self):
        self.client.force_login(self.user)
        for price in ('۱۵٬۰۰۰٬۰۰۰', '15,000,000', '١٥٬٠٠٠٬٠٠٠'):
            with self.subTest(price=price):
                response = self.post_ad({**self.data, 'price': price})
                self.assertRedirects(response, reverse('core:my_advertisements'))
                self.assertEqual(Advertisement.objects.latest('pk').price, 15000000)

    def test_guest_is_redirected_with_message(self):
        for response in (self.client.get(self.url, follow=True), self.post_ad(self.data, follow=True)):
            self.assertContains(response, 'ابتدا وارد حساب کاربری خود شوید.')
            self.assertContains(response, 'data-toast="warning"')
        self.assertEqual(self.client.session['auth_next'], self.url)
        self.assertFalse(Advertisement.objects.exists())

    def test_exchange_choices_and_persistence(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertContains(response, 'مایل به معاوضه هستید؟')
        self.assertContains(response, '<option value="True">هستم</option>', html=True)
        self.assertContains(response, '<option value="False" selected>نیستم</option>', html=True)
        for value, expected in (('True', True), ('False', False)):
            with self.subTest(value=value):
                response = self.post_ad({**self.data, 'accepts_exchange': value})
                self.assertRedirects(response, reverse('core:my_advertisements'))
                self.assertIs(Advertisement.objects.latest('pk').accepts_exchange, expected)

    def test_contact_methods_default_and_required(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertTrue(response.context['form']['contact_chat'].value())
        self.assertFalse(response.context['form']['contact_phone'].value())
        self.assertContains(response, self.user.phone)
        data = {key: value for key, value in self.data.items() if key != 'contact_chat'}
        response = self.post_ad(data)
        self.assertIn('contact_chat', response.context['form'].errors)
        self.assertContains(response, 'حداقل یک روش ارتباط را انتخاب کنید.')
        self.assertFalse(Advertisement.objects.exists())

    def test_contact_methods_persist_and_control_public_phone(self):
        self.client.force_login(self.user)
        for phone, chat in ((False, True), (True, False), (True, True)):
            with self.subTest(phone=phone, chat=chat):
                data = {key: value for key, value in self.data.items() if key != 'contact_chat'}
                if phone:
                    data['contact_phone'] = 'on'
                if chat:
                    data['contact_chat'] = 'on'
                data['phone'] = '09129999999'
                self.assertRedirects(self.post_ad(data), reverse('core:my_advertisements'))
                ad = Advertisement.objects.latest('pk')
                self.assertIs(ad.contact_phone, phone)
                self.assertIs(ad.contact_chat, chat)
                ad.status = Advertisement.Status.APPROVED
                ad.save(update_fields=['status'])
                owner_response = self.client.get(reverse('core:advertisement_detail', args=[ad.pk]))
                if phone:
                    self.assertContains(owner_response, f'href="tel:{self.user.phone}"')
                if chat:
                    self.assertContains(owner_response, 'data-contact-chat ')
                else:
                    self.assertNotContains(owner_response, 'data-contact-chat ')
                self.client.logout()
                response = self.client.get(reverse('core:advertisement_detail', args=[ad.pk]))
                if phone:
                    self.assertContains(response, f'href="tel:{self.user.phone}"')
                else:
                    self.assertNotContains(response, self.user.phone)
                if chat:
                    self.assertContains(response, 'data-contact-chat ')
                else:
                    self.assertNotContains(response, 'data-contact-chat ')
                self.assertNotContains(response, '09129999999')
                self.client.force_login(self.user)

    def test_contact_selection_survives_other_validation_error(self):
        self.client.force_login(self.user)
        data = {key: value for key, value in self.data.items() if key != 'contact_chat'}
        response = self.post_ad({**data, 'contact_phone': 'on', 'price': '-1'})
        self.assertTrue(response.context['form']['contact_phone'].value())
        self.assertFalse(response.context['form']['contact_chat'].value())
        self.assertNotContains(response, 'data-phone-disclosure hidden')
        self.assertFalse(Advertisement.objects.exists())

    def test_exchange_validation_retains_selection(self):
        self.client.force_login(self.user)
        for value in ('', 'invalid'):
            response = self.post_ad({**self.data, 'accepts_exchange': value})
            self.assertIn('accepts_exchange', response.context['form'].errors)
        response = self.post_ad({**self.data, 'price': '-1', 'accepts_exchange': 'True'})
        self.assertContains(response, '<option value="True" selected>هستم</option>', html=True)
        self.assertFalse(Advertisement.objects.exists())

    def test_create_with_images_and_specifications(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(self.url), 'آگهی جدید ثبت کنید')
        output = BytesIO()
        Image.new('RGB', (20, 20), 'red').save(output, 'PNG')
        self.data['images'] = [
            SimpleUploadedFile(name, output.getvalue(), content_type='image/png')
            for name in ('first.png', 'second.png')
        ]
        self.data['owner'] = '9999'
        self.data['status'] = 'approved'
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            response = self.post_ad(self.data, follow=True)
            self.assertContains(response, 'آگهی شما با موفقیت ثبت شد.')
            ad = Advertisement.objects.get()
            self.assertEqual(ad.owner, self.user)
            self.assertEqual(ad.status, Advertisement.Status.PENDING)
            self.assertEqual(list(ad.images.values_list('position', flat=True)), [0, 1])
            self.assertTrue(all(photo.image.storage.exists(photo.image.name) for photo in ad.images.all()))
            self.assertEqual(ad.specifications.get().value, '۱۲ گیگابایت')
            self.assertContains(response, ad.title)

    def test_invalid_form_and_unapproved_visibility(self):
        self.client.force_login(self.user)
        response = self.post_ad({**self.data, 'price': '-1'})
        self.assertTrue(response.context['form'].errors)
        self.assertFalse(Advertisement.objects.exists())
        self.post_ad(self.data)
        ad = Advertisement.objects.get()
        ad.status = Advertisement.Status.APPROVED
        ad.save(update_fields=['status'])
        self.client.post(reverse('core:update_favorite', args=[ad.pk]), {'action': 'add'})
        ad.status = Advertisement.Status.REJECTED
        ad.save()
        for url in ('core:home', 'core:advertisements', 'core:favorites'):
            self.assertNotContains(self.client.get(reverse(url)), ad.title)
        self.assertEqual(self.client.get(reverse('core:advertisement_detail', args=[ad.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('core:update_favorite', args=[ad.pk]), {'action': 'add'}).status_code, 404)
        response = self.client.get(reverse('core:advertisements'), {'province': 'تهران'})
        self.assertIn(('تهران', 'تهران'), response.context['form'].fields['province'].choices)
        self.assertEqual(response.context['page'].paginator.count, 0)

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

        response = self.post_ad({
            **self.data,
            'preset-gpu-model': 'RTX 3060',
            'preset-gpu-memory': '12GB',
            'preset-gpu-interface': '   ',
            'preset-motherboard-socket': 'AM4',
        })
        self.assertRedirects(response, reverse('core:my_advertisements'))
        ad = Advertisement.objects.get()
        self.assertEqual(list(ad.specifications.values_list('name', 'value', 'position')), [
            ('مدل', 'RTX 3060', 0),
            ('حافظه گرافیکی', '12GB', 1),
            ('حافظه', '۱۲ گیگابایت', 2),
        ])

    def test_all_specifications_are_optional(self):
        self.client.force_login(self.user)
        response = self.post_ad({
            **self.data, 'specifications-TOTAL_FORMS': '0',
        })
        self.assertRedirects(response, reverse('core:my_advertisements'))
        self.assertFalse(Advertisement.objects.get().specifications.exists())

    def test_presets_keep_values_after_validation_error(self):
        self.client.force_login(self.user)
        response = self.post_ad({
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

    def test_edit_prefills_and_updates_owned_advertisement(self):
        self.client.force_login(self.user)
        self.post_ad({**self.data, 'preset-gpu-model': 'RTX 3060', 'accepts_exchange': 'True'})
        ad = Advertisement.objects.get()
        image = ad.images.get()
        url = reverse('core:advertisement_edit', args=[ad.pk])
        response = self.client.get(url)
        self.assertContains(response, 'ویرایش آگهی')
        self.assertContains(response, '<option value="True" selected>هستم</option>', html=True)
        self.assertEqual(response.context['form']['title'].value(), ad.title)
        self.assertEqual(response.context['selected_preset']['model'].value(), 'RTX 3060')
        self.assertEqual(response.context['specifications'].forms[0]['name'].value(), 'حافظه')
        self.assertEqual(response.context['existing_images'], [image])
        self.assertRedirects(self.client.post(url, {
            **self.data, 'title': 'Updated GPU', 'preset-gpu-model': 'RTX 3070',
            'specifications-TOTAL_FORMS': '1', 'specifications-0-value': '8GB',
        }), reverse('core:my_advertisements'))
        ad.refresh_from_db()
        self.assertEqual(ad.title, 'Updated GPU')
        self.assertEqual(ad.images.get(), image)
        self.assertEqual(list(ad.specifications.values_list('name', 'value')), [('مدل', 'RTX 3070'), ('حافظه', '8GB')])
        response = self.client.post(url, {**self.data, 'removed_images': str(image.pk)})
        self.assertIn('images', response.context['form'].errors)
        self.assertTrue(ad.images.filter(pk=image.pk).exists())
        other = User.objects.create_user(phone='09121112244', password='testPassword123!')
        self.client.force_login(other)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, self.data).status_code, 404)

    def test_admin_moderation_and_resubmission(self):
        self.client.force_login(self.user)
        self.post_ad(self.data)
        ad = Advertisement.objects.get()
        my_ads = reverse('core:my_advertisements')
        detail = reverse('core:advertisement_detail', args=[ad.pk])
        self.assertContains(self.client.get(my_ads), 'در انتظار تأیید')
        self.assertEqual(self.client.get(detail).status_code, 404)

        admin = User.objects.create_superuser(phone='09121112255', password='testPassword123!')
        self.client.force_login(admin)
        admin_url = reverse('admin:core_advertisement_changelist')
        self.assertContains(self.client.get(admin_url), 'approve_advertisements')
        for action, status in [('approve_advertisements', Advertisement.Status.APPROVED),
                               ('reject_advertisements', Advertisement.Status.REJECTED)]:
            self.client.post(admin_url, {'action': action, '_selected_action': [ad.pk]})
            ad.refresh_from_db()
            self.assertEqual(ad.status, status)
            self.assertEqual(self.client.get(detail).status_code, 200 if status == Advertisement.Status.APPROVED else 404)

        self.client.force_login(self.user)
        self.assertContains(self.client.get(my_ads), 'رد شده')
        self.assertContains(self.client.get(my_ads), 'bg-rose-500/10')
        self.assertRedirects(self.client.post(reverse('core:advertisement_edit', args=[ad.pk]), self.data), my_ads)
        ad.refresh_from_db()
        self.assertEqual(ad.status, Advertisement.Status.PENDING)

    def test_edit_removes_only_selected_image_after_commit(self):
        self.client.force_login(self.user)
        self.post_ad({**self.data, 'images': [image_upload(name='first.png'), image_upload(name='second.png')]})
        ad = Advertisement.objects.get()
        first, second = list(ad.images.all())
        first_path, second_path = Path(first.image.path), Path(second.image.path)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse('core:advertisement_edit', args=[ad.pk]), {
                **self.data, 'removed_images': str(first.pk),
            })
            self.assertRedirects(response, reverse('core:my_advertisements'))
            self.assertTrue(first_path.exists())
        self.assertFalse(first_path.exists())
        self.assertTrue(second_path.exists())
        self.assertEqual(list(ad.images.values_list('pk', flat=True)), [second.pk])

    def test_failed_edit_keeps_removed_image_file_and_record(self):
        self.client.force_login(self.user)
        self.post_ad({**self.data, 'images': [image_upload(name='first.png'), image_upload(name='second.png')]})
        ad = Advertisement.objects.get()
        first = ad.images.first()
        path = Path(first.image.path)
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            with patch('core.models.AdvertisementSpecification.save', side_effect=RuntimeError('abort edit')):
                with self.assertRaises(RuntimeError):
                    self.client.post(reverse('core:advertisement_edit', args=[ad.pk]), {
                        **self.data, 'removed_images': str(first.pk),
                    })
        self.assertEqual(callbacks, [])
        self.assertTrue(path.exists())
        self.assertTrue(ad.images.filter(pk=first.pk).exists())

    @override_settings(AD_IMAGE_MAX_WIDTH=100)
    def test_oversized_image_returns_json_validation_error_without_saving(self):
        self.client.force_login(self.user)
        response = self.post_ad({**self.data, 'images': image_upload((101, 20))}, HTTP_ACCEPT='application/json')
        self.assertEqual(response.status_code, 400)
        self.assertTrue(response.json()['errors'])
        self.assertFalse(Advertisement.objects.exists())
        self.assertFalse(AdvertisementImage.objects.exists())

    def test_delete_requires_owner_post_and_removes_related_records(self):
        self.client.force_login(self.user)
        self.post_ad(self.data)
        ad = Advertisement.objects.get()
        ad.status = Advertisement.Status.APPROVED
        ad.save(update_fields=['status'])
        url = reverse('core:advertisement_delete', args=[ad.pk])
        my_ads = reverse('core:my_advertisements')
        self.client.post(reverse('core:update_favorite', args=[ad.pk]), {'action': 'add'})
        response = self.client.get(my_ads)
        self.assertContains(response, f'data-ad-delete-url="{url}"')
        self.assertContains(response, 'data-ad-delete-dialog')
        self.assertContains(response, 'data-lucide="trash-2"')
        self.assertEqual(self.client.get(url).status_code, 405)

        other = User.objects.create_user(phone='09121112244', password='testPassword123!')
        self.client.force_login(other)
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertTrue(Advertisement.objects.filter(pk=ad.pk).exists())
        self.client.logout()
        self.assertRedirects(self.client.post(url), f"{reverse('accounts:login')}?next={url}")

        self.client.force_login(self.user)
        image_paths = [Path(photo.image.path) for photo in ad.images.all()]
        with self.captureOnCommitCallbacks(execute=True):
            self.assertRedirects(self.client.post(url), my_ads)
            self.assertTrue(all(path.exists() for path in image_paths))
        self.assertFalse(any(path.exists() for path in image_paths))
        self.assertFalse(Advertisement.objects.filter(pk=ad.pk).exists())
        self.assertFalse(AdvertisementImage.objects.filter(advertisement_id=ad.pk).exists())
        self.assertFalse(AdvertisementSpecification.objects.filter(advertisement_id=ad.pk).exists())
        self.assertFalse(Favorite.objects.filter(advertisement_id=ad.pk).exists())
        self.assertContains(self.client.get(my_ads), 'هنوز آگهی‌ای ثبت نکرده‌اید.')
