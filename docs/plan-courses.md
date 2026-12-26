# Pre-built courses and AI generation: plan

Status: proposed, 2026-12-10. Diogo asked for it on 2026-12-10 ("deixar a plataforma mais
semelhante com o Estratégia: cursos pré-montados no site e facilitar a vida do usuário que quer
adicionar os dados do tema ou conceito que está estudando, com textos gerados por IA, questões,
resumos e flashcards"). It is his explicit ok to keep building features before the day 28
verdict. This file fits that ask into the slices of `docs/plan-testers.md` (D-042) and records
the choices in D-045. Where the two plans disagree, this one wins for the slices it names.

Every choice below has a recommended option. Section 7 lists the ones only Diogo can make;
until he answers, slices follow the recommendation.

## 1. What the ask means in Athenas

An exam prep platform like Estratégia sells courses: a syllabus split into topics, and for each
topic theory, a summary, questions and review. Almost every piece already has a home in the
content contract (spec 4.1), so this plan adds very little that is new:

| Diogo asked for | Where it lives today | What is missing |
| --- | --- | --- |
| Texts (theory) | "Ideia central", "Explicação", "Exemplo", "Confusões comuns" | Generating them without leaving the app |
| Summaries | "Resumo para o caderno" and notebook mode (D-036) | Nothing |
| Questions | Open questions under "Prática" (P1, P2...) | Objective questions (T7) |
| Flashcards | "Flashcards" (C1, C2...), pending until approved | A gate that does not bury a whole course in approvals (3.4) |
| Pre-built courses | Nothing: every theme is built by the person | A catalog and a way to copy a course into one's own study |

So the work is three things: a catalog, generation inside the app, and the objective questions
T7 already plans. No new content type.

Mechanics borrowed from those platforms (not their content): a course follows a syllabus topic by
topic, each topic has theory, summary, questions and review, and progress is per topic. Athenas
already has the last three through the Roadmap, completion (D-024) and Py-FSRS.

## 2. Where things stand

- T1 (Railway) is on `main` (#50, D-043). T2 (login) is on `main` (#51, D-044); production needs
  three more host variables before anyone can sign in. T3 (data per person) has not started. Production holds no data.
- Every table still assumes one owner. **T3 remains a prerequisite for anything another person
  sees**, catalog included: until it lands, a course copied into the app lands in the one shared
  dataset.
- The S10 screen "Novo tema" (D-040) writes the request for any AI and imports the pasted answer:
  split, check, create only what is missing, cards pending. The `athenas-tema` skill writes the
  same contract Markdown to `temas/<slug>/` (`tema.json` plus one file per subtopic) and pushes
  it through `scripts/theme.py`. Both share one contract and one checker.
- The backend runs gunicorn with 2 workers and the default 30 second timeout
  (`backend/Dockerfile`). An AI answer of a whole concept takes minutes. This shapes 3.3.

## 3. Decisions (recommended options)

### 3.1 How a course is modeled, given each person has their own data

Recommended: **a course is a versioned folder in the repo, copied into the person's own data when
they start it.**

- `catalog/<slug>/` holds exactly what the `athenas-tema` skill writes today: `tema.json` (area,
  track, concepts in order, subtopics, images with credit) and one contract Markdown per
  subtopic with `origem: claude`. Plus two fields in `tema.json`: `version` and `checked_on`
  (the date the sources were last checked).
- A "Cursos" screen lists the catalog read from those files: name, description, number of
  subtopics, origin "gerado por IA", the sources' check date. Nothing in the catalog is a row of
  anyone's data.
- "Começar este curso" copies it into the signed-in person's data through the import path that
  already exists (the same rules as `import_theme`): their own area, a track named after the
  course, concepts reused by name when they already have one, subtopic text never overwritten,
  cards created as 3.4 decides. The track records the course slug and version, so a later
  "atualizar" can add what the new version has and the copy lacks, with the same never-overwrite
  rule as `theme.py push` without `--replace`.
- Why: banco por pessoa is already decided (plan-testers 3.3). A copy keeps every person's
  history attached to their own rows, so fixing a course never changes text under someone's
  attempts or reviews (spec 3.3: editing never erases history). A course change is a PR with a
  diff Diogo can read. And the import is the most tested path in the app (130 tests in
  `backend/tests/test_theme_import.py`).
- Cost: a copy does not follow later fixes until the person updates; the repo is public, so the
  catalog is public (it is original content, so this is fine, and it is portfolio material);
  images make the repo grow (cap them per course, as D-033 caps each at 512 KB).
- Not recommended: (B) one shared set of course rows plus per-person progress tables. Every
  query then mixes two owners, and a fix to a shared row changes text under each person's
  history. (C) Course rows owned by a "catalog" system user and copied on start. Same copy, but
  edited in the admin with no review diff, and the backup must carry it.

### 3.2 Where course content comes from

Not an option, a rule (D-042 already set it for questions):

- Written by AI (`origem: claude`) from primary sources opened in the run, through the
  `athenas-tema` skill in a cloud thread. That runs on Diogo's Claude subscription, so the
  catalog costs no API credit.
- Never copied, paraphrased page by page or structured from Estratégia, Gran, QConcursos, TEC or
  any other platform: no PDFs, videos, questions, or their topic outlines. Only the mechanics in
  section 1 are borrowed, and not their layout or brand.
- What may be quoted verbatim: laws, decrees, court decisions and other official acts are not
  protected by copyright in Brazil (Lei 9.610/1998, art. 8, IV). For law subjects, the official
  text (planalto.gov.br, the courts' sites) is the strongest source and is cited with its
  article. A course may follow an official exam notice's syllabus ("edital"), for the same
  reason. Textbooks are cited and explained, never copied. This is a cautious reading, not legal
  advice.
- Every course says when its sources were checked (`checked_on`), because laws change and a
  course written from an older text teaches a wrong answer.
- Which course first: not a guess. Plan-testers section 7 already says to ask the three testers
  which exam, which board and what they use today. Recommended: **one pilot course** on the
  subject their exams share (often Língua Portuguesa or Direito Constitucional), at most 12
  subtopics, the skill's limit. More courses only after the testers use the first one.

### 3.3 Generation inside the app: the server calls the API, or the person pastes

Recommended: **both, through one pipeline.**

- "Novo tema" keeps the paste path: free for Diogo, and it serves whoever prefers ChatGPT, Gemini
  or their own Claude. It gains a "Gerar com IA" button: the server sends the request text the
  screen already builds to Claude Opus 5.5 and puts the answer in the same box. The same check,
  preview and import run; nothing is saved before the person confirms, as today.
- The generation runs outside the web request. The button saves a job row (person, kind, the
  request, status, the answer, tokens, cost) and the screen polls it, so the answer survives a
  closed tab ("não perder nada") and gunicorn's 30 s timeout never cuts it. The first version
  runs the job in a thread of the web process; a job left running by a redeploy is marked failed
  with its request kept and a "tentar de novo" button. A separate worker service comes only if
  that happens in real use.
- The call uses the web search and web fetch server tools, so the "Fontes" of generated text are
  pages opened in that run, as the skill requires. Without them the sources would be URLs from
  the model's memory, which breaks "fonte verificável".
- One key, Diogo's, only in the host variable `ANTHROPIC_API_KEY`. A daily quota per person
  (start: 3 theory rounds and 50 objective questions), counted from the job table, and the
  Console's monthly spend limit. The `anthropic` SDK was approved on 2026-10-30 (plan-testers
  section 9, question 3).
- Cost, a rough estimate to replace with the first measured jobs: at US$4 per million input
  tokens and US$20 per million output tokens, one round (one concept, 2 to 4 subtopics, about
  6,000 input and 8,000 to 12,000 output tokens with thinking) is about US$0.20 to 0.30 plus the
  searches and fetched pages. A 12 subtopic course is about 4 rounds, around US$1 to 2.
- Not recommended: (B) paste only. Zero cost, but "facilitar a vida" is exactly the copy and paste
  between two sites. (C) Each person brings their own API key. The testers do not have one, and
  storing other people's secrets is a risk this phase does not need.

### 3.4 "Não tratar texto bem escrito como correto"

One mark everywhere, and a gate per kind of content:

- Theory, summaries and open questions: `origem` on every subtopic, shown on the screen, the
  "Fontes" section with pages opened in the run, and `> [!ia]` callouts for what the sources do
  not back (as today). Open questions show the reference answer only after the attempt (spec).
- Objective questions: T7 as planned. A second call answers without seeing the key; a
  disagreement discards the question. Saved ones show "gerada por IA", their basis and a
  "gabarito errado" report.
- Flashcards, recommended: **two gates by origin.**
  - Cards in a catalog course enter **active**. Before the course PR is opened, every card goes
    through the same blind check as T7 (answer the front without the back, compare); the PR lists
    the disagreements, Diogo reads those, and the course merges only after they are fixed or
    removed. That review happens once, for everyone who takes the course.
  - Cards generated for one person (button or paste) stay **pending, approved one at a time**
    (D-007 and spec 4.3 untouched; still no "approve all").
  - Every card gets "reportar erro", which suspends it for that person and keeps it for review.
  - Why: a 12 subtopic course carries 40 to 60 cards. Making each tester approve them one by one
    is the friction memory flagged on day 1 (63 pending cards) and works against "pouco tempo
    administrando material". The weak point: the gate is only as good as Diogo's reading of the
    flagged list. If the PR is merged unread, only the automatic check stands.
  - Alternatives: (B) pending everywhere, catalog included: no rule changes, each tester approves
    every card. (C) blind check only, no pending anywhere: least friction, weakest guard.

## 4. Slices

Same rules as plan-testers section 4: one slice, one branch, one draft PR; CORE follows
`AGENTS.md`.

| Slice | Type | What | Depends on | Needs from Diogo | Size |
| --- | --- | --- | --- | --- | --- |
| C0 | docs | This plan and D-045 | none | merge | S |
| C1 | CORE | Catalog format (`catalog/<slug>/`, checked by a backend test that runs the same check as `scripts/theme.py check`), the "Cursos" screen, "Começar este curso" copying through the import path, course slug and version on the track, "reportar erro" on cards, catalog cards entering active (if 3.4 holds). A synthetic test course only | T3 | none | M |
| C2 | content | The pilot course, written by the `athenas-tema` skill in a cloud thread, with the card blind check report in the PR | the testers' answer (3.2); C1's format, which can be fixed first in C1's PR | read the flagged cards; merge | M |
| G1 | CORE | "Gerar com IA" in "Novo tema": the AI client (`anthropic` SDK, Opus 5.5, streaming, web tools), the job row and its thread, quota, cost logged per job. Replaces T6 | T3 | `ANTHROPIC_API_KEY` and a spend limit in the Console | M |
| T7 | CORE | As in plan-testers, reusing G1's client and job. Adds "Gerar questões deste subtema", which sends the subtopic's text as context | G1 | none beyond G1 | L |
| C3 | content | Objective questions in catalog courses (one list per subtopic in the course folder), through T7's blind check | T7, C2 | merge | S |

Order: T3, T4, then C1, G1, T7 and C3, with T5 and L1 as before. C2 can be
written while T3 is built, since it only adds files. L1 (the testers' start) waits for T4, T7 and
the pilot course.

Changed on 2026-12-25 (D-059): C2 did not wait for the testers' answer and became two courses of
subjects most exams share, Português and Direito Constitucional; C3 came in the same PR, with one
list per concept instead of per subtopic.

Changed from plan-testers: G1 takes T6's place and comes before T7. It builds the AI client, the
job and the quota on the smaller surface, and it is the "facilitar a vida" Diogo asked for. T7
then adds questions on a client already proven in production.

Left out, on purpose: generating cards or a summary for a subtopic the person wrote by hand (the
import never overwrites text, so this needs its own merge rule; ask for it after use), video,
PDF upload, teachers' comments, ranking, forums, payment, and any course whose content would come
from another platform.

## 5. How each PR is proven

Plan-testers section 5 applies as written: pytest on the container's PostgreSQL 16, ruff and
eslint, CI green, Playwright on the changed flows, and from T1 on a preview environment. Added for
this plan: G1 and T7 never call the real API in tests (the client sits behind one function the
tests replace), and the first real jobs run on a preview with Diogo's key and a spend limit, their
measured cost posted in the PR.

## 6. Risks

1. **Breadth.** The big platforms have hundreds of courses written by teachers. One or two AI
   courses do not compete on volume. Athenas' case is still one place for theory, questions and
   spaced review. Mitigation: one pilot, chosen by the testers, and the reading of plan-testers
   section 7 before more courses.
2. **One error, every copy.** A wrong card or explanation in a catalog course reaches everyone who
   starts it, and copies do not update by themselves. Mitigation: the blind check, the flagged
   list in the PR, "reportar erro", and "atualizar" that adds the fix without touching what was
   studied.
3. **Laws change.** `checked_on` on every course; a course on law is re-checked before each new
   group of testers.
4. **AI cost.** Quota per person per day, the Console limit, the cost logged per job, and no quota
   raised before measuring.
5. **The hypothesis is still untested.** The day 28 verdict did not run; Diogo chose to build. Each
   feature here is a bet that a course and a button bring people back. Mitigation: the testers'
   reading (plan-testers section 7) stays written before anyone starts.
6. **Rules that still say otherwise.** `AGENTS.md`, `CLAUDE.md` and the "Novo tema" screen's own
   comment say no AI call from the app (D-001, D-030). D-042 and D-045 win until Diogo can update
   those files.

## 7. Questions only Diogo answers

Each has a recommended option; slices follow it until he answers.

1. **Course modeling:** files in the repo copied into each person's data (recommended); shared
   rows with per-person progress; rows owned by a system user.
2. **Cards in catalog courses:** active after the blind check and his reading of the flagged ones
   (recommended); pending one by one like any other card; blind check only, everywhere.
   Answered 2026-12-10: Diogo chose the recommended option.
3. **Generation in the app:** a "Gerar com IA" button with his key, a daily quota, and paste kept
   (recommended); paste only; each person's own key.
4. **Pilot course:** one course on the subject the testers' exams share, after asking them
   (recommended); a subject he names now; several courses at once.
