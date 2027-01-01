import os

from channels.auth import AuthMiddlewareStack
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator
from django.core.asgi import get_asgi_application
from django.urls import path

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
http_application = get_asgi_application()

from chat.consumer import RoomUpdates, UserUpdates

application = ProtocolTypeRouter({
    'http': http_application,
    'websocket': AllowedHostsOriginValidator(AuthMiddlewareStack(URLRouter([
        path('ws/chat/notifications/', UserUpdates.as_asgi()),
        path('ws/chat/<int:pk>/', RoomUpdates.as_asgi()),
    ]))),
})
