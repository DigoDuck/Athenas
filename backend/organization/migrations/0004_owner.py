import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

from organization.owners import assign_owner


def give_to_first_superuser(apps, schema_editor):
    # Rows from before D-046 were Diogo's; NOT NULL comes in the next migration, so the update
    # and the ALTER never share one transaction.
    assign_owner(
        apps, ("organization", "Area"), ("organization", "Track"), ("organization", "Settings")
    )


class Migration(migrations.Migration):
    dependencies = [
        ("organization", "0003_subtopic_completed_at"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="area",
            name="owner",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="settings",
            name="owner",
            field=models.OneToOneField(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="track",
            name="owner",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AlterField(
            model_name="area",
            name="name",
            field=models.CharField(max_length=120, verbose_name="nome"),
        ),
        migrations.AlterField(
            model_name="track",
            name="name",
            field=models.CharField(max_length=120, verbose_name="nome"),
        ),
        migrations.AddConstraint(
            model_name="area",
            constraint=models.UniqueConstraint(
                fields=("owner", "name"),
                name="area_name_unique_per_owner",
                violation_error_message="Já existe uma área com este nome.",
            ),
        ),
        migrations.AddConstraint(
            model_name="track",
            constraint=models.UniqueConstraint(
                fields=("owner", "name"),
                name="track_name_unique_per_owner",
                violation_error_message="Já existe uma trilha com este nome.",
            ),
        ),
        migrations.RunPython(give_to_first_superuser, migrations.RunPython.noop),
    ]
