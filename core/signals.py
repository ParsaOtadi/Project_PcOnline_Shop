from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .files import delete_unreferenced_image
from .models import AdvertisementImage


@receiver(post_delete, sender=AdvertisementImage, dispatch_uid='core.cleanup_deleted_image')
def cleanup_deleted_image(sender, instance, using, **kwargs):
    if instance.image.name:
        storage, name = instance.image.storage, instance.image.name

        def cleanup():
            delete_unreferenced_image(storage, name, using)

        transaction.on_commit(cleanup, using=using, robust=True)
