from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('projects', '0064_integration_title'),
        ('tasks', '0040_task_task_area_task_type'),
    ]

    operations = [
        migrations.AddField(
            model_name='issue',
            name='available',
            field=models.BooleanField(
                default=True,
                help_text='Whether the task currently applies to this project.',
                verbose_name='Available',
            ),
        ),
        migrations.AlterField(
            model_name='issue',
            name='task',
            field=models.ForeignKey(
                help_text='The task for this issue.', null=True, on_delete=models.SET_NULL,
                related_name='issues', to='tasks.task', verbose_name='Task',
            ),
        ),
    ]
