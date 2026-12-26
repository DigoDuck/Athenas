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

A concept in `tema.json` may also have `questions`, the name of a JSON file in the folder with its
objective questions (D-059): a list of objects with the fields of `ObjectiveQuestion` (`format`,
`statement`, `options` and a key from A to E for `choices`, a `C` or `E` key for `true_false`,
`explanation`, `basis`, `board`, `difficulty`). They belong to the concept because the question
bank files a question under its subject. `board` is shown as "Estilo ..." and fills the Banca
filter: use `Cebraspe` for the Certo/Errado items of an exam course, and leave it empty when no
board's style is claimed (D-063). Starting the course adds the statements the person's bank does
not have yet, so reword a statement only to replace a question.

A citation goes after a colon, never before it: the app shows `[1]:` raw, as Markdown reads it as a
link definition.

The folder name is the course's slug: lowercase letters, digits and `-`, never renamed once
someone started it. Track names are unique across the catalog.

`python scripts/theme.py check backend/catalog/<slug>` checks the files, and
`backend/tests/test_courses.py` runs the same check on every folder here, plus the three keys.

Content rules (D-045): written by AI from primary sources opened in the run; nothing copied from
another platform, not their text, questions or topic outlines; official acts may be quoted. Cards
and questions enter active for whoever starts the course, so both go through a blind check (a second
reader answers them without the key), the course's PR lists what it flagged, and Diogo reads that
before the merge.
