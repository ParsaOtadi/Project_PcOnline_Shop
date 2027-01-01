from asgiref.sync import async_to_sync, sync_to_async
from channels.testing import WebsocketCommunicator
from django.conf import settings
from django.test import Client, TransactionTestCase, override_settings

from accounts.models import User
from config.asgi import application
from core.models import Advertisement
from .models import Conversation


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
        response = self.client.get(self.url, HTTP_X_CHAT_HISTORY='1')
        self.assertContains(response, 'title="خوانده شد"')
        self.assertContains(response, '✓✓')
        self.assertNotContains(response, 'title="ارسال شد"')
