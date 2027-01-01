from datetime import timedelta
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from django.conf import settings
from django.db import connection, transaction
from django.test import Client, SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from .delivery import DeliveryError, DeliveryTimeout, console_sender, http_sender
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
        self.sender.assert_called_once_with(PHONE, CODE, timeout=settings.OTP_SMS_TIMEOUT_SECONDS)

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
        self.sender.assert_called_once_with(PHONE, CODE, timeout=settings.OTP_SMS_TIMEOUT_SECONDS)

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
        self.sender.assert_called_once_with(PHONE, CODE, timeout=settings.OTP_SMS_TIMEOUT_SECONDS)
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

    def test_delivery_failure_preserves_request_and_invalidates_code(self):
        self.sender.side_effect = DeliveryError('failure')
        self.assertContains(self.request_otp(), 'ارسال کد فعلاً امکان‌پذیر نیست.')
        self.assertTrue(OTPChallenge.objects.get().consumed)
        self.assertEqual(OTPRequest.objects.get().delivery_status, OTPRequest.DeliveryStatus.FAILED)
        self.assertNotIn('otp', self.client.session)

    def test_admin_password_and_normalization(self):
        user = User.objects.create_superuser('09123456789', password='Test-password-123')
        self.assertTrue(user.is_staff)
        self.assertTrue(self.client.login(phone='۰۹۱۲۳۴۵۶۷۸۹', password='Test-password-123'))

    @override_settings(DEBUG=False)
    def test_console_delivery_disabled_in_production(self):
        with self.assertRaises(DeliveryError):
            console_sender(PHONE, CODE)


@override_settings(OTP_SENDER='accounts.delivery.console_sender', OTP_SMS_TIMEOUT_SECONDS=2.5)
class OTPDeliveryTests(TransactionTestCase):
    def test_sender_runs_after_commit_with_pending_request(self):
        def send(phone, code, *, timeout):
            self.assertFalse(connection.in_atomic_block)
            self.assertTrue(connection.get_autocommit())
            self.assertEqual(OTPRequest.objects.get().delivery_status, OTPRequest.DeliveryStatus.PENDING)
            self.assertEqual(OTPChallenge.objects.get().phone, PHONE)
            self.assertEqual(timeout, 2.5)

        with patch('accounts.delivery.console_sender', side_effect=send):
            request_code(PHONE, '127.0.0.1')
        self.assertEqual(OTPRequest.objects.get().delivery_status, OTPRequest.DeliveryStatus.SENT)

    @override_settings(OTP_PHONE_REQUEST_LIMIT=2)
    def test_failed_requests_count_toward_phone_limit_and_allow_retry(self):
        with patch('accounts.delivery.console_sender', side_effect=DeliveryError('failure')) as sender:
            for _ in range(2):
                with self.assertRaisesMessage(OTPError, 'ارسال کد فعلاً امکان‌پذیر نیست.'):
                    request_code(PHONE, '127.0.0.1')
            with self.assertRaisesMessage(OTPError, 'تعداد درخواست‌ها بیش از حد مجاز است.'):
                request_code(PHONE, '127.0.0.1')
        self.assertEqual(sender.call_count, 2)
        self.assertEqual(OTPRequest.objects.filter(delivery_status=OTPRequest.DeliveryStatus.FAILED).count(), 2)

    @override_settings(OTP_IP_REQUEST_LIMIT=1)
    def test_failed_request_counts_toward_ip_limit(self):
        with patch('accounts.delivery.console_sender', side_effect=DeliveryError('failure')) as sender:
            with self.assertRaises(OTPError):
                request_code(PHONE, '127.0.0.1')
            with self.assertRaisesMessage(OTPError, 'تعداد درخواست‌ها بیش از حد مجاز است.'):
                request_code('+989351234567', '127.0.0.1')
        self.assertEqual(sender.call_count, 1)
        self.assertEqual(OTPRequest.objects.count(), 1)

    def test_timeout_is_recorded_and_challenge_cannot_be_verified(self):
        for error in (DeliveryTimeout('timeout'), TimeoutError('timeout')):
            with self.subTest(error=type(error).__name__):
                with patch('accounts.delivery.console_sender', side_effect=error):
                    with self.assertRaises(OTPError):
                        request_code(PHONE, None)
                self.assertEqual(OTPRequest.objects.latest('pk').delivery_status, OTPRequest.DeliveryStatus.TIMED_OUT)
                challenge = OTPChallenge.objects.get()
                with self.assertRaises(OTPError):
                    verify_code(PHONE, challenge.token, CODE)

    def test_unexpected_sender_failure_is_recorded(self):
        with patch('accounts.delivery.console_sender', side_effect=RuntimeError('provider failure')):
            with self.assertRaises(OTPError):
                request_code(PHONE, None)
        self.assertEqual(OTPRequest.objects.get().delivery_status, OTPRequest.DeliveryStatus.FAILED)

    def test_late_failure_does_not_invalidate_a_newer_challenge(self):
        import uuid
        new_token = uuid.uuid4()

        def send(*args, **kwargs):
            OTPChallenge.objects.filter(phone=PHONE).update(token=new_token)
            raise DeliveryError('late failure')

        with patch('accounts.delivery.console_sender', side_effect=send):
            with self.assertRaises(OTPError):
                request_code(PHONE, None)
        challenge = OTPChallenge.objects.get()
        self.assertEqual(challenge.token, new_token)
        self.assertFalse(challenge.consumed)
        self.assertGreater(challenge.expires_at, timezone.now())

    def test_enclosing_transaction_is_rejected_before_sending(self):
        with patch('accounts.delivery.console_sender') as sender:
            with transaction.atomic():
                with self.assertRaises(RuntimeError):
                    request_code(PHONE, None)
        sender.assert_not_called()
        self.assertFalse(OTPRequest.objects.exists())


@override_settings(OTP_SMS_URL='https://sms.example.test/send', OTP_SMS_API_KEY='test-key')
class HTTPDeliveryTests(SimpleTestCase):
    def test_timeout_and_payload_are_passed_to_transport(self):
        import json
        with patch('accounts.delivery.urlopen') as transport:
            http_sender(PHONE, CODE, timeout=2.5)
        request = transport.call_args.args[0]
        self.assertEqual(transport.call_args.kwargs, {'timeout': 2.5})
        self.assertEqual(request.full_url, 'https://sms.example.test/send')
        self.assertEqual(request.get_method(), 'POST')
        self.assertEqual(request.get_header('Authorization'), 'Bearer test-key')
        self.assertEqual(json.loads(request.data), {'phone': PHONE, 'code': CODE})
        transport.return_value.__exit__.assert_called_once()

    def test_transport_timeouts_are_normalized(self):
        for error in (TimeoutError(), URLError(TimeoutError())):
            with self.subTest(error=type(error).__name__):
                with patch('accounts.delivery.urlopen', side_effect=error):
                    with self.assertRaises(DeliveryTimeout):
                        http_sender(PHONE, CODE, timeout=2.5)

    def test_provider_errors_are_normalized(self):
        for error in (URLError('offline'), HTTPError('https://sms.example.test', 503, 'unavailable', {}, None)):
            with self.subTest(error=type(error).__name__):
                with patch('accounts.delivery.urlopen', side_effect=error):
                    with self.assertRaises(DeliveryError):
                        http_sender(PHONE, CODE, timeout=2.5)

    def test_invalid_timeout_does_not_contact_provider(self):
        with patch('accounts.delivery.urlopen') as transport:
            for timeout in (0, -1, float('inf'), float('nan')):
                with self.assertRaises(DeliveryError):
                    http_sender(PHONE, CODE, timeout=timeout)
        transport.assert_not_called()

    @override_settings(OTP_SMS_URL='http://sms.example.test/send')
    def test_insecure_gateway_is_rejected(self):
        with patch('accounts.delivery.urlopen') as transport:
            with self.assertRaises(DeliveryError):
                http_sender(PHONE, CODE, timeout=2.5)
        transport.assert_not_called()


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
