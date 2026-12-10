import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from organization.owners import assign_owner


def give_to_first_superuser(apps, schema_editor):
    # Rows from before D-046 were Diogo's; NOT NULL comes in the next migration, so the update
    # and the ALTER never share one transaction.
    assign_owner(apps, ("activity", "SessionEvent"))


class Migration(migrations.Migration):
    dependencies = [
        ("activity", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="sessionevent",
            name="owner",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.RunPython(give_to_first_superuser, migrations.RunPython.noop),
    ]
