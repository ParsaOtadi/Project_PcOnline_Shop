from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction


def notify_users(conversation):
    user_ids = {conversation.buyer_id, conversation.ad.owner_id}
    def publish():
        layer = get_channel_layer()
        for user_id in user_ids - {None}:
            async_to_sync(layer.group_send)(f'chat.user.{user_id}', {'type': 'chat.changed'})
    transaction.on_commit(publish)
