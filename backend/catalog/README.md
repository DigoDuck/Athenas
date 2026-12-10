# Course catalog

Each folder here is one pre-built course, listed on the "Cursos" screen (DECISIONS.md D-045,
D-048). Nothing in this folder is anyone's data: "Começar este curso" copies a course into the
signed-in person's own area, track, concepts and subtopics, creating only what they lack and
never writing over a subtopic that already has text.

A course folder holds what the `athenas-tema` skill writes for a theme, `tema.json` and one
contract Markdown per subtopic (spec 4.1) with `origem: claude`, plus three keys in `tema.json`:

| Key | Holds |
| --- | --- |
| `description` | One or two sentences for the course list |
| `version` | A whole number; raise it with every change, so a started copy can be topped up |
| `checked_on` | `YYYY-MM-DD`, the day the sources were last checked; laws change |

The folder name is the course's slug: lowercase letters, digits and `-`, never renamed once
someone started it. Track names are unique across the catalog.

`python scripts/theme.py check backend/catalog/<slug>` checks the files, and
`backend/tests/test_courses.py` runs the same check on every folder here, plus the three keys.

Content rules (D-045): written by AI from primary sources opened in the run; nothing copied from
another platform, not their text, questions or topic outlines; official acts may be quoted. Cards
enter active for whoever starts the course, so the course's PR lists the cards the blind check
flagged, and Diogo reads them before the merge.
