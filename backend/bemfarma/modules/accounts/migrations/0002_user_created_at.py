from django.db import migrations, models


class Migration(migrations.Migration):
    """Adopt the standard timestamps: `date_joined` becomes `created_at` (data preserved)."""

    dependencies = [
        ('accounts', '0001_initial'),
    ]

    operations = [
        migrations.RenameField(model_name='user', old_name='date_joined', new_name='created_at'),
        migrations.AlterField(
            model_name='user', name='created_at', field=models.DateTimeField(auto_now_add=True)
        ),
    ]
