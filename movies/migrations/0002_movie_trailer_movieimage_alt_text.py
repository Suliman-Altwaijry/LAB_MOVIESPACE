import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('movies', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='movie',
            name='trailer',
            field=models.FileField(blank=True, upload_to='movies/trailers/', validators=[django.core.validators.FileExtensionValidator(['mp4'])]),
        ),
        migrations.AddField(
            model_name='movieimage',
            name='alt_text',
            field=models.CharField(blank=True, max_length=240, verbose_name='image description'),
        ),
    ]
