"""The person's plan of when and where (spec 4.5.7, DECISIONS.md D-084): its sentence, the weekly
invitation's answer and the calendar reminder. A cue, never a charge: nothing checks it."""

import re
from datetime import UTC

from django.utils import timezone

from . import days
from .models import Settings


def plan_text(settings) -> dict | None:
    """The plan as the screens and the calendar say it, or None while the sentence has a gap."""
    if not (settings.plan_cue and settings.plan_action):
        return None
    # "de" joins the article the routine starts with: "o café" becomes "do café".
    cue = re.sub(
        r"^(o|a|os|as)\s", lambda m: f"d{m[1].lower()} ", settings.plan_cue, flags=re.IGNORECASE
    )
    if cue == settings.plan_cue:
        cue = f"de {cue}"
    fallback = settings.plan_fallback.rstrip(".")
    return {
        "sentence": f"Depois {cue}, abro {settings.plan_action.rstrip('.')}.",
        "fallback": fallback and f"Se não der, {fallback}.",
    }


def answer_invitation(owner, *, now=None) -> None:
    """Keep, change or not now: any answer holds the invitation until next week."""
    settings = Settings.load(owner)
    settings.plan_answered_at = now or timezone.now()
    settings.save(update_fields=["plan_answered_at"])


def reminder(owner, *, now=None) -> str | None:
    """The calendar file of the person's plan, or None without a plan or an hour. Writes nothing."""
    settings = Settings.objects.filter(owner=owner).first()
    plan = settings and plan_text(settings)
    if not plan or settings.plan_time is None:
        return None
    return reminder_ics(
        plan,
        settings.plan_time,
        # Stable for the person, so importing the file again replaces the event.
        uid=f"plano-{owner.pk}@athenas",
        first_day=days.day_of(owner, now),
        stamp=now or timezone.now(),
    )


def reminder_ics(plan, at, *, uid, first_day, stamp) -> str:
    """One event a day, at a floating local time, with a display alarm (RFC 5545)."""
    sentence = _escape(plan["sentence"])
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Athenas//Plano//PT-BR",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{stamp.astimezone(UTC):%Y%m%dT%H%M%SZ}",
        # No Z and no TZID: the calendar reads the hour on the device's clock.
        f"DTSTART:{first_day:%Y%m%d}T{at:%H%M%S}",
        "RRULE:FREQ=DAILY",
        f"SUMMARY:{sentence}",
        *([f"DESCRIPTION:{_escape(plan['fallback'])}"] if plan["fallback"] else []),
        "TRANSP:TRANSPARENT",
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{sentence}",
        "TRIGGER:PT0S",
        "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "".join(_fold(line) + "\r\n" for line in lines)


def _escape(text):
    text = re.sub(r"([\\,;])", r"\\\1", text)
    text = re.sub(r"\r\n?|\n", r"\\n", text)
    # The format allows no other control character inside a text.
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text)


def _fold(line):
    """At most 75 octets a line, never cutting a character in two."""
    folded, size = [], 0
    for char in line:
        width = len(char.encode())
        if size + width > 75:
            folded.append("\r\n ")
            size = 1
        folded.append(char)
        size += width
    return "".join(folded)
