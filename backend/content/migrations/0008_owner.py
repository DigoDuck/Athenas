import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from organization.owners import assign_owner


def give_to_first_superuser(apps, schema_editor):
    # Rows from before D-046 were Diogo's; NOT NULL comes in the next migration, so the update
    # and the ALTER never share one transaction.
    assign_owner(apps, ("content", "Image"), ("content", "DailyReviewQueue"))


class Migration(migrations.Migration):
    dependencies = [
        ("content", "0007_dailyreviewqueue"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="dailyreviewqueue",
            name="owner",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="image",
            name="owner",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AlterField(
            model_name="dailyreviewqueue",
            name="day",
            field=models.DateField(),
        ),
        migrations.AlterField(
            model_name="image",
            name="name",
            field=models.CharField(max_length=80),
        ),
        migrations.AddConstraint(
            model_name="dailyreviewqueue",
            constraint=models.UniqueConstraint(
                fields=("owner", "day"), name="review_queue_day_per_owner"
            ),
        ),
        migrations.AddConstraint(
            model_name="image",
            constraint=models.UniqueConstraint(
                fields=("owner", "name"), name="image_name_unique_per_owner"
            ),
        ),
        migrations.RunPython(give_to_first_superuser, migrations.RunPython.noop),
    ]
