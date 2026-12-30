"""Each person sees and changes only their own rows (DECISIONS.md D-046).

`owner` sits on the roots (area, track, image, settings, session event, session recall, day's review
queue); every other model names its path to the owner in `OWNER`.
"""

import os
from itertools import chain

from django.apps import apps
from django.conf import settings
from django.contrib.admin.models import LogEntry
from django.contrib.auth.hashers import make_password
from django.core.serializers import serialize, sort_dependencies
from django.db import transaction
from django.db.models import Q
from rest_framework import serializers


def owned(queryset, owner):
    """`queryset` cut to `owner`'s rows; a card reaches its owner by subtopic or by concept."""
    if owner is None:
        return queryset.none()  # a card's unused path is null, so None would match every card
    paths = queryset.model.OWNER
    query = Q()
    for path in (paths,) if isinstance(paths, str) else paths:
        query |= Q(**{path: owner})
    return queryset.filter(query)


def _owner_models():
    """Every model that holds someone's data, parents before children."""
    return sort_dependencies(
        [(apps.get_app_config(label), None) for label in ("organization", "content", "activity")]
    )


def owner_export(owner):
    """The backup's JSON cut to `owner`'s rows, without the account ("baixar meus dados")."""
    rows = (owned(model.objects.order_by("pk"), owner) for model in _owner_models())
    return serialize("json", chain.from_iterable(rows), indent=2)


def owner_counts(owner):
    """How many rows `owner` has in each model, for a look before a deletion."""
    counts = {m._meta.label: owned(m.objects.all(), owner).count() for m in _owner_models()}
    return {label: count for label, count in counts.items() if count}


def delete_owner(owner):
    """Deletion on request (LGPD, D-057): every row of `owner`, history included, and the account.

    Children before parents, so `PROTECT` never stops it; each step reaches only `owner`'s rows.
    """
    with transaction.atomic():
        for model in reversed(_owner_models()):
            owned(model.objects.all(), owner).delete()
        # The admin's log of actions would keep the username after the account is gone.
        LogEntry.objects.filter(
            content_type__app_label="auth", content_type__model="user", object_id=owner.pk
        ).delete()
        owner.delete()


class OwnedRelations:
    """A serializer whose ids may only name the signed-in person's rows.

    The owner comes from `context["owner"]` or the request. With neither, no id is accepted, so a
    serializer built without context can still render but never writes across owners.
    """

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get("request")
        owner = self.context.get("owner") or (request and request.user)
        for field in fields.values():
            if isinstance(field, serializers.PrimaryKeyRelatedField) and not field.read_only:
                field.queryset = owned(field.queryset, owner) if owner else field.queryset.none()
        return fields


def migration_owner(apps):
    """Who the rows from before D-046 belong to: the first superuser, made when none exists yet.

    A made account has no password; `ensure_superuser` sets it from the host's variables.
    """
    User = apps.get_model(settings.AUTH_USER_MODEL)
    user = User.objects.filter(is_superuser=True).order_by("id").first()
    if user is None:
        user = User.objects.create(
            username=os.environ.get("DJANGO_SUPERUSER_USERNAME") or "diogo",
            password=make_password(None),
            is_superuser=True,
            is_staff=True,
        )
    return user


def assign_owner(apps, *models):
    """RunPython body: every row of `models` (app label, model name) without owner gets one."""
    rows = [apps.get_model(*model).objects.filter(owner=None) for model in models]
    if any(r.exists() for r in rows):
        owner = migration_owner(apps)
        for r in rows:
            r.update(owner=owner)
