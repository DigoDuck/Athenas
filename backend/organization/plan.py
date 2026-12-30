"""The person's plan of when and where (spec 4.5.7, DECISIONS.md D-084): its sentence, the weekly
invitation's answer and the calendar reminder. A cue, never a charge: nothing checks it."""

import re
from datetime import UTC

from django.utils import timezone

from . import days
from .models import Settings


def _bare(text, marks=".,;:"):
    """A typed part without the punctuation the sentence brings, or "" when it has no word."""
    return text.strip().rstrip(marks + " \t") if re.search(r"\w", text) else ""


def _without(lead, text):
    # The screen already says these words, and some people type them again, with a mark or not.
    return re.sub(rf"^{lead}\b[\s,.:;…\u2013\u2014-]*", "", text, flags=re.IGNORECASE)


def cue_of(text) -> str:
    """What follows "Depois": "do café", "de almoçar", "que eu acordar". "" for a gap."""
    cue = _without("depois", _bare(text, ".,;:!?…"))
    link = re.match(r"(de|do|da|dos|das|que|o|a|os|as)(\s+|$)", cue, flags=re.IGNORECASE)
    rest = cue[link.end() :] if link else cue
    if not re.search(r"\w", rest):
        return ""
    word = link[1].lower() if link else "de"
    # "de" joins the article the routine starts with: "o café" becomes "do café".
    return f"{word if word[0] in 'dq' else 'd' + word} {rest}"


def action_of(text) -> str:
    """What follows "abro", keeping a closing mark the person chose. "" for a gap."""
    return _bare(_without("abro", _bare(text)))


def fallback_of(text) -> str:
    """The plan B as a sentence still open: "Se não der, leio uma página". "" when there is none."""
    typed = _bare(text)
    rest = _bare(_without("se não der", typed))
    if not rest:
        return ""
    # Starting with "se", it is the person's whole condition: "Se não der tempo, leio no ônibus".
    if re.match(r"se\b", typed, flags=re.IGNORECASE):
        return typed[0].upper() + typed[1:]
    return f"Se não der, {rest}"


def _closed(text):
    return text if text[-1] in "!?…" else f"{text}."


def plan_text(settings) -> dict | None:
    """The plan as the screens and the calendar say it, or None while the sentence has a gap."""
    cue, action = cue_of(settings.plan_cue), action_of(settings.plan_action)
    if not (cue and action):
        return None
    fallback = fallback_of(settings.plan_fallback)
    return {
        "sentence": _closed(f"Depois {cue}, abro {action}"),
        "fallback": fallback and _closed(fallback),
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
