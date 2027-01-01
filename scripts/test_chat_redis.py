"""Real Redis integration: two Daphne processes and two authenticated users.

Run: python scripts/test_chat_redis.py --redis-url redis://127.0.0.1:6379/0
Uses an isolated temporary database and unique Redis key prefix.
"""
import argparse
import asyncio
import json
from contextlib import ExitStack
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def configure(database):
    os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
    import django
    from django.conf import settings
    settings.DATABASES['default']['NAME'] = database
    django.setup()


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def wait_for_server(process, port):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError('Daphne exited before accepting connections')
        try:
            with socket.create_connection(('127.0.0.1', port), timeout=0.2):
                return
        except OSError:
            time.sleep(0.05)
    raise TimeoutError('Daphne did not start within 15 seconds')


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def http(port, path, cookie, body=None, headers=None):
    from urllib.error import HTTPError
    request = Request(f'http://127.0.0.1:{port}{path}', data=body,
                      headers={'Cookie': cookie, **(headers or {})})
    try:
        response = build_opener(NoRedirect).open(request, timeout=10)
    except HTTPError as error:
        if error.code != 302:
            raise
        response = error
    with response:
        return response.status, response.read().decode(), response.headers


def csrf_cookie(port, path, session):
    status, html, headers = http(port, path, session)
    assert status == 200, status
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html).group(1)
    csrf = next(value.split(';')[0] for value in headers.get_all('Set-Cookie', [])
                if value.startswith('csrftoken='))
    return session + '; ' + csrf, token


def post(port, path, cookie, token, text, key):
    body = urlencode({'csrfmiddlewaretoken': token, 'body': text,
                      'idempotency_key': key}).encode()
    status, content, _ = http(port, path, cookie, body, {'X-Chat-Send': '1'})
    assert status == 200, status
    return json.loads(content)


async def exchange(ports, room_id, buyer_cookie, seller_cookie):
    from websockets.asyncio.client import connect
    path = f'/messages/{room_id}/'
    buyer_cookie, buyer_token = await asyncio.to_thread(csrf_cookie, ports[0], path, buyer_cookie)
    seller_cookie, seller_token = await asyncio.to_thread(csrf_cookie, ports[1], path, seller_cookie)

    def ws(port, route, cookie):
        return connect(f'ws://127.0.0.1:{port}{route}', origin=f'http://127.0.0.1:{port}',
                       additional_headers={'Cookie': cookie}, proxy=None, open_timeout=10)

    async with (
        ws(ports[0], f'/ws/chat/{room_id}/', buyer_cookie) as buyer_room,
        ws(ports[1], f'/ws/chat/{room_id}/', seller_cookie) as seller_room,
        ws(ports[0], '/ws/chat/notifications/', buyer_cookie) as buyer_notifications,
        ws(ports[1], '/ws/chat/notifications/', seller_cookie) as seller_notifications,
    ):
        async def refreshes():
            for connection in (buyer_room, seller_room, buyer_notifications, seller_notifications):
                assert await asyncio.wait_for(connection.recv(), timeout=5) == 'refresh'

        key = str(uuid4())
        sent = await asyncio.to_thread(post, ports[0], path, buyer_cookie, buyer_token, 'Buyer across workers', key)
        await refreshes()
        # Same POST must neither duplicate the message nor publish another event.
        retried = await asyncio.to_thread(post, ports[0], path, buyer_cookie, buyer_token, 'Buyer across workers', key)
        assert retried['message_id'] == sent['message_id']
        try:
            unexpected = await asyncio.wait_for(seller_room.recv(), timeout=0.3)
        except asyncio.TimeoutError:
            pass
        else:
            raise AssertionError(f'Duplicate request published {unexpected!r}')
        await asyncio.to_thread(post, ports[1], path, seller_cookie, seller_token,
                                'Seller across workers', str(uuid4()))
        await refreshes()
        # Seller reads the buyer message on worker B; worker A must receive the receipt.
        status, content, _ = await asyncio.to_thread(
            http, ports[1], path + '?after=0', seller_cookie, None, {'X-Chat-History': '1'},
        )
        data = json.loads(content)
        assert status == 200 and 'Buyer across workers' in data['html']
        await refreshes()
        status, content, _ = await asyncio.to_thread(
            http, ports[0], path + '?after=' + data['last_id'], buyer_cookie,
            None, {'X-Chat-History': '1'},
        )
        receipt = json.loads(content)
        assert status == 200 and receipt['html'] == ''
        assert receipt['read_through'] == sent['message_id']
        await refreshes()


def run(redis_url):
    from redis import Redis
    from django.core.management import call_command
    from django.db import connections
    prefix = 'pc-shop-test-' + uuid4().hex
    os.environ.update(DEBUG='True', ALLOWED_HOSTS='localhost,127.0.0.1,testserver',
                      SECRET_KEY='integration-test-only', REDIS_URL=redis_url,
                      REDIS_CHANNEL_PREFIX=prefix)
    redis = Redis.from_url(redis_url, socket_connect_timeout=3, socket_timeout=3)
    redis.ping()
    try:
        with TemporaryDirectory(prefix='pc-shop-redis-') as directory, ExitStack() as stack:
            database = str(Path(directory) / 'chat.sqlite3')
            configure(database)
            stack.callback(connections.close_all)
            from accounts.models import User
            from chat.models import Conversation, Message
            from core.models import Advertisement
            from django.test import Client
            from django.conf import settings
            call_command('migrate', verbosity=0, interactive=False)
            buyer = User.objects.create_user('09120000001')
            seller = User.objects.create_user('09120000002')
            ad = Advertisement.objects.create(title='Redis integration', owner=seller, price=1,
                                              status=Advertisement.Status.APPROVED)
            room = Conversation.objects.create(ad=ad, buyer=buyer)
            cookies = []
            for user in (buyer, seller):
                client = Client()
                client.force_login(user)
                cookies.append(f'{settings.SESSION_COOKIE_NAME}={client.cookies[settings.SESSION_COOKIE_NAME].value}')
            ports = [free_port()]
            while len(ports) < 2:
                port = free_port()
                if port not in ports:
                    ports.append(port)
            processes = []
            for index, port in enumerate(ports):
                log = stack.enter_context(open(Path(directory) / f'worker-{index}.log', 'w+', encoding='utf-8'))
                process = subprocess.Popen([sys.executable, str(Path(__file__).resolve()),
                                            '--worker', str(port), '--database', database],
                                           cwd=ROOT, env=os.environ.copy(), stdout=log, stderr=log)
                stack.callback(stop, process)
                processes.append(process)
                wait_for_server(process, port)
            assert processes[0].pid != processes[1].pid
            asyncio.run(exchange(ports, room.pk, *cookies))
            assert Message.objects.filter(conversation=room).count() == 2
            assert not Message.objects.get(body='Buyer across workers').unread
            print('PASS: two users, two WebSocket connections, two independent Daphne processes.')
            print('PASS: bidirectional messages, user notifications, cursor refresh, cross-process read receipts, idempotent retry.')
    finally:
        # Never flush a shared Redis database; remove only this run's unique prefix.
        for key in redis.scan_iter(match=prefix + '*'):
            redis.delete(key)
        redis.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--redis-url', default=os.environ.get('REDIS_URL', 'redis://127.0.0.1:6379/0'))
    parser.add_argument('--worker', type=int, help=argparse.SUPPRESS)
    parser.add_argument('--database', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        configure(args.database)
        from daphne.cli import CommandLineInterface
        CommandLineInterface().run(['-b', '127.0.0.1', '-p', str(args.worker), 'config.asgi:application'])
    else:
        run(args.redis_url)
