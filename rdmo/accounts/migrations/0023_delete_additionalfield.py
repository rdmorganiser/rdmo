from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0022_add_created_updated_to_consent'),
    ]

    operations = [
        migrations.DeleteModel(
            name='AdditionalFieldValue',
        ),
        migrations.DeleteModel(
            name='AdditionalField',
        ),
    ]
