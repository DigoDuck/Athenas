from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from organization.owners import delete_owner, owner_counts


class Command(BaseCommand):
    help = (
        "Delete one person's data and account, on their request (D-057). Without --confirm it "
        "only lists what would go. Never a superuser."
    )

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--confirm", action="store_true", help="Delete for real.")

    def handle(self, username, confirm, **options):
        user = get_user_model().objects.filter(username=username).first()
        if user is None:
            raise CommandError(f"No account named {username}.")
        if user.is_superuser:
            raise CommandError(f"{username} is a superuser; remove that in the admin first.")
        for label, count in owner_counts(user).items():
            self.stdout.write(f"{label}: {count}")
        if not confirm:
            self.stdout.write("Nothing deleted. Run again with --confirm to delete.")
            return
        delete_owner(user)
        self.stdout.write(f"{username} and their data are deleted.")
