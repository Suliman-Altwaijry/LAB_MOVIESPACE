from django.contrib.auth.management import create_permissions
from django.db import migrations

GROUP_NAME = "Catalog editors"
PERMISSIONS = {
    "movies": ["add_movie", "change_movie", "delete_movie", "delete_review"],
    "actors": ["add_actor", "change_actor", "delete_actor"],
}


def create_group(apps, schema_editor):
    # Django normally adds model permissions after all migrations run; make sure they exist now.
    for app_config in apps.get_app_configs():
        app_config.models_module = True
        create_permissions(app_config, verbosity=0)
        app_config.models_module = None

    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    group, _ = Group.objects.get_or_create(name=GROUP_NAME)
    for app_label, codenames in PERMISSIONS.items():
        group.permissions.add(
            *Permission.objects.filter(content_type__app_label=app_label, codename__in=codenames)
        )


def remove_group(apps, schema_editor):
    apps.get_model("auth", "Group").objects.filter(name=GROUP_NAME).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
        ("actors", "0002_actor_avatar_placeholder_alter_actor_avatar"),
        ("movies", "0007_bookmark"),
    ]

    operations = [migrations.RunPython(create_group, remove_group)]
