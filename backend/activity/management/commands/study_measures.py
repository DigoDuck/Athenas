"""Whether missed questions are recovered, and how firm each one is (DECISIONS.md D-076).

Prints Markdown and decides nothing. It runs against use mode's real data, so it only reads, inside
a read-only transaction.
"""

from datetime import date

from content.questions import redo_measures
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from organization.days import day_of


def report(measures, today):
    lines = [
        f"Study measures (D-076), read on {today}. A day counts by its worst answer.",
        "",
        "| Questions | Missed | Right on a later day | Redone, never right | Never redone |",
        "| --- | --- | --- | --- | --- |",
    ]
    for kind, measure in measures.items():
        counts = list(measure["missed"].values())
        lines.append(f"| {kind} | {sum(counts)} | {' | '.join(map(str, counts))} |")
    lines += [
        "",
        "| Questions | 0 right days | 1 right day | 2 right days | 3 or more (firm) |",
        "| --- | --- | --- | --- | --- |",
    ]
    lines += [f"| {k} | {' | '.join(map(str, m['right_days']))} |" for k, m in measures.items()]
    return "\n".join(lines)


class Command(BaseCommand):
    help = "Print the recovered misses and the distinct right days per question. Reads only."

    def add_arguments(self, parser):
        parser.add_argument(
            "--today", type=date.fromisoformat, help="date to read on (default: the person's today)"
        )
        parser.add_argument("--user", help="whose data to read (default: the only account)")

    def handle(self, *args, today=None, user=None, **options):
        accounts = get_user_model().objects.order_by("id")
        owner = accounts.filter(username=user).first() if user else None
        if user and owner is None:
            raise CommandError(f"No account named {user}.")
        if not user:
            if accounts.count() > 1:
                raise CommandError("More than one account: name one with --user.")
            owner = accounts.first()
        today = today or day_of(owner)
        outermost = not connection.in_atomic_block
        with transaction.atomic():
            if outermost:  # inside a test's transaction it would stay read-only after this
                with connection.cursor() as cursor:
                    # One snapshot for every query, as the backup export takes (D-028).
                    cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            measures = redo_measures(owner, today=today)
        self.stdout.write(report(measures, today))
