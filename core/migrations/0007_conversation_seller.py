from django.conf import settings
from django.db import migrations, models
from django.db.models import OuterRef, Subquery
import django.db.models.deletion


def assign_sellers(apps, schema_editor):
    rooms = apps.get_model('core', 'Conversation')
    ads = apps.get_model('core', 'Advertisement')
    rooms.objects.update(seller_id=Subquery(ads.objects.filter(pk=OuterRef('ad_id')).values('owner_id')[:1]))


class Migration(migrations.Migration):
    dependencies = [('core', '0006_conversation_chatmessage_and_more')]
    operations = [
        migrations.AddField('conversation', 'seller', models.ForeignKey(
            null=True, on_delete=django.db.models.deletion.CASCADE, related_name='selling_chats', to=settings.AUTH_USER_MODEL)),
        migrations.RunPython(assign_sellers, migrations.RunPython.noop),
        migrations.RemoveConstraint('conversation', 'unique_ad_buyer_chat'),
        migrations.AddConstraint('conversation', models.UniqueConstraint(fields=['ad', 'buyer', 'seller'], name='unique_ad_chat_participants')),
    ]
