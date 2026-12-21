from django.db import migrations


def remove_overlays_content_types(apps, schema_editor):
    # remove the content types (and, via cascade, the permissions) of the removed overlays app
    ContentType = apps.get_model('contenttypes', 'ContentType')
    ContentType.objects.using(schema_editor.connection.alias).filter(app_label='overlays').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0024_alter_role_manager'),
        ('contenttypes', '0002_remove_content_type_name'),
    ]

    operations = [
        # the overlays app was removed in rdmo 3.0.0, but its table was never dropped,
        # since the app (and its migrations) are gone, the cleanup lives here in accounts,
        # because overlays stored per-user state (with a foreign key to the user)
        migrations.RunSQL(
            sql='DROP TABLE IF EXISTS overlays_overlay;',
            reverse_sql=migrations.RunSQL.noop,
        ),
        migrations.RunPython(
            remove_overlays_content_types,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
