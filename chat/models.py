import jdatetime

from django.conf import settings
from django.db import models
from django.utils import timezone


class Conversation(models.Model):
    ad = models.ForeignKey('core.Advertisement', on_delete=models.CASCADE)
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['ad', 'buyer'], name='one_chat_per_buyer_ad')]


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    idempotency_key = models.UUIDField(null=True, blank=True, editable=False)
    body = models.CharField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
    unread = models.BooleanField(default=True)

    class Meta:
        indexes = [
            models.Index(fields=['conversation', 'id'], name='chat_message_cursor_idx'),
            models.Index(fields=['conversation', 'sender', 'unread', 'id'], name='chat_message_receipt_idx'),
        ]
        constraints = [models.UniqueConstraint(
            fields=['sender', 'idempotency_key'], name='unique_message_sender_key',
        )]

    @property
    def jalali_date(self):
        local_date = timezone.localtime(self.created_at).date()
        date = jdatetime.date.fromgregorian(date=local_date)
        return date.strftime('%Y/%m/%d').translate(str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹'))
