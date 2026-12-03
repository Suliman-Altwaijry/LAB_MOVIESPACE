from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('actors', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='actor',
            name='avatar_placeholder',
            field=models.CharField(blank=True, choices=[('', 'Default profile icon'), ('woman', 'Anonymous woman portrait')], default='', max_length=12),
        ),
        migrations.AlterField(
            model_name='actor',
            name='avatar',
            field=models.ImageField(blank=True, upload_to='actors/'),
        ),
    ]
