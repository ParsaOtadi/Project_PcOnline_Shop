from concurrent.futures import ThreadPoolExecutor
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from django.db import close_old_connections, connection, transaction
from asgiref.sync import async_to_sync, sync_to_async
from channels.testing import WebsocketCommunicator
from django.conf import settings
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
import re

from accounts.models import User
from config.asgi import application
from core.models import Advertisement
from .models import Conversation, Message


@override_settings(ALLOWED_HOSTS=['localhost', 'testserver'])
class ChatTests(TransactionTestCase):
    def setUp(self):
        self.seller = User.objects.create_user('09120000001')
        self.buyer = User.objects.create_user('09120000002')
        self.ad = Advertisement.objects.create(title='GPU', owner=self.seller, price=1,
                                               status=Advertisement.Status.APPROVED)
        self.start = f'/messages/ad/{self.ad.pk}/'
        self.client.force_login(self.buyer)
        self.client.post(self.start, {'body': 'First'})
        self.room = Conversation.objects.get()
        self.url = f'/messages/{self.room.pk}/'

    def socket(self, client):
        cookie = client.cookies.get(settings.SESSION_COOKIE_NAME)
        headers = [(b'origin', b'http://localhost')]
        if cookie:
            headers.append((b'cookie', cookie.OutputString(attrs=[]).encode()))
        return WebsocketCommunicator(application, f'/ws/chat/{self.room.pk}/', headers=headers)

    def test_live_delivery_and_read_status(self):
        seller = Client()
        seller.force_login(self.seller)
        self.assertEqual(seller.get('/messages/').context['rooms'][0].new_count, 1)

        async def exchange():
            socket = self.socket(seller)
            self.assertTrue((await socket.connect())[0])
            try:
                response = await sync_to_async(self.client.post)(self.url, {'body': 'Second'})
                self.assertEqual(response.status_code, 302)
                self.assertEqual(await socket.receive_from(), 'refresh')
            finally:
                await socket.disconnect()
        async_to_sync(exchange)()
        self.assertContains(seller.get(self.url), 'Second')
        self.assertEqual(seller.get('/messages/').context['rooms'][0].new_count, 0)
        seller.post(self.url, {'body': 'Reply'})
        self.assertEqual(self.client.get('/messages/').context['rooms'][0].new_count, 1)
        self.assertContains(self.client.get(self.url), 'Reply')

    def test_room_is_private(self):
        outsider = Client()
        outsider.force_login(User.objects.create_user('09120000003'))
        self.assertEqual(outsider.get(self.url).status_code, 404)
        self.assertEqual(outsider.post(self.url, {'body': 'Message'}).status_code, 404)

        async def reject():
            socket = self.socket(outsider)
            self.assertFalse((await socket.connect())[0])
            await socket.disconnect()
        async_to_sync(reject)()

    def test_user_notifications_and_unread_count(self):
        seller = Client()
        seller.force_login(self.seller)
        outsider = Client()
        outsider.force_login(User.objects.create_user('09120000003'))
        self.assertEqual(seller.get('/messages/unread-count/').json()['count'], 1)
        self.assertEqual(outsider.get('/messages/unread-count/').json()['count'], 0)

        async def exchange():
            cookie = seller.cookies[settings.SESSION_COOKIE_NAME].OutputString(attrs=[]).encode()
            socket = WebsocketCommunicator(application, '/ws/chat/notifications/', headers=[
                (b'origin', b'http://localhost'), (b'cookie', cookie),
            ])
            self.assertTrue((await socket.connect())[0])
            try:
                await sync_to_async(self.client.post)(self.url, {'body': 'Notification'})
                self.assertEqual(await socket.receive_from(), 'refresh')
                await sync_to_async(seller.get)(self.url)
                self.assertEqual(await socket.receive_from(), 'refresh')
            finally:
                await socket.disconnect()
        async_to_sync(exchange)()
        self.assertEqual(seller.get('/messages/unread-count/').json()['count'], 0)

    def test_read_receipt_updates_sender(self):
        seller = Client()
        seller.force_login(self.seller)
        self.assertContains(self.client.get(self.url), 'title="ارسال شد"')

        async def read_message():
            socket = self.socket(self.client)
            self.assertTrue((await socket.connect())[0])
            try:
                await sync_to_async(seller.get)(self.url)
                self.assertEqual(await socket.receive_from(), 'refresh')
            finally:
                await socket.disconnect()
        async_to_sync(read_message)()
        response = self.client.get(self.url, HTTP_X_CHAT_HISTORY='1').json()
        self.assertIn('title="خوانده شد"', response['html'])
        self.assertIn('✓✓', response['html'])
        self.assertNotIn('title="ارسال شد"', response['html'])


    def test_channel_outage_does_not_fail_save_or_duplicate_retry(self):
        payload = {'body': 'Saved during outage', 'idempotency_key': str(uuid4())}
        with patch('chat.events.get_channel_layer') as get_layer:
            get_layer.return_value.group_send = AsyncMock(side_effect=ConnectionError('offline'))
            with self.assertLogs('chat.events', level='ERROR'):
                response = self.client.post(self.url, payload, follow=True)
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, payload['body'])
            attempts = get_layer.return_value.group_send.call_count
            self.assertEqual(attempts, 3)
            self.assertEqual(self.client.post(self.url, payload).status_code, 302)
            self.assertEqual(get_layer.return_value.group_send.call_count, attempts)
        self.assertEqual(Message.objects.filter(body=payload['body']).count(), 1)

    def test_user_notification_failure_does_not_fail_saved_message(self):
        async def send(group, event):
            if group.startswith('chat.user.'):
                raise ConnectionError('offline')

        with patch('chat.events.get_channel_layer') as get_layer:
            get_layer.return_value.group_send = AsyncMock(side_effect=send)
            with self.assertLogs('chat.events', level='ERROR'):
                response = self.client.post(self.url, {'body': 'Saved'})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Message.objects.filter(body='Saved').exists())

    def test_read_receipts_succeed_without_channel_layer(self):
        seller = Client()
        seller.force_login(self.seller)
        with patch('chat.events.get_channel_layer', return_value=None):
            with self.assertLogs('chat.events', level='ERROR'):
                response = seller.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.room.messages.filter(unread=True).exists())

    def test_first_message_retry_across_start_and_room_urls(self):
        ad = Advertisement.objects.create(title='CPU', owner=self.seller, price=1,
                                         status=Advertisement.Status.APPROVED)
        start = f'/messages/ad/{ad.pk}/'
        payload = {'body': 'Hello', 'idempotency_key': str(uuid4())}
        response = self.client.post(start, payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.post(start, payload).url, response.url)
        self.assertEqual(self.client.post(response.url, payload).url, response.url)
        self.assertEqual(Message.objects.filter(conversation__ad=ad).count(), 1)

    def test_key_reuse_with_different_payload_is_rejected(self):
        key = str(uuid4())
        self.client.post(self.url, {'body': 'Original', 'idempotency_key': key})
        response = self.client.post(self.url, {'body': 'Changed', 'idempotency_key': key})
        self.assertEqual(response.status_code, 409)
        other = Advertisement.objects.create(title='CPU', owner=self.seller, price=1,
                                            status=Advertisement.Status.APPROVED)
        response = self.client.post(f'/messages/ad/{other.pk}/',
                                    {'body': 'Original', 'idempotency_key': key})
        self.assertEqual(response.status_code, 409)
        self.assertFalse(Conversation.objects.filter(ad=other).exists())
        self.assertEqual(Message.objects.filter(idempotency_key=key).count(), 1)

    def test_distinct_keys_allow_identical_messages_and_are_scoped_to_sender(self):
        key = str(uuid4())
        for value in (key, str(uuid4())):
            self.assertEqual(self.client.post(self.url, {
                'body': 'Same body', 'idempotency_key': value,
            }).status_code, 302)
        seller = Client()
        seller.force_login(self.seller)
        self.assertEqual(seller.post(self.url, {
            'body': 'Same body', 'idempotency_key': key,
        }).status_code, 302)
        self.assertEqual(Message.objects.filter(body='Same body').count(), 3)

    def test_header_key_and_invalid_key(self):
        key = str(uuid4())
        for _ in range(2):
            self.assertEqual(self.client.post(self.url, {'body': 'Header'},
                                             HTTP_IDEMPOTENCY_KEY=key).status_code, 302)
        self.assertEqual(Message.objects.filter(body='Header').count(), 1)
        self.assertEqual(self.client.post(self.url, {
            'body': 'Invalid', 'idempotency_key': 'bad-key',
        }).status_code, 400)
        self.assertFalse(Message.objects.filter(body='Invalid').exists())

    def test_form_preserves_key_on_validation_error_and_rotates_after_success(self):
        page = self.client.get(self.url)
        key = str(page.context['idempotency_key'])
        self.assertContains(page, f'name="idempotency_key" value="{key}"')
        response = self.client.post(self.url, {'body': '', 'idempotency_key': key})
        self.assertEqual(str(response.context['idempotency_key']), key)
        response = self.client.post(self.url, {'body': 'Valid', 'idempotency_key': key}, follow=True)
        self.assertNotEqual(str(response.context['idempotency_key']), key)

    def test_notifications_only_publish_after_commit(self):
        with patch('chat.events.get_channel_layer') as get_layer:
            get_layer.return_value.group_send = AsyncMock()
            with transaction.atomic():
                self.client.post(self.url, {'body': 'Committed', 'idempotency_key': str(uuid4())})
                get_layer.assert_not_called()
            self.assertEqual(get_layer.return_value.group_send.call_count, 3)
            get_layer.reset_mock()
            with transaction.atomic():
                self.client.post(self.url, {'body': 'Rolled back', 'idempotency_key': str(uuid4())})
                transaction.set_rollback(True)
            get_layer.assert_not_called()
        self.assertFalse(Message.objects.filter(body='Rolled back').exists())

    def test_concurrent_retries_create_one_message(self):
        if connection.vendor == 'sqlite' and connection.is_in_memory_db():
            self.skipTest('Run with a file-backed test database to test SQLite concurrency.')
        key = str(uuid4())
        clients = [Client(), Client()]
        for client in clients:
            client.force_login(self.buyer)
        url = self.url

        def send(client):
            close_old_connections()
            try:
                return client.post(url, {'body': 'Concurrent', 'idempotency_key': key}).status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(list(pool.map(send, clients)), [302, 302])
        self.assertEqual(Message.objects.filter(idempotency_key=key).count(), 1)


@override_settings(ALLOWED_HOSTS=['localhost', 'testserver'])
class ChatHistoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.seller = User.objects.create_user('09120000011')
        cls.buyer = User.objects.create_user('09120000012')
        cls.ad = Advertisement.objects.create(title='History', owner=cls.seller, price=1,
                                              status=Advertisement.Status.APPROVED)
        cls.room = Conversation.objects.create(ad=cls.ad, buyer=cls.buyer)
        Message.objects.bulk_create([
            Message(conversation=cls.room, sender=cls.buyer, body=f'Message {index:04d}')
            for index in range(135)
        ])
        cls.ids = list(cls.room.messages.order_by('pk').values_list('pk', flat=True))
        cls.url = f'/messages/{cls.room.pk}/'

    def setUp(self):
        self.client.force_login(self.buyer)

    def page(self, **cursor):
        response = self.client.get(self.url, cursor, HTTP_X_CHAT_HISTORY='1')
        self.assertEqual(response.status_code, 200)
        return response.json()

    def message_ids(self, page):
        return [int(value) for value in re.findall(r'data-message="([0-9]+)"', page['html'])]

    def test_initial_page_has_latest_fifty_and_bounded_query(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(self.url)
        self.assertEqual([message.pk for message in response.context['history']], self.ids[-50:])
        self.assertTrue(response.context['has_older'])
        self.assertContains(response, f'href="?before={self.ids[-50]}"')
        self.assertNotContains(response, 'Message 0000')
        selects = [item['sql'] for item in queries if 'SELECT' in item['sql'] and
                   'FROM "chat_message"' in item['sql'] and 'MAX(' not in item['sql']]
        self.assertEqual(len(selects), 1)
        self.assertIn('LIMIT 51', selects[0])
        self.assertNotIn('OFFSET', selects[0])

    def test_backward_pages_cover_history_without_overlap(self):
        page = self.page()
        collected = self.message_ids(page)
        while page['has_more']:
            page = self.page(before=page['first_id'])
            batch = self.message_ids(page)
            self.assertLessEqual(len(batch), 50)
            self.assertEqual(batch, sorted(batch))
            collected = batch + collected
        self.assertEqual(collected, self.ids)
        self.assertEqual(len(set(collected)), len(self.ids))
        page = self.page(before=self.ids[0])
        self.assertEqual(page['html'], '')
        self.assertFalse(page['has_more'])

    def test_forward_pages_include_new_arrivals_without_gaps(self):
        cursor = self.ids[4]
        collected = []
        first = True
        while True:
            page = self.page(after=cursor)
            batch = self.message_ids(page)
            self.assertLessEqual(len(batch), 50)
            collected.extend(batch)
            cursor = page['last_id'] or cursor
            if first:
                new = Message.objects.create(conversation=self.room, sender=self.seller, body='Arrived during catch-up')
                first = False
            if not page['has_more']:
                break
        self.assertEqual(collected, self.ids[5:] + [new.pk])
        empty = self.page(after=cursor)
        self.assertEqual(empty['html'], '')
        self.assertIsNone(empty['last_id'])
        self.assertFalse(empty['has_more'])

    def test_cursor_survives_deleted_anchor(self):
        anchor = self.ids[-50]
        Message.objects.filter(pk=anchor).delete()
        page = self.page(before=anchor)
        self.assertEqual(self.message_ids(page), self.ids[-100:-50])

    def test_empty_incremental_refresh_updates_read_receipt(self):
        seller = Client()
        seller.force_login(self.seller)
        seller.get(self.url)
        page = self.page(after=self.ids[-1])
        self.assertEqual(page['html'], '')
        self.assertEqual(page['read_through'], str(self.ids[-1]))

    def test_catchup_does_not_mark_future_page_read(self):
        self.client.force_login(self.seller)
        page = self.page(after=0)
        self.assertEqual(self.message_ids(page), self.ids[:50])
        self.assertEqual(self.room.messages.filter(unread=True).count(), 85)
        self.assertTrue(self.room.messages.get(pk=self.ids[-1]).unread)

    def test_ajax_send_returns_acknowledgement_without_rendering_history(self):
        payload = {'body': 'AJAX message', 'idempotency_key': str(uuid4())}
        with CaptureQueriesContext(connection) as queries:
            response = self.client.post(self.url, payload, HTTP_X_CHAT_SEND='1')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['url'], self.url)
        self.assertEqual(data['room_id'], str(self.room.pk))
        self.assertNotEqual(data['idempotency_key'], payload['idempotency_key'])
        self.assertNotIn('html', data)
        self.assertFalse(any('LIMIT 51' in item['sql'] for item in queries))
        retry = self.client.post(self.url, payload, HTTP_X_CHAT_SEND='1')
        self.assertEqual(retry.json()['message_id'], data['message_id'])
        self.assertEqual(Message.objects.filter(body='AJAX message').count(), 1)
        invalid = self.client.post(self.url, {'body': ''}, HTTP_X_CHAT_SEND='1')
        self.assertEqual(invalid.status_code, 400)
        self.assertIn('error', invalid.json())

    def test_invalid_cursors_are_rejected(self):
        for cursor in ({'after': '-1'}, {'before': '0'}, {'after': 'abc'},
                       {'after': '1.5'}, {'after': '9223372036854775808'},
                       {'after': '9' * 200}, {'after': ''}, {'after': '۱'},
                       {'after': '1', 'before': '2'}):
            with self.subTest(cursor=cursor):
                self.assertEqual(self.client.get(self.url, cursor,
                                                HTTP_X_CHAT_HISTORY='1').status_code, 400)

    def test_history_endpoint_keeps_conversations_private(self):
        self.client.force_login(User.objects.create_user('09120000013'))
        for cursor in ({'after': 0}, {'before': self.ids[-1]}):
            self.assertEqual(self.client.get(self.url, cursor, HTTP_X_CHAT_HISTORY='1').status_code, 404)

    def test_empty_conversation(self):
        self.room.messages.all().delete()
        page = self.page(after=0)
        self.assertEqual(page['html'], '')
        self.assertFalse(page['has_more'])
        self.assertIsNone(page['read_through'])
        self.assertContains(self.client.get(self.url), 'chat-empty-room')
