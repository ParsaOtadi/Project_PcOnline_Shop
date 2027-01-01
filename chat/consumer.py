from channels.generic.websocket import WebsocketConsumer
from asgiref.sync import async_to_sync
from .views import conversations


class RoomUpdates(WebsocketConsumer):
    def connect(self):
        user = self.scope['user']
        pk = self.scope['url_route']['kwargs']['pk']
        if not user.is_authenticated or not conversations(user).filter(pk=pk).exists():
            self.close()
            return
        self.group = f'room.{pk}'
        async_to_sync(self.channel_layer.group_add)(self.group, self.channel_name)
        self.accept()

    def room_changed(self, event):
        self.send(text_data='refresh')

    def disconnect(self, code):
        if hasattr(self, 'group'):
            async_to_sync(self.channel_layer.group_discard)(self.group, self.channel_name)


class UserUpdates(WebsocketConsumer):
    def connect(self):
        user = self.scope['user']
        if not user.is_authenticated:
            self.close()
            return
        self.group = f'chat.user.{user.pk}'
        async_to_sync(self.channel_layer.group_add)(self.group, self.channel_name)
        self.accept()

    def chat_changed(self, event):
        self.send(text_data='refresh')

    def disconnect(self, code):
        if hasattr(self, 'group'):
            async_to_sync(self.channel_layer.group_discard)(self.group, self.channel_name)
