"""Each person sees and changes only their own rows (DECISIONS.md D-046).

`owner` sits on the roots (area, track, image, settings, session event, day's review queue); every
other model names its path to the owner in `OWNER`.
"""

import os
from itertools import chain

from django.apps import apps
from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.serializers import serialize, sort_dependencies
from django.db.models import Q
from rest_framework import serializers


def owned(queryset, owner):
    """`queryset` cut to `owner`'s rows; a card reaches its owner by subtopic or by concept."""
    paths = queryset.model.OWNER
    query = Q()
    for path in (paths,) if isinstance(paths, str) else paths:
        query |= Q(**{path: owner})
    return queryset.filter(query)


def owner_export(owner):
    """The backup's JSON cut to `owner`'s rows, without the account ("baixar meus dados")."""
    models = sort_dependencies(
        [(apps.get_app_config(label), None) for label in ("organization", "content", "activity")]
    )
    rows = (owned(model.objects.order_by("pk"), owner) for model in models)
    return serialize("json", chain.from_iterable(rows), indent=2)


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
