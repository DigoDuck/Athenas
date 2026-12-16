from config.auth import access_link
from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin

User = get_user_model()
admin.site.unregister(User)


@admin.register(User)
class AccountAdmin(UserAdmin):
    """Django's user admin plus the first-access link Diogo sends by chat (D-057)."""

    actions = ["make_access_link"]

    @admin.action(description="Gerar link de acesso (vale 2 dias e uma vez só)")
    def make_access_link(self, request, queryset):
        for user in queryset:
            link = access_link(request, user)
            self.message_user(request, f"Link de {user.get_username()}: {link}", messages.SUCCESS)
