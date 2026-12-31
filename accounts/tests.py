from datetime import timedelta
from unittest.mock import patch
from django.conf import settings
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from .delivery import DeliveryError, console_sender
from .models import OTPChallenge, OTPRequest, User
from .services import OTPError, request_code, verify_code

PHONE = '+989123456789'
CODE = '01234'

@override_settings(OTP_SENDER='accounts.delivery.console_sender', DEBUG=True)
class AuthenticationTests(TestCase):
    def setUp(self):
        self.url = reverse('accounts:login')
        self.sender = patch('accounts.delivery.console_sender').start()
        self.addCleanup(patch.stopall)
        patch('accounts.services.secrets.randbelow', return_value=1234).start()

    def request_otp(self, phone='۰۹۱۲۳۴۵۶۷۸۹'):
        return self.client.post(self.url, {'action': 'request', 'phone': phone})

    def verify(self, code=CODE):
        return self.client.post(self.url, {'action': 'verify', 'code': code})

    def expire(self):
        OTPChallenge.objects.filter(phone=PHONE).update(expires_at=timezone.now() - timedelta(seconds=1))

    def test_initial_visit_shows_phone_form(self):
        response = self.client.get(self.url)
        self.assertContains(response, 'name="phone"')
        self.assertNotContains(response, 'name="code"')
        self.sender.assert_not_called()

    def test_requested_code_survives_redirect_and_refresh(self):
        self.request_otp()
        for _ in range(2):
            response = self.client.get(self.url)
            self.assertContains(response, 'name="code"')
            self.assertNotContains(response, 'name="phone"')
        self.sender.assert_called_once_with(PHONE, CODE)

    def test_new_login_starts_with_phone_form(self):
        self.request_otp()
        session = self.client.session
        session['auth_next'] = '/?old=1'
        session.save()
        response = self.client.get(self.url, {'start': '1'})
        self.assertContains(response, 'name="phone"')
        self.assertNotContains(response, 'name="code"')
        self.assertNotIn('otp', self.client.session)
        self.assertNotIn('auth_next', self.client.session)
        self.sender.assert_called_once_with(PHONE, CODE)

    def test_new_login_clears_unfinished_signup(self):
        self.request_otp()
        self.verify()
        response = self.client.get(self.url, {'start': '1'})
        self.assertContains(response, 'name="phone"')
        self.assertNotIn('signup', self.client.session)
        self.assertFalse(User.objects.exists())

    def test_new_protected_destination_restarts_phone_step(self):
        self.request_otp()
        response = self.client.get(self.url, {'next': '/?new=1'})
        self.assertContains(response, 'name="phone"')
        self.assertNotIn('otp', self.client.session)
        self.assertEqual(self.client.session['auth_next'], '/?new=1')

    def test_expired_session_returns_to_phone_form(self):
        self.request_otp()
        session = self.client.session
        session['otp'] = {**session['otp'], 'expires': timezone.now().timestamp() - 1}
        session.save()
        response = self.client.get(self.url)
        self.assertContains(response, 'name="phone"')
        self.assertNotContains(response, 'name="code"')
        self.assertNotIn('otp', self.client.session)

    def test_change_phone_returns_to_phone_form(self):
        self.request_otp()
        response = self.client.post(self.url, {'action': 'change'}, follow=True)
        self.assertContains(response, 'name="phone"')
        self.assertNotIn('otp', self.client.session)

    def test_registration(self):
        self.assertRedirects(self.request_otp(), self.url)
        self.sender.assert_called_once_with(PHONE, CODE)
        self.assertNotEqual(OTPChallenge.objects.get().code_hash, CODE)
        self.assertRedirects(self.verify('۰۱۲۳۴'), self.url)
        self.assertFalse(User.objects.exists())
        response = self.client.post(self.url, {'action': 'signup', 'first_name': 'علی', 'last_name': 'رضایی'})
        self.assertRedirects(response, reverse('core:home'))
        user = User.objects.get(phone=PHONE)
        self.assertEqual(user.get_full_name(), 'علی رضایی')
        self.assertFalse(user.has_usable_password())
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_existing_user_and_safe_redirect(self):
        user = User.objects.create_user(PHONE, first_name='علی', last_name='رضایی')
        self.client.get(self.url, {'next': '/?source=login'})
        self.request_otp()
        self.assertRedirects(self.verify(), '/?source=login')
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)
        self.assertEqual(User.objects.count(), 1)

    def test_ajax_login_and_logout_return_navigation_destinations(self):
        user = User.objects.create_user(PHONE)
        self.client.get(self.url, {'next': '/ads/'})
        self.request_otp()
        response = self.client.post(self.url, {'action': 'verify', 'code': CODE}, HTTP_X_LOGIN_AJAX='1')
        self.assertEqual(response.json(), {'redirect': '/ads/'})
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)
        response = self.client.post(reverse('accounts:logout'), HTTP_X_LOGOUT_AJAX='1')
        self.assertEqual(response.json(), {'redirect': reverse('core:home')})
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_removed_destination_falls_back_after_login(self):
        User.objects.create_user(PHONE)
        self.client.get(self.url, {'next': '/chats/'})
        self.request_otp()
        self.assertRedirects(self.verify(), reverse('core:home'))
        self.assertNotIn('auth_next', self.client.session)

    def test_removed_destination_falls_back_after_signup(self):
        self.client.get(self.url, {'next': '/chats/'})
        self.request_otp()
        self.verify()
        response = self.client.post(self.url, {
            'action': 'signup', 'first_name': 'Ali', 'last_name': 'Rezaei',
        })
        self.assertRedirects(response, reverse('core:home'))

    def test_external_redirect_is_rejected(self):
        User.objects.create_user(PHONE)
        self.client.get(self.url, {'next': 'https://example.com'})
        self.request_otp()
        self.assertRedirects(self.verify(), reverse('core:home'))

    def test_wrong_code_and_limit(self):
        self.request_otp()
        for _ in range(settings.OTP_MAX_ATTEMPTS):
            self.assertContains(self.verify('99999'), 'کد وارد شده نادرست است.')
        self.assertEqual(OTPChallenge.objects.get().attempts, settings.OTP_MAX_ATTEMPTS)
        self.assertContains(self.verify(), 'تعداد تلاش‌های مجاز به پایان رسیده است.')

    def test_expired_code(self):
        self.request_otp()
        self.expire()
        self.assertContains(self.verify(), 'زمان اعتبار کد به پایان رسیده است.')

    def test_consumed_code_cannot_be_reused(self):
        self.request_otp()
        challenge = OTPChallenge.objects.get()
        self.verify()
        with self.assertRaises(OTPError):
            verify_code(PHONE, challenge.token, CODE)

    def test_resend_invalidates_previous_code(self):
        self.request_otp()
        old = OTPChallenge.objects.get()
        self.client.post(self.url, {'action': 'resend'})
        self.assertEqual(OTPChallenge.objects.get().token, old.token)
        self.expire()
        with patch('accounts.services.secrets.randbelow', return_value=56789):
            self.client.post(self.url, {'action': 'resend'})
        self.assertNotEqual(OTPChallenge.objects.get().token, old.token)
        with self.assertRaises(OTPError):
            verify_code(PHONE, old.token, CODE)
        self.assertContains(self.verify(CODE), 'کد وارد شده نادرست است.')
        self.assertRedirects(self.verify('56789'), self.url)

    def test_phone_rate_limit(self):
        self.request_otp()
        for _ in range(settings.OTP_PHONE_REQUEST_LIMIT - 1):
            self.expire()
            self.client.post(self.url, {'action': 'resend'})
        self.expire()
        response = self.client.post(self.url, {'action': 'resend'}, follow=True)
        self.assertContains(response, 'تعداد درخواست‌ها بیش از حد مجاز است.')
        self.assertEqual(OTPRequest.objects.count(), settings.OTP_PHONE_REQUEST_LIMIT)

    @override_settings(OTP_IP_REQUEST_LIMIT=1)
    def test_ip_limit(self):
        self.request_otp()
        other = Client()
        response = other.post(self.url, {'action': 'request', 'phone': '09351234567'})
        self.assertContains(response, 'تعداد درخواست‌ها بیش از حد مجاز است.')

    def test_other_session_cannot_verify(self):
        self.request_otp()
        other = Client()
        response = other.post(self.url, {'action': 'verify', 'code': CODE})
        self.assertContains(response, 'درخواست معتبر نیست.')
        self.assertFalse(OTPChallenge.objects.get().consumed)

    def test_invalid_phone_and_signup_bypass(self):
        self.assertContains(self.request_otp('1234'), 'شماره موبایل ایران را به‌درستی وارد کنید.')
        self.client.post(self.url, {'action': 'signup', 'first_name': 'a', 'last_name': 'b'})
        self.assertFalse(User.objects.exists())
        self.assertFalse(OTPChallenge.objects.exists())

    def test_toast_message_and_assets(self):
        response = self.client.get(self.url)
        self.assertContains(response, '/static/dist/toastify.js')
        self.assertContains(response, '/static/js/toast.js')
        response = self.request_otp()
        response = self.client.get(response.url)
        self.assertContains(response, 'data-toast="success"')
        self.assertContains(response, 'data-otp-expires')

    def test_delivery_failure_rolls_back(self):
        self.sender.side_effect = DeliveryError('failure')
        self.assertContains(self.request_otp(), 'ارسال کد فعلاً امکان‌پذیر نیست.')
        self.assertFalse(OTPChallenge.objects.exists())
        self.assertFalse(OTPRequest.objects.exists())

    def test_admin_password_and_normalization(self):
        user = User.objects.create_superuser('09123456789', password='Test-password-123')
        self.assertTrue(user.is_staff)
        self.assertTrue(self.client.login(phone='۰۹۱۲۳۴۵۶۷۸۹', password='Test-password-123'))

    @override_settings(DEBUG=False)
    def test_console_delivery_disabled_in_production(self):
        with self.assertRaises(DeliveryError):
            console_sender(PHONE, CODE)


class ConsoleDeliveryTests(SimpleTestCase):
    @override_settings(DEBUG=True)
    def test_development_code_reaches_console(self):
        from io import StringIO
        import logging
        from unittest.mock import patch

        output = StringIO()
        logger = logging.getLogger('accounts.delivery')
        with patch.object(logger.handlers[0], 'stream', output):
            console_sender(PHONE, CODE)
        self.assertIn(f'[Development OTP] {PHONE}: {CODE}', output.getvalue())

    @override_settings(DEBUG=False)
    def test_production_does_not_log_code(self):
        with self.assertNoLogs('accounts.delivery'):
            with self.assertRaises(DeliveryError):
                console_sender(PHONE, CODE)
