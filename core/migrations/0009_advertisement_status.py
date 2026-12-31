from django.db import migrations, models


def copy_approval_status(apps, schema_editor):
    Advertisement = apps.get_model('core', 'Advertisement')
    Advertisement.objects.using(schema_editor.connection.alias).filter(is_approved=True).update(status='approved')


def restore_approval_status(apps, schema_editor):
    Advertisement = apps.get_model('core', 'Advertisement')
    ads = Advertisement.objects.using(schema_editor.connection.alias)
    ads.filter(status='approved').update(is_approved=True)
    ads.exclude(status='approved').update(is_approved=False)


class Migration(migrations.Migration):
    dependencies = [('core', '0008_remove_chat')]

    operations = [
        migrations.AddField(
            model_name='advertisement',
            name='status',
            field=models.CharField(
                choices=[('pending', 'در انتظار تأیید'), ('approved', 'تأیید شده'), ('rejected', 'رد شده')],
                db_index=True, default='pending', max_length=10, verbose_name='وضعیت آگهی',
            ),
        ),
        migrations.RunPython(copy_approval_status, restore_approval_status),
        migrations.RemoveField(model_name='advertisement', name='is_approved'),
    ]
