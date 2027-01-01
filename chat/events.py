import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction


logger = logging.getLogger(__name__)


def _publish(group, event_type):
    # Notifications are best effort: committed database changes remain successful.
    try:
        layer = get_channel_layer()
        if layer is None:
            raise RuntimeError('No channel layer configured')
        async_to_sync(layer.group_send)(group, {'type': event_type})
    except Exception:
        logger.exception('Chat notification failed for %s', group)


def notify_room(conversation):
    transaction.on_commit(lambda: _publish(f'room.{conversation.pk}', 'room.changed'))


def notify_users(conversation):
    user_ids = {conversation.buyer_id, conversation.ad.owner_id} - {None}

    def publish():
        for user_id in user_ids:
            _publish(f'chat.user.{user_id}', 'chat.changed')

    transaction.on_commit(publish)
