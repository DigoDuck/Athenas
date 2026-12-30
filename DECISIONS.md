# Decisions

Decisions that shape Athenas, newest last. Each entry says what was decided, why, and where it
came from. Accepted entries change only through a new entry that supersedes them.

The day 28 verdict (spec section 4.11) is written here as its own entry.

## Accepted

### D-001: Daily study happens only in Athenas

- Date: 2026-10-12. Source: interrogation, decision 1.
- Decision: in the daily routine, studying, practicing and reviewing happen only in Athenas.
  External tools (NotebookLM, Claude) are used only to prepare content.
- Why: the Obsidian system stopped because the tools were spread out.

### D-002: Tool first, portfolio later, standard stack

- Date: 2026-10-12. Source: interrogation, decision 2.
- Decision: build for real use first; portfolio polish only after the first month of use.
  Standard stack with no exceptions: Django 5 + DRF + Py-FSRS, React + Vite, PostgreSQL,
  Docker Compose.
- Why: the hypothesis needs real use before finish work; the stack counts for the job search.

### D-003: v1 has the eight briefing items, each at its minimum, plus session logging

- Date: 2026-10-12. Source: interrogation, decision 3.
- Decision: organization, roadmap, content, study, practice, review, pomodoro and backup, each
  at the minimum listed in spec section 2.1, plus the session event table.
- Why: each item replaces a tool that is outside Athenas today.

### D-004: First-month metrics, written verdict on day 28

- Date: 2026-10-12. Source: interrogation, decision 4.
- Decision: measure the first month; write the verdict on day 28. No stop rule and no freeze.
- Why: without a written consequence, the metric is decoration.
- Note: D-010 defines the window, the unit and the pre-written reading of each result. It keeps
  this entry's "no stop rule and no freeze".

### D-005: Review without pressure: Py-FSRS, daily caps, silent return

- Date: 2026-10-12. Source: interrogation, decision 5; review rules 1 to 7.
- Decision: Py-FSRS scheduling, a daily review cap (20) and a daily new card cap (5), both
  adjustable; only "reviews today" is shown, never overdue totals; overflow is redistributed
  silently; after 3 or more days away, a return session with no mention of the absence;
  ratings Again, Hard, Good; the day follows Bahia time.
- Why: spaced repetition piles up by nature.

### D-006: One Markdown file per subtopic, with fixed labels

- Date: 2026-10-12. Source: interrogation, decision 6; content contract rules 1 to 4.
- Decision: content is one Markdown document per subtopic in the template of spec section 4.1.
  Questions (`P1`...) and cards (`C1`...) have fixed labels that carry their history.
- Why: the same file works as the prompt for NotebookLM and Claude and as the export to the
  vault.

### D-007: Markdown cards enter pending and are approved one by one

- Date: 2026-10-12. Source: interrogation, decision 7; content contract rule 5.
- Decision: cards declared in the Markdown enter as pending, outside the queue. Approval is one
  at a time with keyboard shortcuts, with no "approve all". The new card cap applies to them.
- Why: a card that may have been written by AI goes through Diogo's review before the routine.

### D-008: Desktop only, local, use mode always on, backup to the vault

- Date: 2026-10-12. Source: interrogation, decision 8.
- Decision: runs only on the computer, locally. Use mode is always on (starts with Windows,
  `127.0.0.1` only, no login), its data is separate from dev, and a daily backup goes to the
  vault folder.
- Why: running locally must not become the friction Athenas exists to remove.

### D-009: Athenas does not use ZEUZ

- Date: 2026-10-12. Source: interrogation, decision 9 (ZEUZ DEC-088).
- Decision: Athenas does not integrate with ZEUZ.
- Why: the DEC-087 test found no concrete reason to.

### D-010: Day 28 rule: pre-written reading, no automatic stop

- Date: 2026-10-12. Source: Diogo's choice of "rule A, adjusted" in the day 28 discussion.
- Decision: the verdict on day 28 applies a reading written in advance for each result. There
  is no automatic stop and no freeze, so D-004 stands.
  - Window: 4 blocks of 7 consecutive days from day 1, in Bahia time. Day 1 is the first day
    use mode works with at least one concept registered (to be confirmed when recorded, spec
    `[Q1]`).
  - Unit: a distinct day with at least one completed activity. Several sessions on the same
    day count once.
  - 3 or 4 blocks with 3 or more days of use: success. Move on to the portfolio phase.
  - 2 of 4: neither success nor failure. One single 14-day extension, with no new features.
    Success if both extra blocks meet the bar. If the 2 blocks that met it are the last two of
    the original window, the tie-break leans toward success.
  - 0 or 1 of 4: hypothesis not confirmed. A written diagnosis from the session event table
    comes before any new feature; the next decision is Diogo's.
  - The verdict contains, in this order: numbers per block, features that shipped that month,
    sessions lost to being away from the computer, the reading applied.
- Why: without a written consequence the metric is decoration (D-004), and four weeks of one
  person's data is too small a sample to freeze the project on.
- Completion recording: answered in D-013 (`completed_at`).
- Note: D-016 supersedes the day 1 line. The rest of this entry stands.

### D-011: Redistribute overflow when building the queue, without rewriting due dates

- Date: 2026-10-12. Source: proposal P-01 in the first spec draft, accepted by Diogo.
- Context: review rule 3 says cards due beyond the cap are redistributed silently, lowest
  estimated retention first. This can be done two ways.
- Decision: keep the due date Py-FSRS computed. When the day's queue is built, order due cards
  by current retrievability, ascending, and take up to the cap. Cards left out stay due and
  compete again the next day.
- Why: the stored state stays exactly what Py-FSRS produced, so the future optimizer trains on
  clean data, and there is no batch job that can fail silently. The user sees the same thing
  either way.
- Risk: if Diogo stays under the cap for a long time, a backlog of due cards grows invisibly.
  The UI still never shows it (rule 2), but the support metric "fraction of the day's reviews
  done" must be read against the capped queue, not the backlog.
- Note: the lowest retrievability first order, inside a return session, is superseded by D-078.

### D-012: Repository documents in English

- Date: 2026-10-12. Source: proposal P-02 in the first spec draft, accepted by Diogo.
- Decision: `docs/spec.md`, `DECISIONS.md` and other repo documents are in English, like
  commits and pull requests. Contract text that the app parses (Markdown headings such as
  "Ideia central", the "Resposta de referência" line) and UI copy stay in Portuguese.
- Why: the repo becomes a portfolio piece after the first month (D-002).

### D-013: Answers to the spec's open questions

- Date: 2026-10-12. Source: Diogo accepted the suggestions for Q1 to Q17 in the first spec
  draft.
- Decision: the answers are listed in `docs/spec.md` section 9 and written into the rules they
  affect. The ones that shape the core most:
  - A session event has `completed_at`, empty when the activity is abandoned. Only events with
    it count as sessions (Q1).
  - Completion is suggested for a subtopic when all its blocks were read and one attempt is
    rated right or partial; a concept's status is derived from its subtopics (Q3, Q4).
  - The review cap counts distinct cards per day; a same-day repeat does not use a slot (Q14).
  - The day in Bahia time starts at midnight (Q9).
- Why: the source left these open, and the core acceptance tests depend on them.

### D-014: Text before the first heading is kept as an extra block with an empty heading

- Date: 2026-10-12. Source: parser slice (`backend/content/parser.py`); Diogo asked for it to be
  recorded.
- Context: spec 4.2 says an unknown `##` heading becomes an `extra` block and `[C3]` says content
  is never discarded, but nothing defines text that comes before the first `##`.
- Decision: such text becomes an `extra` block with an empty heading, in first position. Blank
  text creates no block.
- Why: it is the smallest way to honor `[C3]` without a new block kind.
- Risk: re-import identity follows the `P` and `C` labels (spec 4.2.6), not blocks, so an empty
  heading does not collide today. If a later slice matches blocks by heading, this entry has to be
  revisited.

### D-015: A block's read mark lives on the block and survives re-import only for identical text

- Date: 2026-10-12. Source: card approval slice; Diogo chose option A of three.
- Context: spec 4.4.4 suggests completion when all of a subtopic's blocks were read, but does not
  say where "read" is stored. Blocks are rebuilt on every import and have no identity of their own
  (spec 4.2.6), so a read mark cannot follow a block across re-imports by heading: the empty
  heading of D-014 would collide.
- Decision: each block has a nullable `read_at`. On re-import, a new block whose kind, heading and
  body are all identical to an old block that was read takes over that mark. Any other block
  starts unread.
- Why: fixing a typo in one section unmarks only that section, and nothing matches by heading.
  The alternatives were resetting every mark on re-import (any edit erases reading progress) and
  deriving reads from session events (they do not exist yet and would point to rebuilt blocks).
- Risk: two blocks with identical text are interchangeable, so their marks are shared one to one
  in no particular order.

### D-016: Day 1 starts with the first release that passes the M1 gate

- Date: 2026-10-14. Source: proposal P-03 in `docs/plan.md`, accepted by Diogo.
- Context: D-010 set day 1 as the first day use mode works with at least one concept registered,
  marked "to be confirmed when recorded". Under that line, tagging the current skeleton and
  registering a concept would start the 28-day window before the app could run the cycle or
  record session events.
- Decision: day 1 is the first day use mode runs a tag that passes the M1 gate of `docs/plan.md`
  (study, practice, completion rules, review, home screen with the return session, session events
  and backup), with at least one concept registered. Notebook mode, pomodoro and the settings
  screen may ship during the month; the verdict lists them under the features that shipped that
  month. This supersedes only D-010's day 1 line.
- Why: the verdict must judge an app that can run the full cycle, and days of use before session
  events exist cannot be counted.
- Risk: the window starts later, and the features that ship during the month change the app under
  measurement. D-010 already expects that, and the verdict names them.

### D-017: A session event references the subtopic or the question, never a block

- Date: 2026-10-14. Source: proposal P-04 in `docs/plan.md`, accepted by Diogo.
- Context: spec 3.2 says a session event references the activity's subject. Blocks are rebuilt on
  every re-import (D-015) and cascade from `Content`, so a foreign key to `Block` would either be
  deleted by a re-import or block it.
- Decision: events about a subtopic (reading, notebook, explanation) store the `subtopic` as a
  protected foreign key; a reading event also stores `block_order`, an integer. A question event
  stores the `question` as a protected foreign key. A review session event has no subject.
  "Continue where I stopped" reads the latest reading event.
- Why: subtopics and questions keep their identity across re-imports (questions are archived,
  never deleted, spec 4.2.6), so the measurement survives any edit to the content.
- Risk: after a re-import that reorders sections, `block_order` can point at another block than
  the one read; "continue where I stopped" then opens a nearby block, and the metric does not use
  the block. A subtopic with events can no longer be deleted, as one with attempts already can't.

### D-018: Card model for manual cards and the Py-FSRS state

- Date: 2026-10-14. Source: proposal P-05 in `docs/plan.md`, accepted by Diogo.
- Context: `Flashcard` requires a subtopic and has a unique (subtopic, label) constraint, which
  rejects a second manual card with an empty label. Spec 3.2 allows manual cards on a concept
  (Q6) and stores the Py-FSRS state as the library gives it.
- Decision:
  - `origin` is `markdown` or `manual`.
  - `subtopic` and `concept` are both nullable; a check constraint requires exactly one of them,
    and a subtopic for markdown cards.
  - The (subtopic, label) unique constraint applies only to markdown cards.
  - `fsrs_card` stores `Card.to_dict()` as JSON. An indexed `due` column is written from it on
    every rating, and the review queue filters on that column.
  - `ReviewLog.fsrs_log` stores `ReviewLog.to_dict()` as JSON.
- Why: the stored state is exactly what Py-FSRS produced (as D-011 requires) and stays usable by
  the later optimizer, while due cards are still filtered in SQL.
- Risk: `due` duplicates a value inside `fsrs_card`. Both are written by one service function
  only, so they cannot drift apart.

### D-019: Backup runs where the vault folder is reachable, chosen by a spike

- Date: 2026-10-14. Source: proposal P-06 in `docs/plan.md`, accepted by Diogo.
- Context: the vault is on `G:`, a Google Drive virtual drive. A container only sees the host
  folders mounted in the compose file, so `Settings.backup_folder` cannot point a container at a
  new place.
- Decision: before the backup slice, a spike writes a file into the vault folder from a container
  and checks that it reaches Drive. The export is one management command either way.
  - If it works: a `backup` service in the use-mode compose checks every hour and exports when
    the last export is older than 24 h, which also covers the startup catch-up (spec 4.10.3). The
    host folder is set in `.env.use`, and `Settings.backup_folder` is dropped, with spec 3.2
    updated in the same PR.
  - If it does not: a Windows scheduled task on the host runs the same command through
    `docker compose exec`.
  The spike result is added to this entry.
- Spike result (2026-10-14, H2): it does not work. Docker Desktop (WSL 2) shares only `C:` with
  its VM; `G:` is not shared even when Drive is mounted before the engine starts. A `-v` bind of
  a `G:` path does not fail: Docker creates an empty folder on the VM's own disk, the write exits
  0, and nothing reaches the vault. The accented `Núcleo` segment is not the cause, since the same
  test on an accented `C:` folder works.
- Outcome: the scheduled task branch, with one change. `docker compose exec` runs the command
  inside the container, which cannot see `G:` either, so the file reaches the vault from Windows:
  - The use-mode `backend` service bind-mounts a local staging folder on `C:`, outside the repo
    because use mode checks out tags in the same folder. The command writes the exports there
    and applies the 30-day retention.
  - A Windows scheduled task runs every hour: the command through `docker compose exec`, which
    exports only when the last export is older than 24 h (spec 4.10.3), then a copy from the
    staging folder to the vault folder with `robocopy`.
  - Both folder paths live in `.env.use`. `Settings.backup_folder` is dropped, with spec 3.2
    updated in the same PR.
- Why: the folder stays configured, not hard-coded (spec 4.10.2), in the only place the
  container and the task can both honor it. Copying every hour, not only after an export, also
  catches up when Drive was not running at export time.
- Risk: with the scheduled task, backup depends on a Windows setting outside the repo. The
  restore drill before day 1 has to cover that path. A `G:` bind fails silently, so nothing in
  compose mounts `G:`, and the task treats a `robocopy` exit code of 8 or more as a failure.
  Retention must reach the vault without a bare `robocopy /MIR`, which would wipe the vault if the
  path were wrong; S7 picks how.

### D-020: A reading event covers one block, and completing an event is its only change

- Date: 2026-10-15. Source: study reading slice (S1); Diogo accepted the recommended options.
- Context: spec 3.2 gives a session event both `started_at` and `completed_at` in one row, while
  history is create-only. The spec does not say what one reading activity is, where the events
  live, or in which order study shows blocks whose headings are out of contract order.
- Decision:
  - `SessionEvent` lives in its own app, `activity`, with generic endpoints that later slices
    reuse: `POST /api/events/` starts an activity and `POST /api/events/<id>/complete/` finishes
    it. There is no list, update or delete endpoint.
  - Completing sets `ended_at` and `completed_at` once. A second completion answers 409, and an
    `app_opened` event cannot be completed, so it never counts as a session.
  - One reading event per block. Opening a block starts it with `block_order`; marking the block
    read completes it and sets the block's `read_at` (D-015) if it was unset.
  - Study shows blocks in document order, which the template already keeps in contract order.
    Known sections written out of order are not rearranged.
- Why: one event per block makes a day with any finished block a session and gives "continue
  where I stopped" the latest block opened (D-017). Generic endpoints keep practice, review and
  the home screen from adding their own. A separate app keeps this slice's migration apart from
  the card model change in `content` (D-018).
- Risk: a block opened and left without marking it read stays as an event without
  `completed_at`, which the metric reads as abandoned, as spec Q1 intends.
- Note: D-023 makes the read mark conditional on the content not being saved after the event
  started, and corrects the claim that the spec leaves block order open. The rest of this entry
  stands.

### D-021: A practice event spans one answer, and saving the attempt completes it

- Date: 2026-10-16. Source: practice slice (S2).
- Context: spec 4.8.3 says practice offers questions with a reference answer and "explicar com
  minhas palavras", that the reference answer appears only after submitting, and that Diogo then
  rates the attempt. It does not say when a practice activity starts or ends, nor how an attempt
  relates to its event.
- Decision:
  - Opening one question or the explanation starts its event through `POST /api/events/`
    (D-020), `question` with the question or `explanation` with the subtopic.
  - `POST /api/attempts/` takes that event, the text and the self-assessment, creates the
    `Attempt` from the event's subject and completes the event, in one transaction. There is no
    other way to create an attempt and no update or delete.
  - Practice lists only questions that are not archived and have a reference answer. Attempts of
    archived questions stay in the database and out of the screen.
  - The draft (text and whether it was submitted) lives in the browser's `localStorage`, per
    question or per subtopic for the explanation, and is cleared when the attempt is saved.
  - Previous attempts appear after submitting, next to the reference answer, so they do not
    give the answer away before a new one is written.
- Why: an attempt without a completed event would be practice the day 28 metric never sees, and
  two separate calls could leave one without the other. The rating comes after the reveal, so the
  attempt can only be saved once the rating exists.
- Risk: the reference answer travels in the practice payload and only the screen hides it, which
  is enough for a single local user. A draft lives in one browser profile; clearing site data
  loses it, which the server never knew about. Reopening a draft starts a new event and leaves
  the earlier one without `completed_at`, which the metric reads as abandoned, as with reading.

### D-024: Study status changes only through the rules, and a completed subtopic can be reopened

- Date: 2026-10-16. Source: completion rules slice (S3); Diogo chose the options.
- Context: spec 4.4 fixes when a subtopic is suggested complete and how a concept's status is
  derived, and spec 3.2 says study status is set by those rules. The Library still had a manual
  "Status de estudo" select, and the spec does not say whether a subtopic can be completed
  without a suggestion, whether a completion can be undone, where the suggestion appears, or
  what counts in the criteria.
- Decision:
  - Study status is read-only in the API and the Library shows it as a badge. It changes in
    three ways only: opening a block (spec 4.4.5), confirming a suggested completion, and
    reopening a completed subtopic.
  - `POST /api/subtopics/<id>/complete/` completes a subtopic only while it is suggested, and
    answers 409 otherwise. `POST /api/subtopics/<id>/reopen/` moves a completed subtopic back to
    in progress, and answers 409 for any other status.
  - A subtopic is suggested only when it has at least one block, every block has `read_at`
    (D-015), and it has an attempt rated right or partial. Every attempt of the subtopic counts:
    questions and explanations, including attempts of archived questions. The content state
    (`draft` or `ready`) does not matter.
  - A re-import that unmarks a block removes the suggestion until the block is read again, and
    never changes a completed status.
  - A concept's status and a track's next step are computed on every read and never stored.
  - The suggestion appears in Study when the last block is marked read and in Practice when an
    attempt is saved.
  - Completing or reopening touches no card and records no session event.
- Why: a status anyone can set by hand would let the first month's measurement record
  completions the rules never saw. Reopening keeps a mistaken confirmation fixable without
  bringing the select back.
- Risk: a reopened subtopic that still meets the criteria is suggested again right away. Status
  values set by hand before this entry stay as they are; use mode holds no data yet (D-016).
- Note: reading every block as the only way to a suggestion is changed by D-087.
### D-022: How the review queue fills a Bahia day

- Date: 2026-10-16. Source: review scheduling slice (S4); Diogo accepted the recommended options.
- Context: spec 4.6 sets two daily caps, retrievability order for overflow (D-011) and distinct
  cards per day (Q14), but not the initial Py-FSRS state, how the two caps combine, or when a card
  counts as due today.
- Decision:
  - Every card gets a fresh `Card()` when it is created, whatever its approval state, and the
    migration gives one to the cards that already exist. Its `card_id` is the `Flashcard` pk, so
    review logs line up with cards for the later optimizer.
  - New cards count inside the review cap and take their slots first, up to the new card cap,
    in creation order (Markdown order). Due cards fill the remaining slots by retrievability,
    ascending.
  - A card already reviewed is due today when its `due` falls before the next Bahia midnight. A
    card already reviewed today comes back only when its `due` has passed (learning and
    relearning steps) and uses no new slot.
  - "Revisões de hoje: N" counts the new and due cards still to be seen today, not those
    same-day repeats, so it never exceeds the remaining cap.
  - The queue ignores study status: completing a subtopic or a concept keeps its cards in review
    (scenario 25).
- Why: one ceiling of 20 cards keeps the daily load bounded, which is what the habit hypothesis
  needs, and reserving the new card slots keeps a backlog from freezing new material. A day-based
  due date keeps N stable through the day.
- Risk: under a long backlog, the new cards take up to 5 of the 20 slots, so the backlog drains
  more slowly. The UI never shows it (spec 4.6.4).
- Note: new cards taking their slots first is superseded by D-078.
- Note: the day the queue fills is changed by D-083.
### D-023: Reading after D-020: read marks across a re-import, hidden answers, block order

- Date: 2026-10-16. Source: review of the study reading slice (S1) after PR #22; Diogo asked to
  carry on with the implementation. D-021 and D-022 are reserved by slices running in parallel.
- Context: D-020 marks a block read by `block_order` when its reading event is completed. Blocks
  are rebuilt on every import (D-015), so a re-import between opening and completing a block can
  give that position to other text. The reading screen also showed the "Prática" block as written,
  reference answers included. And D-020 said the spec leaves the order of out-of-order sections
  open, while spec 4.8.1 said "contract order".
- Decision:
  - Completing a reading event marks a block read only when the subtopic's content was not saved
    after the event started (`Content.updated_at <= started_at`). The event is still completed
    and still counts as a session. The reading screen fetches the blocks after starting each
    event and shows the read marks the server returns, so the text on screen is never older
    than the event. This supersedes only D-020's read mark line.
  - Reading shows the "Prática" block with its questions and without their reference answers,
    which spec 4.8.3 shows only after an attempt.
  - D-020's document order stands, as Diogo accepted it with the S1 approach. Spec 4.8.1 now says
    so and points here: a document whose known sections are out of contract order is shown as
    written.
- Why: a read mark on text that was never shown would make "all blocks read" (spec 4.4.4) true
  too early; leaving the block unread is what D-015 already does to any changed block. Document
  order keeps `block_order` equal to `Block.order`, which resuming (D-017) depends on.
- Risk: saving identical content also moves `updated_at`, so a block completed across such a save
  stays unread until it is read again.

### D-025: Review screen: keyboard shortcuts, one event per card shown, manual cards

- Date: 2026-10-16. Source: review session slice (S5); the recommended options, under Diogo's
  implementation-first rule. D-026 is reserved for the home screen slice.
- Context: `docs/plan.md` leaves the review shortcuts open. Spec 3.2 lists the review session as
  an activity with no subject (D-017), but does not say what one review activity is or when it
  starts and ends. Spec Q6 allows a manual card on a subtopic or a concept, but not where it is
  created.
- Decision:
  - Shortcuts: Space or Enter shows the answer, then 1 is errei, 2 parcial and 3 acertei, in the
    order of the buttons, and each button shows its key. They work anywhere on the review screen
    except while typing in a field or with Alt, Ctrl or Meta held.
  - One `review_session` event per card shown. Showing a card starts it through
    `POST /api/events/` (D-020). `POST /api/reviews/` takes that event, the card and the rating,
    rates the card through `rate_card` and completes the event in one transaction. The S4
    endpoint `POST /api/flashcards/<id>/rate/` is removed, so no review exists without a
    completed event, as D-021 does for attempts.
  - After each rating the screen asks for the queue again, so a failed card comes back once its
    `due` passes, as a new showing with a new event.
  - Manual cards are created on the review screen through `POST /api/flashcards/`. A concept is
    required and a subtopic optional: with a subtopic the card belongs to it, otherwise to the
    concept (D-018). They are created active, with an empty label and a fresh Py-FSRS card
    (D-022). This slice has no edit or delete for them.
- Why: an event per card has the same grain as reading (one block, D-020) and practice (one
  answer, D-021): rating one card makes the day a session, and a session left halfway keeps what
  was done. The number keys follow Anki, which Diogo used before (spec 1), and sit under one
  hand. Creating cards where they are reviewed keeps the cycle in one place.
- Risk: a card shown and left without a rating stays as an event without `completed_at`, which
  the metric reads as abandoned, as with reading. A full day makes about 20 review events, which
  the metric counts once per day (spec 4.11.2). A card created while another is on screen shows
  up only after the next rating, so the card on screen and its event are never swapped.

### D-026: The home screen records each load, and a return session is a day's first 5 reviews

- Date: 2026-10-16. Source: home slice (S6); recommended options, taken under the implementation
  first rule.
- Context: spec 4.5.2 and 4.7 say what the home screen and the return session show, and Q2 that
  each load of the home screen records `app_opened`. The spec does not say how a load records the
  event, when a return session ends, how its 5 reviews reach the review screen, or which "next
  step" the home screen shows when there are several tracks.
- Decision:
  - The home screen loads through `POST /api/home/`, which records `app_opened` and returns what
    the screen shows in one request. It is a POST because it writes a history row; the screen
    sends it once per load, also under React's StrictMode.
  - A return session is on when at least 3 full Bahia days passed between the last day with a
    session and today. Before the first session ever, there is none. It ends when 5 distinct
    cards were reviewed today, or when an activity other than a card review is completed today
    (reading a block, an attempt). Card reviews end it by count, because each card rated
    completes its own review event (D-025). From then on the normal caps apply, with the reviews
    already done counting toward them (Q15).
  - During a return session the review cap is 5 (or the configured cap, when lower) for the home
    screen's N and for `GET /api/reviews/today/`, so the review screen gets at most 5 cards. New
    cards still take their slots first inside that cap (D-022).
  - The return session shows only "continue where I stopped" and the reviews; the next steps
    are left out, and no text mentions the absence.
  - "Continue where I stopped" is the latest reading event and the block reading resumes at
    (D-017). The next step is shown for each track that has one, with the concept's first
    subtopic not completed, or the Biblioteca when the concept has no subtopic yet.
  - "Início" is the default page.
- Why: one request ties the record to the load, so the Q2 metric cannot miss a load the screen
  showed. The return session is derived from events and review logs on every read, so it needs
  no stored state. One next step per track keeps programming and English both one click away
  without ranking them.
- Risk: reading a block before reviewing ends the return session, and that day's reviews then
  follow the normal cap. With fewer than 5 cards to review, the home screen keeps the return
  layout until another activity is completed that day.
- Note: how a return session picks its cards, new ones first, is superseded by D-078, and what it
  holds back once it has no review left by D-082.
- Note: the day a return session counts is changed by D-083.

### D-028: Backup layout, and how the 30-day retention reaches the vault

- Date: 2026-10-16. Source: backup slice (S7), on top of D-019; the vault side was left to S7.
- Context: D-019 puts the exports in a staging folder on `C:` and copies them to the vault with
  `robocopy`, but rules out a bare `robocopy /MIR`, which would wipe the vault folder if its path
  were wrong. The spec does not fix how an export is laid out either.
- Decision:
  - `python manage.py backup` writes one folder per export, `athenas-<UTC stamp>`, holding
    `data.json` (`dumpdata` of the three apps, the input of `loaddata`) and
    `markdown/<area>/<concept>/<subtopic>.md`, each name `<pk>-<slug>`. The folder is written
    as `.partial` and renamed when complete. It exports when the newest export is older than
    24 h (or with `--force`) and removes staging exports older than 30 days, never the newest.
  - `scripts/backup.py run` copies the staging folder with `robocopy /E`, which never deletes,
    excluding `*.partial` and the log. After a successful copy it deletes, inside the vault
    folder only, the subfolders whose name matches `athenas-<stamp>` exactly and whose stamp is
    older than 30 days, never the newest one. The age comes from the name, not from file dates,
    which Drive may change.
  - The vault folder must already exist: the task never creates it, so a wrong path or an
    unmounted `G:` is logged as a failure. Each run appends to `backup.log` in the staging folder
    and exits non-zero on failure.
  - `scripts/backup.py register` creates the hourly task with `schtasks`, under `pythonw` so no
    window opens. Restore is `flush` and then `loaddata` (README, Backup and restore).
- Why: a delete limited to an exact name pattern inside the configured folder can only remove
  old exports, whatever the path holds. Deriving the age from the name keeps both sides on the
  same 30-day rule.
- Risk: exports dropped into the vault by hand under the same name pattern age out like the
  others. If Drive changes file dates, `robocopy` recopies unchanged files every hour; the log
  then shows an odd copy exit code (1 or 3) on every run, not only after an export.


### D-027: Agent-written tests in `backend/tests/` count as v1 acceptance tests

- Date: 2026-10-17. Source: Diogo picked "Aceitar" on the card "Aceitar os testes do agente em
  backend/tests como critério de pronto da v1?", after the implementation first rule of
  2026-10-16 (`AGENTS.md`, How work flows).
- Context: spec 6.6 and 7 make the core acceptance tests in `tests/acceptance/`, written by
  Diogo, part of v1 done. Since 2026-10-16 the agent writes the core scenario tests in
  `backend/tests/` instead, so scenarios 1 to 15 and 19 to 25 had tests only there, and the
  spec contradicted the `v0.1.0` tag.
- Decision:
  - For v1, a spec section 8 scenario counts as covered when a test named after it passes,
    either in `tests/acceptance/` (Diogo's) or in `backend/tests/` (written by the agent).
    Both run in `make test` and in CI.
  - `docs/acceptance-coverage.md` maps each scenario to its tests. It was checked scenario by
    scenario before the tag, and the missing parts got tests in the same PR.
  - `tests/acceptance/` stays Diogo's: agents never create or edit files there.
- Why: the tag does not wait on Diogo rewriting by hand tests that already pass, and the core
  rules stay under automated tests from day 1.
- Cost: in `backend/tests/` the agent checks its own reading of the spec. The same reading wrote
  the code and the test, so a misread rule passes both and only real use shows it. The coverage
  map lowers that risk, since each test was read against the spec rule and not only its name,
  but it is the same reader. Diogo can still move or rewrite any scenario into
  `tests/acceptance/`; a rule found misread in use gets a fix and a new entry here.

### D-030: Claude Code builds a theme outside the app and saves it through the local API

- Date: 2026-10-17. Source: Diogo asked for Claude to fill a theme's roadmap, contents and
  questions, his only role being to name the theme, and picked "Na v1" on the card "Quando
  colocar a geração de conteúdo pela IA no Athenas?". This is the path the thread "Integração
  com o Claude" recommended. After asking for a screen in the app and for other AIs, he picked
  "Começar já" on the card "Escolher se o dia 1 começa já com o Claude Code ou espera a tela do
  Athenas?". D-029 stays reserved for the day 1 date.
- Context: spec 2.2 keeps integrated AI, automatic generation of activities and structured
  import out of v1, while spec 1 and D-001 already let Claude prepare content outside the app,
  and spec 4.1 makes the Markdown template its prompt. The REST API already creates areas,
  tracks, concepts, steps and subtopics, and saves a subtopic's Markdown through the import the
  screen uses (4.2). Inside the app, the documented path is an API key (Max plans include
  monthly API credits, Pro does not), the `anthropic` package and requests that run for
  minutes. Running Claude Code from the backend on Diogo's own subscription token
  (`claude setup-token`) is a case the Claude Code docs do not cover, and it stops working once
  `--bare`, which ignores that token, becomes the default for `claude -p`, as they announce.
- Decision:
  - The `athenas-tema` skill for Claude Code turns one line (a theme, optionally `: goal`) into
    `temas/<slug>/` (git-ignored): `tema.json` with the area, the track, and its concepts and
    subtopics in study order, plus one contract Markdown per subtopic, written from pages Claude
    opened in that run and listed under Fontes.
  - `scripts/theme.py check` validates the folder with the app's own parser: no errors or
    warnings, the ten headings and no other, state ready, `nivel` set, a URL under Fontes.
    `push` runs the same check, then creates through the existing endpoints only what is
    missing and saves each Markdown. On an instance with no concept it writes nothing without
    `--first`, because the first concept in use mode starts day 1 (D-016). Content that differs
    from what the app holds is re-imported only with `--replace`, which keeps history by label
    (spec 4.2.6).
  - Generated cards enter pending like any Markdown card (D-007, spec 4.3). Neither the skill
    nor the script approves, rejects, edits or deletes anything.
  - The generated Markdown carries `origem: claude` in its frontmatter. The parser ignores the
    key and the raw Markdown keeps it, so the backup and the day 28 verdict can tell generated
    content apart. (Superseded in part by D-032: the parser now reads the key and the app stores
    and shows it.)
  - Day 1 starts with this path, and spec 2.2 stays as it is in this change. A "Novo tema"
    screen follows during the month (S10 in `docs/plan.md`): it builds the request for any AI,
    Gemini Notebook (formerly NotebookLM) included, since that one has no API for personal
    accounts, and imports the pasted answer. S10 brings structured import into v1 and records it
    in its own entry. Calling an AI from the app stays out of v1; a button for it on that screen
    is left for after day 28.
- Why: it needs no API key, no new dependency and no app code, so day 1 waits only for this
  change. Claude Code runs on Diogo's subscription, opens the sources itself and repeats the
  check until every file passes, a loop that a single API call from the backend would have to
  rebuild. The app's parser stays the only gate, so generated content meets the same contract as
  pasted content.
- Risk: until S10, the theme is typed in Claude Code, not in the app. Diogo is learning the
  theme, so he cannot always judge a card when he approves it; the Fontes list and the `[!ia]`
  callouts are how he checks one. A large theme uses a visible part of the plan's usage window,
  and `push` resumes where a run stopped. The month measures studying with generated content,
  which the day 28 verdict states with the features of the month (D-010).

### D-029: Day 1 is 2026-10-17, on release `v0.1.1`

- Date: 2026-10-17. Source: release R1 of `docs/plan.md`, run with Diogo; the date follows from
  D-016.
- Context: D-016 sets day 1 as the first day use mode runs a tag that passes the M1 gate, with at
  least one concept registered. D-010 asks for the date to be recorded when it happens.
- Decision:
  - Day 1 is Saturday 2026-10-17 (Bahia). Use mode runs `v0.1.1` (770aabc: the M1 slices, the
    library and roadmap polish and the theme skill of D-030). `v0.1.0` (ee91aa8) was tagged and
    run the same day with an empty database and was replaced before any concept existed.
  - The first concepts came from `scripts/theme.py push --first` at 14:03 UTC (11:03 Bahia):
    the track "Engenharia de Agentes de IA", 5 concepts, 11 subtopics, 63 cards pending
    approval. Diogo reviewed the same folder on a disposable copy before it was pushed.
  - The D-010 window, in Bahia days: block 1 from 2026-10-17 to 10-23, block 2 from 10-24 to
    10-30, block 3 from 10-31 to 11-06, block 4 from 11-07 to 11-13. Day 28 is 2026-11-13.
  - Use mode runs from a separate checkout on a tag (`Projetos\Athenas-use`), not from the dev
    clone, so dev work never stops it. The hourly backup task points at that checkout, and
    exports reach the vault folder `07 - Assets\Athenas backup`.
- Release checklist (plan section 5), all before day 1:
  - `make lint` and `make test` on 770aabc: "All checks passed!", "101 passed", exit 0.
  - The by-hand step (study, practice and review) ran on a disposable copy of the tag, never in
    use mode, because its first concept would have started day 1 with test data.
  - Restore drill, twice, each on a separate disposable database with the README commands
    (`backup --force`, `flush`, `loaddata`): first with synthetic data on ee91aa8, then with the
    export of the reviewed theme (257 objects). Every table count matched before and after.
- Why: the verdict needs a fixed start, and recording how day 1 began keeps the first theme's
  origin and the checks behind the tag in one place.
- Risk: the first theme was saved before the parser kept `origem: claude` (D-030 says the raw
  Markdown keeps the key, so the origin can be recovered from it). Restore commands with
  `/backup/...` paths fail in Git Bash, which rewrites them; run them from PowerShell.

### D-031: The reading screen renders Markdown in-house and uses the sheet's full width

- Date: 2026-10-17. Source: Diogo, on day 1, reading a generated subtopic: the text showed
  `**` around bold words, and the sheet left half of a wide screen to the background.
- Decision:
  - Text segments render the Markdown subset study content uses: paragraphs with their line
    breaks, `###` headings, lists (nested), quotes as a highlighted card, tables, rules, images
    on their own line with the title or alt text as caption, and inline bold, italic, code,
    links and bare URLs. `frontend/src/ui/Markdown.jsx` builds React elements, so no HTML from
    the text reaches the page; links and images accept only `http(s)` or same-site paths.
  - No Markdown library: the subset is small, and a new production dependency needs Diogo's ok.
    Anything outside the subset shows as plain text, as it did before.
  - On the reading screen the sheet takes the whole width. The text column stays near 70
    characters per line; the extra space holds an outline of the blocks (each one opens that
    block, like Anterior) and, beside the text, the subtopic's sources and a Praticar link.
    Below 1600 px the sources go under the text.
- Why: lines much longer than about 75 characters read worse, so the width goes to navigation
  and support instead of to the text.
- Cost: images in the content are only as good as their source; storing them is the job of the
  content format, not of this screen. Practice and review still show their text as plain text.

### D-032: The app keeps and shows who wrote a subtopic's text

- Date: 2026-10-17. Source: the project goal Diogo updated on 2026-10-17 says agent-generated
  content carries `origem: claude`, Markdown cards stay pending until he approves them, and AI
  text never passes as correct because it reads well. D-030 left the key only in the raw
  Markdown, so the app showed a generated card exactly like one he pasted himself.
- Decision:
  - The frontmatter key `origem` (spec 4.1) is optional. The parser reads it lowercased and
    `Content.generated_by` stores it; no key means Diogo's own text and stores empty. A value
    over 30 characters is cut, with a warning, never dropped, so generated text never turns
    into Diogo's by accident.
  - The origin belongs to the document, not to each question or card, and follows the last
    save: re-importing without the key claims the text as Diogo's. Questions and cards read it
    from their subtopic's content.
  - `Flashcard.origin` keeps meaning how a card entered (`markdown` or `manual`); it is not
    reused for who wrote it.
  - The app shows a "Gerado por <origem>" badge in the import preview, above the pending card
    being approved, at the top of the reading, and next to the reference answer in practice.
  - `scripts/theme.py check` fails a file without `origem`, so the skill cannot push unmarked
    content.
  - The migration fills `generated_by` from the raw Markdown already saved, which keeps its
    frontmatter verbatim, so content pushed before this change is recovered. It writes only
    that column.
- Why: the mark sits where Diogo judges the text (approving a card, comparing an attempt with
  the reference answer), and one field on `Content` covers questions and cards without a
  migration on history tables. The same field serves S10's other AIs (`origem: gemini`).
- Cost: a suspended card or an archived question keeps showing its subtopic's current origin,
  not the one of the text it held when it left the Markdown. History of past origins is not
  kept, the same way past Markdown versions are not.

### D-033: Images in a subtopic live in the database, cited by name and credited

- Date: 2026-10-17. Source: Diogo, on day 1, asked that concepts come with images that help
  explain them, as a chat assistant shows them, instead of plain text only. The project goal
  says AI-made content never passes as correct because it looks good.
- Decision:
  - Two kinds of image. A diagram an AI drew (an SVG by hand, for a process or an
    architecture) carries `generated_by: claude` and the D-032 badge under it. A real picture
    comes from Wikimedia Commons with its page, author and license (public domain, CC0, CC BY
    or CC BY-SA); `scripts/theme.py download` fetches only from Wikimedia.
  - The bytes live in the database (`Image`, one row per unique name), not in files beside it:
    the app works offline, nothing is hotlinked, and the daily export (`dumpdata`, D-028)
    carries and restores them with no change to the backup or the restore. An image over
    512 KB is refused, and the type comes from the bytes (PNG, JPEG, GIF, WebP, SVG), never
    from the client.
  - The Markdown cites an image with a line of its own,
    `![legenda](/api/images/<nome>/ "título opcional")`, the syntax D-031's renderer already
    shows. The reading API cuts that line into an `image` segment with the caption and the
    credit, kept with the image so the text can never leave it out. A name with no stored
    image warns in the preview and shows only its caption.
  - The image is served with `Content-Security-Policy: default-src 'none'` and `nosniff`, so an
    SVG opened on its own runs no script and fetches nothing.
  - D-015's read mark compares a block's body without its image lines and blank lines.
    Adding images to a theme Diogo is already reading keeps his read marks and his position,
    since block order does not change. Any other text change still unmarks the block.
  - Images reach the app through `PUT /api/images/<nome>/` (JSON, base64), which
    `scripts/theme.py push` calls only for images the app lacks, or all of them with
    `--replace`. There is no upload screen in v1.
- Why: the database keeps backup and restore as they are, which the restore drill already
  covers. Files beside it would need a volume, a copy step in `scripts/backup.py` and a new
  restore drill. Credit stored with the image follows it to every text that cites it.
- Cost: every daily export repeats every image as base64. Measured on a dev export: three 960px
  Commons photos and one diagram added 540 KB (6 KB without them). A theme with ten photos adds
  about 2 MB per export, about 60 MB across the 30 exports the vault keeps. If that grows too
  much, the fix is writing images once into a shared folder of the export, not changing the
  Markdown. Images are not versioned: replacing one changes it in every text that cites it.

### D-034: Início, Roadmap, reading and Revisões follow Diogo's new mockups

- Date: 2026-10-17. Source: Diogo sent four mockups (Início, Roadmap, a subtopic's reading,
  Revisões) as the new design to implement. The project goal puts stability first during the
  month of use, so the screens change and the data and endpoints do not.
- Decision:
  - Início and Roadmap each sit on a sunset panorama from Diogo's frontend kit (`home-sunset`,
    `roadmap-sunset`, with 1280px copies up to 1440px windows), which runs under the navigation
    and fades to marble on the left. The opening lines sit on that light side and the rest on
    one opaque board. The out-of-focus bushes at the bottom right are cut from the same
    photograph into a full-size transparent layer drawn in front of the page, so they overlap
    the board as in the mockups; menus still open above them. Every other screen is plain
    marble with the kit's faint olive-leaf shadow in the top corner, behind the navigation only:
    the garden scene, its sheet and the old `home.webp` are removed.
    The board is drawn as a marble slab, as in the mockups: its top right corner steps down
    into a band that runs off the right edge of the window, and its thickness shows under it
    (CSS only: a pseudo-element with concave fillets and solid offset shadows, no image).
  - Roadmap picks the track with a select instead of tabs and shows the track as a numbered line
    on the board. Moving and removing a step, adding a concept and removing the track move into
    small menus (`Popover`); "Criar trilha" is the existing form.
  - Reading: "Bloco anterior" and "Próximo bloco" open a block without marking it read, as the
    outline already did. The sheet's own button marks the block read and opens the next one; on
    a block already read it says "Confirmar releitura". The outline becomes the block picker. The
    support column holds Praticar, the subtopic's "Marcado para revisar" flag (the same
    `review_needed` the Biblioteca edits, saved through `PATCH /api/subtopics/<id>/`, the box
    changing only after the save) and the sources. This replaces D-031's layout (outline at the
    left, sources and Praticar at the right).
  - Paragraphs in study text flow: lines wrapped in the Markdown source join with a space, as
    in CommonMark, and a line ending in two spaces or a backslash keeps its break. This
    replaces D-031's "paragraphs with their line breaks", which broke every hard-wrapped
    paragraph mid-sentence. Sources are lists in the contract, so they keep one per line.
  - Revisões keeps the manual card form behind a "Novo cartão" button, and the empty state
    sends back to Início.
  - The visual scale follows the mockups, not the v1 guide: type is larger and grows with the
    window (study text 18 to 24px, UI 16 to 18px), titles are near black and the opening
    lines, page titles and the open block use Cormorant Garamond 700 (a second weight file of
    the same family). Study text, the navigation and the breadcrumb links are navy ink; the
    primary action and the current page are forest green; the navigation line, its rings and
    the open block's tab are copper; the current crumb and the next block are rust. Button
    labels are regular weight, the owl emblem is copper, and the success and info tints are
    more saturated. Every text pair stays at 4.5:1 or more (`tokens.css` lists each ratio).
  - "Praticar este subtema" stays a link with a chevron to the right; the mockup draws it as a
    disclosure, but nothing would open under it.
  - Left out of the mockups: the "Objetivo" bookmark at the top right of Início (no function
    behind it yet), the leaf shadow on the internal screens and the new landscape on Início and
    Roadmap (neither file is in the repo; the current panorama stands in).
- Why: one screen per daily action, with the next step as the largest thing on it, is what the
  mockups ask for and what "começar e retomar sem esforço" needs.
- Cost: a long track scrolls sideways on the board. Text on the panorama depends on the fade:
  a new landscape needs a light left side, or its opening lines need a panel.
- Note: the "Left out" item on the leaf shadow and the new landscape, and the sideways scroll
  in "Cost", are out of date; D-035 records what shipped.

### D-035: What D-034 shipped beyond its own text

- Date: 2026-10-21. Source: the last commits of PR #41 changed D-034's text after review, but
  the PR was merged before that change reached it.
- Decision:
  - D-034 shipped with the kit's sunset panoramas on Início and Roadmap and the kit's leaf
    shadow on the internal screens; neither is left out.
  - A long track wraps to a second row on the board instead of scrolling sideways, so the step
    menus are never clipped.
  - Where the board meets the bushes, the leaves are matted from the approved mockups, and on
    Início the marble cap is cut along its own outline, so both stand in front of the board;
    that layer casts a soft shadow on it. Roadmap's board fits one window from 1440x900 up, and
    at the mockup's 1672x941 its bottom line falls where the mockup has it.
- Why: D-034 is the record of the new design, and it should describe what the app does.
- Cost: the foreground layers match the mockups exactly only at 1672x941 and follow the
  photograph, not the board, at other widths; a board that changes height moves its bottom
  line away from the cut.

### D-036: Notebook mode is a screen of its own that records one notebook event

- Date: 2026-10-21. Source: slice S8 of `docs/plan.md`; spec 4.8.2 and Q16 fix which blocks
  notebook mode shows and that it ends with one practice prompt, but not which prompt, where
  it opens, or when its event counts.
- Decision:
  - Notebook mode is `#/caderno/<subtopic>`, opened from "Modo caderno" in the reading screen's
    "Apoio ao estudo". It shows Objetivo, Ideia central, Exemplo and Resumo para o caderno on
    one sheet, in that order whatever their order in the document. A block missing or without
    text is left out and named in one line under the sheet. Printing drops the navigation, the
    breadcrumb and the buttons (`docs/design-system.md` section 5) but keeps the title and the
    origin badge, and wraps long code lines instead of cutting them. The sheet follows the
    contract order on purpose; reading keeps the document order (D-020, D-023).
  - The prompt is one of the questions Practice offers (not archived, with a reference
    answer), in Practice's order, one place further on each completed notebook event on the
    subtopic, wrapping around. It depends only on how many copies were made, never on how
    earlier answers went, so it is not a history-based recommendation (spec 2.2). A subtopic
    with no such question gets "explain in my words". The reference answer is never sent to
    this screen; comparing happens in Practice.
  - Opening the screen starts a `notebook` event on the subtopic (D-017), unless there is
    nothing to show. "Copiei para o caderno" completes it, so only a finished copy counts as a
    session day (spec 4.11.2) and, like any other activity, ends a return session (D-026).
    Leaving without it abandons the event, as in reading.
  - Notebook mode does not open blocks: it marks nothing read and does not move the subtopic to
    in progress (spec 4.4.5 ties that to opening a block).
- Why: rotating the question makes copying a subtopic again a new check of what stayed, not a
  repeat of P1, even when every answer stays on paper. Completing on an explicit button keeps a
  glance at the screen out of the measurement, the same rule reading and practice follow.
- Cost: the answer written on paper leaves no attempt in the app; it reaches the history only
  if Diogo also answers in Practice. A subtopic worked only in notebook mode stays not started,
  so the Roadmap keeps it as the next step, it is never suggested complete (D-024 needs every
  block read) and "continue where I stopped" ignores it (it reads reading events only).
  Reloading the screen abandons its event and opens another. D-035 is reserved by a slice
  running in parallel.

### D-037: Configurações edits the Settings row, and the pomodoro lives in the navigation

- Date: 2026-10-21. Source: slice S9 of `docs/plan.md` (M2). Spec 3.2 lists the settings and
  spec 4.9 the pomodoro, but neither says where they live, what values are accepted or what
  happens when a phase ends. D-035, D-036, D-038 and D-039 are held by the other M2 slices
  opened the same day.
- Decision:
  - "Configurações" is the secondary item at the foot of the navigation (design system 4) and
    opens `#/configuracoes`: one form with the review cap, the new card cap, the desired
    retention as a whole percentage and the two pomodoro durations, saved by one "Salvar"
    through the existing `PATCH /api/settings/`. "Configurações salvas." appears only after
    the answer; a refused save marks each field with the API's message and moves the focus to
    the first one.
  - The API takes a review cap from 1 to 200, a new card cap from 0 to 200 and never above the
    review cap (new cards take their slots inside it, D-022, so a larger number would do
    nothing), a desired retention from 0.70 to 0.97, a focus from 1 to 180 minutes and a break
    from 1 to 60, each refused with "Use um valor entre ..." in the field. Above 0.97 the
    number of reviews grows very fast; below 0.70 more than 30% of the cards would be
    forgotten by their review. The model's wider bounds stay, so no migration. A new card cap
    of 0 stops new cards; a review cap of 0 is refused, since it would empty the queue with no
    word on the screen. The cap rules themselves (spec 4.6, D-022, D-026) do not change: the
    queue reads the new value on its next build, so scenario 9 holds, and the return session
    keeps its 5.
  - A new desired retention counts from each card's next rating. Stored due dates are never
    rewritten (D-011), and the queue's order does not depend on it (retrievability does not).
  - The pomodoro sits in the navigation, above Configurações: "Iniciar foco", then the phase
    and the time left with "Parar", one button that keeps the focus when its label changes.
    The durations are read at each start, so a change counts from the next focus. When the
    focus ends its break starts on its own, and when the break ends the timer stops; there is
    no loop, pause or count of rounds. Each end gives one notice in the bottom right corner,
    in a live region, that never takes the focus and stays until closed or replaced: "Fim do
    foco. Pausa de N min." and "Fim da pausa.", which is also the notice when a sleep skipped
    the whole break. No sound and no browser notification. A button in the navigation leaves
    the folded menu open; only a link closes it.
  - The timer is an end time in `localStorage`, so it survives a reload or a closed tab and
    stays right in a background tab. A phase that ended while the app was closed settles with
    no notice: a running break shows as a break, and a timer whose break also passed is gone.
    Open tabs share it: a start or a stop in one shows in the others, and each tab gives its
    own notice when a phase ends.
  - On the screens without a panorama (reading, practice, reviews and the rest) the page always
    keeps room at its end for the notice, so the last action can be scrolled out from under it
    and the page never jumps when a notice comes or goes.
  - The pomodoro records no `SessionEvent`: it is not a study activity (spec 3.1, Activity) and
    the day 28 metric does not read it.
  - Over the panoramas of Início and Roadmap the foot of the navigation sits on the board's
    color, so its text never lies on the photograph (design system 6).
- Why: spec 4.9 asks for a timer that never blocks studying and never competes with the
  content; the navigation is beside every screen and outside the content, and a notice that
  does not take the focus leaves the reading or the answer where it was. Bounds on the caps
  catch a typo (2000 instead of 20) before it fills a day.
- Cost: with the window under 1200 px the navigation folds behind "Menu", so the time left is
  hidden until it opens; the notice still shows. Until it is closed, the notice covers what
  sits in the bottom right corner of the window: on a study screen that can be scrolled away,
  on Início and Roadmap it cannot. The study screens end with about 90 px of empty space, so a
  page that just fit the window now scrolls a little.

### D-038: The day 28 metric is a read-only command, and the 2 of 4 tie-break needs one extra block

- Date: 2026-10-21. Source: M3 of `docs/plan.md`, built on day 5 so the reading is fixed before
  any number is seen. Diogo chose the tie-break below over "skip the extension" and "flag only";
  the agent took the recommended options for the rest.
- Context: D-010 fixes the window, the unit and the reading, and D-029 fixes day 1. It does not
  say what "the tie-break leans toward success" changes, when a block counts as decided, or how
  the numbers are read without touching use mode's data.
- Decision:
  - `python manage.py day28 [--today YYYY-MM-DD]` prints, as Markdown for the verdict entry and
    in D-010's order, the blocks with their days of use, the blocks that met the bar, the
    support metrics, a placeholder for each item written by hand, and the reading. `--today`
    reads as of that date, ignoring later days of use. It reads inside one read-only
    transaction, so a bug cannot write to use mode.
  - A day of use is a Bahia date with at least one event that has `completed_at`, of any kind
    (`session_days`, the same set the return session reads). Days before day 1 or after the
    window do not count.
  - A block is met with 3 days of use, missed when its days of use plus the days left (today
    included) cannot reach 3, and open otherwise. The reading is printed as soon as open blocks
    can no longer change it, and stays "not decided yet" until then.
  - 2 of 4 opens blocks 5 (2026-11-14 to 11-20) and 6 (11-21 to 11-27). Both met is success. When
    the two blocks met were 3 and 4, one met extension block is enough: that is how the tie-break
    leans toward success. Anything less is "hypothesis not confirmed", as D-010's line below it.
  - Not computed: the sessions lost to being away from the computer and the features of the
    month, written by hand (D-010).
  - The support metrics of spec 4.11.3 (D-041) cover the closed Bahia days of the window: day 1
    to the earlier of its last day (day 28, or block 6 once the extension opens) and the day
    before the read date. They inform the verdict and decide nothing.
- Why: a reading the script applies cannot be bent after the numbers are known, which is the
  bias D-010 guards against. With the tie-break, "blocks 3, 4 and one extension block" is 3 of
  the last 4 blocks, the same bar as the original window.
- Risk: read on 2026-11-13 itself, block 4 can still be open; run it on 11-14 or later for the
  verdict.

### D-039: Stability hardening in the month of use

- Date: 2026-10-22. Source: Diogo asked for the open tasks to run unattended; the project goal
  puts "não perder nada" first. An audit over import, history, backup, HTTP, activity, frontend,
  scripts and input validation found 25 issues; three independent checks kept the ones below.
- Decision:
  - Writes must be JSON: a POST, PUT or PATCH with any other body type answers 415
    (`config.middleware.JsonWritesOnly`). With no login and no CSRF cookie (D-008), any page in
    the same browser could post a form to 127.0.0.1 and write review logs, attempts and events
    the app never deletes, or approve pending cards. A form needs no CORS preflight; JSON does,
    and this API never answers one.
  - A re-import only touches Markdown cards. Manual cards on the subtopic (label empty) were
    suspended by every save of its Markdown, with no way back.
  - Saving content takes an optional `base`, the saved text the editor started from (`null`:
    none). When the stored text differs, the save answers 409 with the stored text and changes
    nothing; the editor keeps Diogo's text, and saving again overwrites on purpose. theme.py
    sends no `base`. The content editor's drafts now live in `localStorage`
    (`athenas:conteudo:<id>`) with their `base`, so a reload or a click elsewhere keeps them and an
    old draft cannot silently replace newer text.
  - In practice and review, a 409 on saving means an earlier send was saved and its answer was
    lost: the screen reloads instead of offering a retry that would record the attempt twice.
  - `scripts/theme.py push --replace` names the files it may overwrite (paths as in
    `tema.json`) and saves the app's copy of each replaced subtopic as `<file>.app-<time>.md`;
    as one flag it overwrote every subtopic Diogo had edited in the app. A failed content read (502 while
    the backend restarts) stops the push instead of counting as "no content". This supersedes
    the `--replace` lines of D-030 and D-033.
  - The README restore adds one step that derives `generated_by` again from the saved Markdown,
    for exports made before content migration 0005.
  - Bad input that crashed with 500 answers 400: a non-numeric `?subtopic=`, a non-object body
    to move a step, and adding the same concept to a track twice at once.
- Left as they are, with the reason:
  - SVG images are not sanitized. They are shown as `<img>`, which never runs scripts, and the
    image response carries `Content-Security-Policy: default-src 'none'` and `nosniff` (D-033),
    so an SVG opened on its own runs nothing either.
  - Core parser findings, for Diogo: a second `## Flashcards` or `## Prática` section replaces
    the first (its cards are suspended, its questions archived, and a label repeated across the
    two is not caught); a label over 10 characters passes the preview and fails the save with a
    500; `### P2 sem dois-pontos` folds into the previous question's answer without a warning.
  - D-021 (a reopened draft starts a new event) and D-023 (a block completed across a save of
    its subtopic stays unread) are accepted risks already recorded.
- Why: each change closes a path to losing study text or history, or to writing history Diogo
  did not make, with the smallest change and no new dependency or migration.
- Cost: any client of the API must send JSON, including tests. A draft kept in `localStorage`
  stays in that browser only.

### D-040: "Novo tema" imports a pasted AI answer, one concept per round

- Date: 2026-10-21. Source: S10 in `docs/plan.md`, which D-030 brought into v1 so that any AI,
  Gemini Notebook included, can prepare a theme without the Claude Code skill. Built with Diogo
  away; every choice below is the recommended option.
- Decision:
  - The screen (`#/novo-tema`, in the navigation) takes the theme, the goal, the area, the track,
    the level and the AI used, and writes the request to copy: the contract of spec 4.1 and the
    `athenas-tema` rules, asking for the track's next concept only, with 2 to 4 subtopics. The
    request lists the concepts the track already has, so the next round continues it, and the area's
    concepts from other tracks, so the AI does not reuse one by accident. An AI that finds the theme
    covered answers "TRILHA COMPLETA", which the screen shows as the end of the track. It counts on
    a line of its own, in bold (`**` or `__`), with a period or an emoji, with chat around it, never
    as a heading or a title ("## Trilha completa", "**Trilha completa:**", "- Trilha completa", "*
    Trilha completa" or "Trilha completa?" open a plan). Nothing calls an AI from the app (D-030).
  - The answer comes back in one code block fenced with `~~~~`, so the code inside it survives and
    the chat's copy button gives the raw Markdown, and its last line is `<!-- fim -->`: the copy
    button drops the fences, so that line is how the check knows the answer arrived whole, and its
    absence after the last document warns on that document that the answer may have been cut. The
    line ends the documents before it, inside the block or right after its closing fence (one in a
    code snippet of the chat or of a document, or in the chat before any document, does not count),
    and whatever follows the last one is chat, shown as ignored: neither it nor the line is saved.
    Beside a real document, one with no contract heading, or a skeleton whose every section opens
    with a placeholder (`...`, a phrase in brackets such as `(uma frase)` or `<objetivo>`,
    `- C1: ... :: ...`), is chat too, wherever it sits; a frontmatter alone at the very end, with no
    `<!-- fim -->` after it, stays a document, since the answer was cut there. So a next round's
    header or a skeleton of the format, shown as an example around the documents, never becomes a
    concept: it blocks as content left out. An answer whose documents all use other headings
    (`## 📌 Objetivo`) keeps them all, each listed with its missing sections. The server cuts it into
    documents at each frontmatter that names a `subtema` (keys in any case, with or without accents,
    `nível`, and indented or not; values with or without quotes, `'Don''t panic'` as YAML escapes
    it; a name that only starts and ends with quoted words, `"Since" e "for"`, keeps them; an
    apostrophe inside a word, `'Don't panic'`, is not a quote; a non-breaking hyphen in a name, in
    the answer or in a row that exists, is a hyphen, so the names match), drops a fence wrapped
    around everything or around each document and a rule between documents in any spelling (`---`,
    `* * *`, `- - -`, ChatGPT's `⸻`), and shows the chat text around them as ignored, never saved: a
    heading or a line that opens in bold and titles the next document ("### Subtema 2", "**Subtema
    2:** Camadas", "__Subtema 2__", "📘 **Subtema 2**"; a `__` bold needs a space or a colon inside,
    so a line that opens with `__init__`, in backticks or not, stays in the document) is chat too,
    unless it holds a card's ` :: ` or, at the end of the last document, reads as a frontmatter key
    (`**area:** ...`, maybe the start of a cut document). A document nested in a list item, its
    opening `---` and every contract heading indented alike, is read from that indentation, but a
    code block in it loses only the indentation all its lines share, so code written at the margin
    keeps its own nesting; a frontmatter indented alone leaves the body as written. Only a contract
    heading, indented or not, means a document goes on, so a chat heading after the wrapper never
    keeps it open. In a fenced answer, a frontmatter inside a code example in the body does not
    start a document, and a code fence with any language name (```` ```c# ````) stays one. The
    split, the parser and the reading share that fence rule, so "```` ```docker ps``` ```` lista" at
    the start of a line is inline code everywhere, never a block that swallows the sections after
    it. A wrapper the split did not take as one at its opening (a fenced frontmatter right after it,
    or chat before the first frontmatter) still ends at its matching fence, so the chat after it is
    never saved; a code snippet in the chat before the documents neither replaces it nor opens a
    wrapper of its own. A wrapper that never closes, read at its opening or late, is reported as a
    possibly truncated answer.
  - Area and track come from the screen; each document's frontmatter names its concept and subtopic.
    Names match what exists ignoring case, so a round never duplicates a row, and the parser no
    longer warns when a frontmatter name differs from its destination only in case, or when the
    destination is one quoted phrase (`"Had better"`) that the frontmatter writes with its quotes,
    which is the row a round fills, never a second one (the content editor and
    `scripts/theme.py check` included). Saving creates only what is missing (area, track, concept,
    step at the end of the track, subtopic at the end of the concept) and imports each document
    through the same `import_content`, so every card enters pending (spec 4.3). It is all or
    nothing: one blocked document blocks the round. A document that keeps the app's text is never
    imported, so the problems in its own text are only listed; a broken split in it (a section
    twice, no text, a repeated subtopic) still blocks, since a new subtopic may have run into it and
    been lost. A concept that exists in the area under another track is reused and joins this track
    too, with a warning. Saving takes a database lock, so the same answer saved twice at once (two
    tabs) is created once.
  - A subtopic that already has text keeps it, as `scripts/theme.py push` does without `--replace`:
    changing studied text is done in the Biblioteca, one subtopic at a time. A document identical to
    what the app holds is reported as such. Either way the concept still joins the track, and a
    round with nothing new to write offers "Pôr na trilha" for that alone.
  - The origin is the AI named on the screen, written into each document's `origem` and replacing
    whatever the answer claims, because Diogo knows which chat he pasted from and a missing key
    would pass generated text as his (D-032). It is one lowercase word of up to 30 letters, digits,
    dots or hyphens (spaces and underscores become hyphens: "Gemini Notebook" is `gemini-notebook`),
    so it cannot add a frontmatter line.
  - Blocking, as in the content editor: duplicate labels, a document without `conceito` or
    `subtema`, a subtopic repeated in the answer, a name over 160 characters, a `P<n>` or `C<n>`
    label over the 10 characters the database holds (which failed with a 500 before, in the content
    editor too). Also blocking, since each means the split or the AI went wrong: a name still in the
    request's template (`<nome do conceito>`) or a real one left inside its brackets
    (`<Volumes no Docker>`, `<CI/CD com GitHub Actions>`), or the template with text after it
    (`<nome do subtema>: Volumes`), though one bracketed word or a lowercase tag is a name
    (`<canvas>`, `<script setup>`, `<input type="file">`, `<li *ngFor="let item of itens">`,
    `<!DOCTYPE html>`: a real name all in lowercase inside brackets passes too), a document with no
    text after its frontmatter, a contract section that appears twice (two documents run together),
    a document, or the chat after a fenced one, that ends in a frontmatter that never closed (the
    answer was cut inside the next document: keys right under the rule, with `subtema`, or starting
    with an unaccented `area:` as the request writes them, the last maybe cut in the middle of its
    name, down to a lone `ar`; a whole frontmatter that opens on the cut one's closing rule, its
    keys right under it, and repeats them, the AI restarting that document, does not close it, while
    a title card sits after a blank line or names fewer keys, and one in bold beside a frontmatter
    of plain keys is the card wherever it sits: under the frontmatter, `**Subtema:** X` and a rule,
    it stays in the body, and between the rule and the next document it is ignored), a code block
    that does not close where it should, which is how a cut answer pasted with the AI's continuation
    looks, or a code block the AI left open over the rest of the answer (with the fences paired as
    the parser pairs them: a block that holds a card, a question, a contract heading or the
    `<!-- fim -->` line with no contract heading after it outside code, where cards fenced under
    "## Flashcards" before any card outside a block are the AI's own; a fence of the other character
    written as the request's, with `markdown` or `md`, bare after a blank line, or bare under a line
    it does not underline, still open when the code block around it closes, only a bare fence as
    wide and as indented closing it, unless that fence is in tildes under a short line after a blank
    one or after a fence other than its opener, as a reST title's underline, while a nest of another
    language closes at a bare fence as wide or wider and a banner, a compiler's marks or a title's
    underline opens nothing; or a cut code block opened again right after it closes, when the
    closing fence has a language or is wider than the block's own, when the closed block is empty,
    or when the new block repeats the closed one's lines and carries on its last, the line the cut
    stopped in, which a block of one line does only when the new one opens right under the closing
    fence, and when the new block opens right under a closing fence with a blank line before it any
    chat lines may sit under a cut inside a line, and one under a cut at a line's end; or the
    section the cut fell in opened again in a code block of its own, its heading first and then the
    section's lines before the block, some of them reworded, its own code fences included, carrying
    on the line the cut stopped in or with the chat pasted onto that line, with any chat lines under
    the cut, or, from a cut at a line's end with up to two chat lines under it, repeating up to that
    line and going on past it, into the section's own code too; an example shown in a block pairs
    its own fences and the sections after it follow outside code, so a README or a prompt with
    contract headings, a card format, cards fenced under "## Flashcards", two cells that open on
    `%%time`, a reST title over tildes as long as it, a console banner, a compiler's indented marks,
    four backticks nested in tildes and the Markdown of a section shown inside it, with lines of it
    rewritten or a mark added to each, pass), and a contract heading, a card or question line, or a
    `---` with a `subtema` key, left outside every document, whose message asks to check that the
    answer came whole and, if the stretch is an example in the chat around the documents, to delete
    it from the paste. A chat line such as "**Subtema:** Volumes" is not.
  - Everything else the skill's check refuses (missing headings, extra headings, draft, no `nivel`,
    no link under Fontes, a line in Flashcards that is not a card, quoted chat included unless it
    belongs to a `> [!ia]` callout, and a quoted card even there, no card at all) is listed per
    document and does not block. So is what the parser would read wrong without a word: a question
    line in Prática that is not `### P<n>:` (a heading before an answer, a `###` heading or a `P<n>`
    line anywhere; an answer may have deeper sub-headings, `#### Passo 1`), a reference answer
    before the first `### P<n>:`, at the start of a line or right after a question on the same line,
    whatever marks sit between them (`1. O que é? 👉 Resposta de referência: ...`; a mention in an
    intro sentence is not one), whose question is in another format and which the reading would
    show, two reference answers under one question, which means a question in another format ran
    into it, a question with no reference answer, which is also the sign of a label the parser does
    not read, text between a question and its answer, which the Prática screen does not show (the
    question is its heading line, spec 4.2.4; the request asks for questions that fit their line,
    with any code in Exemplo), a card indented or inside a quote, and a card with a `::` other than
    the spaced separator (`std::vector`, `[::2]`, a second ` :: `), where the parser would end the
    front; `:: std::cout` in the back is fine. All of it is listed, since spec 4.2.1 allows saving
    incomplete content and Diogo sees the check before creating. `scripts/theme.py check` reads the
    same list from the parser (`contract_gaps`), so both paths keep one contract.
  - A check answers for the exact text, area, track and AI it was sent: any edit, or a late answer
    for older text, takes the create button away until the next check. "Copiar pedido de correção"
    turns the listed problems into a message for the AI, leaving out the text problems of a subtopic
    that keeps its own text (a broken split or a possible cut there goes in) and the note on a
    concept reused from the area, which the request allows, and the "Nenhum documento" error, whose
    fix is usually how the answer was copied; the message can be opened and copied by hand. Saving
    is not offered while a check runs. If the lists fail to reload, the request panel says the
    request may be outdated and offers to reload, without freeing the buttons a check or a save
    holds. A failed save reloads the lists and drops the check, since the server may have saved a
    round whose answer was lost. When a save ends, the keyboard focus goes to the next step:
    Conferir after a failure, and after a success the confirmation, which stays where Criar was and
    says what comes next, "Pôr na trilha" included; its "Abrir o Roadmap" opens the round's track
    (`#/roadmap/<id>`). A reload moves the focus only if it was still on the reload button.
  - The form stays in the browser's storage for the next round; the pasted answer stays until its
    round is created.
  - The parser still reads "Resposta de referência:" anywhere in a line, and now also at the start
    of a line, after list or quote markers or an emoji (`ℹ️` and keycaps too), touching the bold or
    not, outside it or inside it (`> - `, `**💡 `, `**1. `), in any case and between bold or italic
    markers of any mix, or under one bold that covers the answer or its first words too, or that
    closes alone before an answer on the next line, as chat AIs write it, so the answer is stored
    without them, and without the quote markers of an answer quoted line by line, blank lines
    between its paragraphs included, up to its first unquoted line or a callout of its own (a code
    block or a `> [!ia]` callout after it keeps its `>`), and stays hidden in the reading until an
    attempt (spec 4.8.3), in the content editor too. A lowercase mention inside a sentence is never
    the label. Content saved before this with such a variant at the start of a line, which the old
    parser did not read, now hides that line in the reading but has no stored answer until it is
    saved again; none is expected, since `scripts/theme.py` wrote the exact label. The same holds
    for a stored line that starts with inline triple backticks, which the old rule read as a code
    fence. Still ambiguous, and read with the bold's closer as part of the answer: a bold over the
    label and the answer, with no space after the colon, around an answer that starts with that same
    marker (`**Resposta de referência:**kwargs ...**`). A bold frontmatter key loses its markers; a
    value keeps its own (`*args e **kwargs`) unless one bold covers all of it, whatever the key
    looks like; the answer after the label keeps its own too (`__init__`, a bold word such as
    `**imutável**`, or Python's `_` alone): the bold's closer is taken only where it pairs with the
    opening, alone before the answer unless, on the label's own line, the answer ends with the
    closer that pairs with it (`_ guarda o último resultado._`, about Python's `_`), at the end of
    the answer, or at the end of a sentence on the label's line. Also read with the closer in the
    answer: a bold over the label and first words that run onto a second line, in an answer with a
    marker of the same kind (`**kwargs`). A contract heading written with a non-breaking hyphen
    ("Pré‑requisitos", as ChatGPT may write it) is the contract one; such a heading saved before was
    an extra section, so its read mark is lost the next time that subtopic is saved. A stored
    `nível:` key, ignored before, sets the level then. A `P<n>` or `C<n>` label longer than the 10
    characters the database holds is a parser error, so the content editor answers 400 where it
    failed with a 500. A card with a blank front (`- C1: :: Verso`) is not read as one and warns
    like a card without `::`, where it was saved with a blank front.
  - A re-import never suspends a manual card. `import_content` suspended every card whose label left
    the Markdown, and manual cards have no label there, so filling a subtopic or saving it in the
    content editor suspended Diogo's own cards. It now syncs only the cards that came from the
    Markdown, as spec 4.3.5 already required.
- Why: one concept per round keeps a chat answer short enough not to be cut off, and pasting needs
  no key, no cost and no dependency. The parser stays the only gate, so pasted content meets the
  same contract as pushed content.
- Cost: a theme of four concepts takes about five rounds of two pastes each. Links under Fontes are
  not opened by the app: a chat AI without browsing can cite a page it never read, so the Fontes and
  the `[!ia]` callouts are still what Diogo checks before approving a card. Images stay out of this
  path (no upload screen, D-033). Limits of the split that are accepted, all but three visible in
  the check before anything is created: chat text after a document the AI did not fence stays in it
  and shows as a gap under Flashcards, the last section the request asks for (if the AI also moved
  another section to the end, the chat is saved in that one with no warning, one of the three limits
  the check does not show); a cut in a frontmatter written another way (`Área:` with its accent, or
  `conceito:` first) is not blocked, and only the gap its lines leave under Flashcards and the
  missing `<!-- fim -->` show it; a frontmatter example inside an unfenced document starts a false
  document, listed on its own, and so does one in a bare ```` ``` ```` example inside
  a ```` ``` ```` wrapper, which ends the wrapper there so the documents after it show as broken; a
  body fenced apart from its frontmatter lands as one code block, with all ten sections listed as
  missing, and blocks as a code block that does not close where it should; a chat opening with a
  `---` rule and a "**Subtema:**" line, or a chat footer after a rule whose lines all read as
  frontmatter keys with an unaccented `area:` first, blocks as a possibly cut frontmatter, since the
  two look the same; a chat fence that never closes before documents the AI did not fence (a
  decorative "~~~ Resumo ~~~" line) warns that the answer may have been cut; a line that opens in
  bold at the very end of a document is taken for the title of the next one and listed as ignored.
  The second: when an AI writes `<!-- fim -->` after every document, not only the last, a cut in a
  document that others follow goes unseen, since only the end of the answer is checked; a cut last
  document comes after the last of those lines, so it blocks as content left out, and so does a
  whole one whose line the AI forgot, until the line is added; a cut right after the next document's
  block opens leaves only that opening, shown as ignored. The third: a cut answer joined by hand to
  its continuation, with the chat and the new block deleted, is read as written, so a line the
  continuation repeats is saved twice; a continuation the AI did not fence keeps its chat line too,
  in the section where the cut fell, and so does one in a bare three-backtick fence that restarts a
  code block cut right after its opening line, in a code block of its own, or one that resumes a cut
  in the middle of a fence line, which chat AIs write as one token, or inside a lesson that nests
  fences of one character, or inside a code block that a lesson shows within a block of the other
  character, or one that opens the cut section again in a block of its own closed at that section's
  end, when the cut fell at the end of the heading line or of the section's last line, or at a
  word's end with the chat pasted after a space in its first line, in its last line under a
  rewritten first line, or over more than two other chat lines (one in its last line), as an example
  may open with the heading it sits under or show the Markdown of the section it sits in, when more
  than two chat lines sit under a cut at a line's end, when it rewrites two lines in a row keeping
  neither one's first words nor half of its words, or when it restarts only the section's text. A
  copy-button paste cut inside a card of a document before the last and continued at the exact
  character in a new block shows the resumed text only among the chat left out, and the card keeps
  its cut back. A bare fence of the other character inside a code example (`~~~~`, `~~~` or three
  backticks), after a blank line or under a line longer than it, read as the request's, blocks as a
  continued answer when nothing in the example pairs it; under a line as short with a word in it
  (`fi`, `done`), or indented, it reads as a reST underline or a compiler's marks, and a cut there
  passes; a bare `~~~` that closes such a fence under a short word after a blank line or another
  fence (`OK` ending a test run) reads as a title's underline, so the example blocks. A
  `~~~~markdown` an example closes with a wider bare fence reads as left open and blocks. Two code
  blocks with only blank lines between them, the second opening as the first and carrying on its
  last line (`FROM clientes` and then `FROM clientes WHERE ...`), block as a cut block restarted,
  and so do two one-line blocks with no line between them (`git log` right above `git log
  --oneline`); a block restarted from a cut at a line's end or with a chat line under the cut keeps
  the cut part as a block of its own unless a blank line comes before the closing fence and the new
  block opens right under it, which still keeps it for a cut at a line's end under two chat lines or
  more, and so does a one-line block restarted with a blank line between the two. Two blocks with no
  line between them, the first ending in a blank line before its closing fence, block when the
  second repeats every line of the first but the last (`cd site` over `mkdocs serve`, then `cd site`
  over `mkdocs build`) or carries on one of its lines (`$ pytest -q` over its output, then `$ pytest
  -q -x`). A code example that holds the request's lines in the last section, with no contract
  heading after it, blocks. An example that opens with its section's heading and repeats its lines
  passes when it rewrites some of them, from the first or with the line under each repeated, or
  changes every line alike (a mark added, bold, the period dropped), but blocks as the section
  restarted when it adds a line, or keeps its first line and rewrites its last one so that it goes
  on past it or ends in another word, as a cut there would go on (`empréstimo.` shown as `empréstimo
  (30 min).`), or when a bare block of its fence character follows it in that section. A plain title
  card right under the frontmatter's closing rule, with no blank line, that names every key in the
  frontmatter's style reads as the document restarted and blocks. A `<!-- fim -->` written at the
  end of the last card's line, not on its own, warns that the answer may have been cut and stays in
  that card's back. A lesson that nests fences of one character (five backticks around three) is
  read with the first closer, as everywhere in the app, and blocks as a continued answer when a
  `~~~~markdown` line sits in between or another code block follows it with only blank lines
  between; so is a fence of a block's character indented inside it (a heredoc under `run: |`), which
  blocks the round. An answer that mixes documents with the contract's headings and documents with
  other ones blocks the latter as content left out, with the message that also suggests an example.
  A contract heading in the chat after the block (more cards offered under "## Flashcards") blocks
  as content left out; deleting it from the paste fixes the round. A `> [!IA]` callout in capitals
  is not read as one, as everywhere else in the app.

### D-041: The app keeps the day's review queue and a subtopic's completion date for spec 4.11.3

- Date: 2026-10-21. Source: the day 28 metric slice (D-038) found two support metrics that the
  stored data cannot give; the agent took the recommended options.
- Context: spec 4.11.3 asks for the fraction of the day's reviews done and the accuracy on cards
  from concepts completed more than 14 days earlier. The queue was computed on every read and
  never stored (D-011 says the fraction must be read against the capped queue, not the backlog),
  and a subtopic kept its status without a date.
- Decision:
  - `Subtopic.completed_at`: set when Diogo confirms completion, emptied when he reopens it, set
    again on the next confirmation. A concept's completion date is its last subtopic's, and only
    while all of them are completed (spec 4.4.6). Subtopics completed before this entry have no
    date, and their concept stays out of the accuracy metric: a made-up date would bias it.
  - `DailyReviewQueue`, one row per Bahia day: the largest queue built that day, in distinct
    cards (those rated that day plus those still to see, same-day repeats once). It is written
    whenever the queue is built, by the home screen's N or by Revisões. Rating a card leaves the
    number as it was; approving cards or leaving a return session can raise it, never lower it.
  - The metrics, in `activity/services.py`, over the Bahia days from `start` to `end`:
    - `open_to_start`: seconds from each `app_opened` to the next activity started before
      another opening, the same Bahia day; the median, and how many openings led to none.
    - `reviews_done`: distinct cards rated over the day's queue, per day and summed. A day the
      queue was never built, or built empty, is not a review day.
    - `late_card_accuracy`: the first rating of each card (on a subtopic or manual on a concept)
      on each Bahia day more than 14 days after its concept's completion date. A same-day repeat
      comes right after the answer was shown, so it is left out. This follows the app's Bahia
      day (D-022), not Py-FSRS's optimizer, which needs 24 hours since the last rating and would
      drop the next morning's review of a card due that day; the cost is that an Again just
      before midnight and its repeat just after count as two days.
      Hard counts as recalled, as in Py-FSRS; the three counts are kept so the reading can be
      redone without Hard.
  - None of this changes completion, the caps, the queue order or Py-FSRS. The metrics inform
    the day 28 verdict and decide nothing (D-038). When `day28` (D-038) is on `main`, it prints
    them between the blocks and the reading, over the closed days of the window: day 1 to the
    earlier of the window's last day (day 28, or the last extension block) and the day before
    the date it reads on. Today is not over, and day 29 is not in the window.
- Why: the smallest stored data that answers the spec's questions. A row per day with one number
  is enough for a fraction; a full copy of each day's queue would only be needed to ask which
  cards were left out, and spec 4.6 keeps that out of view anyway.
- Risk: the queue is only known on days the app was opened; a day away has no row, which is
  the right reading for "the day's reviews" but means days away do not lower the fraction (the
  sessions lost to being away are written by hand, D-010). Each load of Início writes an
  `app_opened`, so going back to Início mid-visit restarts the open-to-start clock. On day 28,
  concepts completed after 2026-10-29 cannot have reviews 15 days later inside the window, so
  the accuracy metric will rest on few cards. The accuracy reads each concept's completion as
  it stands when the metric runs: reopening a subtopic, or adding one to a completed concept,
  takes that concept's late reviews out, so read it as soon as the window closes (2026-11-14
  for the four blocks), without editing the roadmap first. Days before this release
  reached use mode have no queue row, so the fraction of reviews done starts at that release,
  not at day 1.

### D-042: A hosted Athenas for Diogo and three testers, with AI filling the data

- Date: 2026-10-30. Source: Diogo, in the project chat ("já tenho 3 usuários que vão testar a
  primeira versão, quero o site com integração com IA para popular os dados, mesmas mecânicas de
  sites famosos para concurseiros"). This is his explicit ok for the scope change spec 2.2
  requires. The order and the recommended options are in `docs/plan-testers.md`.
- Context: v1 is local, for one person, with no login (D-008), and AI only prepares content
  outside the app (D-001). Diogo is away from his computer for an open period and follows the work
  on GitHub only. Use mode's last export reached the vault on 2026-10-27.
- Decision:
  - The next phase is a hosted Athenas for Diogo and three testers. These items leave spec 2.2
    for this phase: integrated AI (to prepare content only), automatic generation of practice
    questions, deploy, login, multiple users and a performance screen. Phone width for the question
    screens is open (plan section 3.6). Everything else in spec 2.2 stays out.
  - D-008 is superseded once production exists (slice T4 of the plan): the app runs on a host,
    behind a login, with each person's data visible only to them and a backup that does not
    depend on the PC. Until then use mode stays as it is.
  - D-001 changes in one point: the app may call an AI, on the user's request, to prepare
    content. Origin marking (D-032), Markdown cards pending one by one (D-007), and studying,
    practicing and reviewing without AI in the loop all stay. The gate for generated objective
    questions is fixed in the slice that builds them.
  - D-010 and D-038 stand: the window closes on 2026-11-13 and the verdict is written from the
    data, with the days away from the computer recorded as lost. One line changes: a result of 0
    or 1 of 4 blocks still gets its written diagnosis, but it no longer has to come before new
    features, because this decision is taken before the verdict.
  - Spec 5.3's "SimpleJWT, Railway and Vercel" is replaced by the hosting choice in the plan
    (recommended: one origin on Railway with Django's session login).
  - No real exam questions from the boards and no scraping of exam prep sites. AI writes original
    questions in a board's style, never labeled as a real exam.
  - Every PR is proven by the thread before the merge: pytest on PostgreSQL 16, CI green,
    Playwright, and from hosting on a preview environment. Merge, force push, CI changes, a
    migration that drops or renames a column, a new production dependency and any write of real
    data still need Diogo's ok, typed.
- Why: Diogo has testers ready and wants their feedback on a version they can reach; a hosted
  app is also the only way he can use Athenas without his PC.
- Cost: the app faces the internet for the first time; three other people's data comes under
  LGPD; AI calls cost money; and `AGENTS.md` and `CLAUDE.md` still describe a local, single-user
  app until Diogo can update them from his PC. Until then this entry and `docs/plan-testers.md`
  win over them where they disagree.

### D-043: Railway runs the use-mode images, configured in its dashboard

- Date: 2026-10-30. Source: slice T1 of `docs/plan-testers.md`; Diogo took every recommended
  option of its section 9 ("vamos seguir como recomendar"), including Railway with one origin.
- Context: Railway's config files (`railway.json`) are deprecated and stop being read on
  2026-12-01. Its replacement, infrastructure as code, needs the Railway CLI, an npm package and
  a token in GitHub Actions, that is a CI change and a secret in the repo settings.
- Decision:
  - The project is set up once in the Railway dashboard, following `docs/hosting.md`. The repo
    keeps no Railway file.
  - The images are the ones use mode already builds. The backend's start command (migrate, then
    gunicorn) moves from `docker-compose.yml` into the `use` stage of `backend/Dockerfile`, so
    both places run the same thing. nginx's config becomes a template: the port and the backend
    address come from the environment, with the compose values as defaults.
  - gunicorn listens on `0.0.0.0:8000` unless `GUNICORN_BIND` says otherwise. Railway projects
    created after 2025-10-16 resolve private names to IPv4 too; `[::]` fails where a container
    has no IPv6, which is the case in local Docker.
  - Production stays empty until T4: the app has no login before T2.
- Why: the smallest change that runs on Railway without a CI change, and use mode keeps the
  exact same images.
- Cost: the setup lives in the dashboard, not in the repo, so a change there is invisible in
  review; `docs/hosting.md` is the record and must be kept in step. Until T2 lands, anyone with
  the production or preview address can write to those empty databases.

### D-044: Session login, accounts made in the admin, CSRF on every write

- Date: 2026-10-30. Source: slice T2 of `docs/plan-testers.md`, with the options Diogo accepted.
- Decision:
  - Django's own auth with a session cookie. Every endpoint needs a signed-in user
    (`IsAuthenticated`), except `GET /api/health/` (the host's check) and the three under
    `/api/auth/`: `me` (who is signed in; it also sets the CSRF cookie), `login` and `logout`.
  - Writes carry the CSRF token from that cookie in `X-CSRFToken`; `login` checks it too, so a
    page on another site cannot sign a browser into an account of its choosing. D-039's JSON-only
    rule stays as a second guard, except under `/admin/`, which posts forms behind Django's own
    CSRF check.
  - Accounts: Diogo's superuser is created on start from `DJANGO_SUPERUSER_USERNAME` and
    `DJANGO_SUPERUSER_PASSWORD` when it does not exist, and never changed afterwards. He creates
    and resets the testers' accounts in `/admin/`, which works from a phone. No sign-up page, no
    email, no password reset by link. Passwords need 12 characters and pass Django's common and
    numeric checks when set in the admin.
  - Over https (`DJANGO_SECURE_COOKIES=1` on the host) the cookies are secure-only; nginx passes
    the host's `X-Forwarded-Proto` on so Django sees https. Use mode on `127.0.0.1` stays http.
  - Tests: a repo-root `conftest.py` overrides pytest-django's `client` with a signed-in one, so
    the existing tests, `tests/acceptance/` included, run unchanged against the new rule.
    `backend/tests/test_login.py`, written by the agent, covers the rule itself.
  - The Vite dev proxy keeps the browser's `Host`; with Vite's default it rewrote it and every
    write failed the CSRF origin check.
- Why: the smallest login that needs no new dependency and no token handling in the frontend,
  which a single origin allows (D-043).
- Cost: Django has no login rate limit, so long generated passwords are the guard. The admin
  serves its CSS and JS through Django, a shortcut that holds for one admin. A session lasts
  Django's default two weeks, then asks for the password again. Until T3 every signed-in account
  sees the same data, so no tester gets an account before T3 is on `main`.

### D-045: Pre-built courses are repo files copied into each person's data, and the app can generate with AI

- Date: 2026-12-10. Source: Diogo, in the project chat ("deixar a plataforma mais semelhante com
  o Estratégia: cursos pré-montados no site e facilitar a vida do usuário que quer adicionar os
  dados do tema ou conceito que está estudando, com os textos gerados por IA, as questões,
  resumos, flashcards"). This is his explicit ok to keep building before the day 28 verdict. The
  slices and the options are in `docs/plan-courses.md`; until he answers its section 7, the
  recommended options below hold.
- Decision:
  - A pre-built course is a folder `catalog/<slug>/` in the repo, in the format the
    `athenas-tema` skill already writes, with a `version` and the date its sources were checked.
    Nothing in the catalog is anyone's data. Starting a course copies it into the person's own
    data through the existing import rules (reuse by name, never overwrite text), and the track
    keeps the course slug and version for a later update that only adds.
  - Course content is written by AI (`origem: claude`) from primary sources opened in the run.
    Nothing is copied from Estratégia or any other platform: not their text, questions, videos or
    topic outlines. Official acts (laws, decrees, court decisions, an exam notice's syllabus) may
    be quoted, since Lei 9.610/1998, art. 8, IV leaves them outside copyright.
  - "Novo tema" keeps the paste path and gains a button that sends the same request to Claude
    Opus 5.5 from the server, as a saved job outside the web request, with web search and fetch
    for real sources, Diogo's key in the host's variables, a daily quota per person and the
    Console's spend limit. This replaces slice T6 of `docs/plan-testers.md` and comes before T7.
    D-030's "nothing calls an AI from the app" no longer holds for this screen.
  - Cards in a catalog course enter active after an automatic blind check and Diogo's reading of
    the cards it flags, once, in the course's PR. Cards generated for one person still enter
    pending and are approved one at a time (D-007, spec 4.3). Every card can be reported, which
    suspends it for that person. Diogo chose this option himself on 2026-12-10.
  - T3 (data per person) stays a prerequisite before anyone but Diogo sees a course or generates
    anything.
- Why: the contract already holds theory, summary, questions and cards, so the ask needs only a
  catalog, a button and T7's questions. Copies keep each person's history on their own rows,
  and a course change is a PR Diogo can read.
- Cost: copies do not follow course fixes until updated; the catalog is public with the repo;
  AI calls cost money per person; and the catalog card gate depends on Diogo actually reading
  the flagged list.

### D-046: Each person's data is theirs

- Date: 2026-12-10. Source: slice T3 of `docs/plan-testers.md` (section 3.3), after login (D-044).
  Diogo asked to go on with the implementation the same day.
- Decision:
  - `owner` lives only on the roots: `Area`, `Track`, `Image`, `Settings` (one per person),
    `SessionEvent` and `DailyReviewQueue`. Every other model names its path to the owner in an
    `OWNER` attribute (a `Flashcard` has two, through its subtopic or its concept), and
    `organization.owners.owned()` filters any queryset by it.
  - Every viewset, view and service filters by the signed-in person, so another person's id
    answers 404 on a route and 400 when sent in a body (a writable related field only accepts
    the person's own rows). An import, an image, a review cap, the return session, the home
    screen and the review queue read only the person's own rows.
  - Names that were unique are unique per owner: area, track and image names, and the review
    queue day. A repeated name answers 400 ("Já existe uma área com este nome.").
  - `owner` uses `PROTECT`: an account that holds data cannot be deleted, in the admin or
    anywhere. Diogo deactivates an account instead.
  - The migration runs in two steps per app, so the update and the `NOT NULL` change never share
    a transaction. Existing rows go to the first superuser. With no account at all (use mode
    before D-044), it creates the one named in `DJANGO_SUPERUSER_USERNAME` (or `diogo`) without a
    usable password, and `ensure_superuser` sets the password on the next start. That is the
    only change D-044's "never changed afterwards" now allows. It drops no column.
  - The backup exports `auth.user` too, since every row points at an account. An export made
    before this entry has no owners and loads only into the release it was made with; migrating
    forward from there gives its rows to the first superuser (README, Backup and restore).
  - `day28` takes `--user`; with one account it needs none, with more it refuses to guess.
  - Tests: the agent wrote `backend/tests/test_owner_isolation.py` (a second person against the
    first one's ids on every route) and `test_owner_migration.py`. The repo-root `conftest.py`
    gives a row saved without an owner to the signed-in test user, so `tests/acceptance/` runs
    unchanged.
- Why: the plan's option, the smallest one that keeps a tester away from another's data
  without a second ownership model. Owners on the roots alone avoid a column that could
  disagree with its parent.
- Cost: every query on a deep model joins up to its root; at four people that is nothing. The
  export now holds password hashes, so the vault copy is as private as the accounts. `day28`
  still counts from Diogo's day 1 (D-029): a tester's own window, from their first sign-in
  (plan section 7), needs a start date per person and waits for the launch slice (L1).
- Note: D-057 adds `delete_owner`, which deletes an account and its data on request, and D-061
  gives each tester their own window. The rest of this entry stands.

### D-047: Backups off the PC run as a daily export on the host, and each person can download their own data

- Date: 2026-12-10. Source: slice T4 of `docs/plan-testers.md`, after D-046. Diogo asked to go
  on with the implementation, had the Railway project created through the connector, and chose
  the daily export over Railway's own backups on the same day.
- Decision:
  - Railway's volume backups are a Pro feature (US$ 20 per month), and the Hobby workspace has
    none. Instead, a cron service `backup` in the Railway project runs the existing export
    (`manage.py backup --force`, D-019, D-028) at 06:00 UTC, 03:00 in Bahia, into its own volume
    at `/backup`, keeping 30 days. `--force` because a daily run can start a few seconds before
    the last one turns 24 h old and would skip. Restore stays `flush` then `loaddata`
    (`README.md`), run from that service, which holds the volume and the database variables.
  - Configurações gains "Baixar meus dados": `GET /api/my-data/` answers the backup's JSON cut to
    the signed-in person's rows (`owner_export`, through `owned()`), without the account, so no
    password hash leaves, as `athenas-<user>-<Bahia date>.json`. It is the person's copy, not a
    restore path.
  - The host's Postgres is the Railway template's, version 18; CI and use mode stay on 16.
    Django 5.2 supports both, and the export is JSON, so it does not care.
  - Tests: the agent wrote `test_my_data_download_holds_my_rows_and_no_one_elses` in
    `backend/tests/test_owner_isolation.py`; it fails if the owner filter is removed.
- Restore drill, 2026-12-10, on Railway, in `restore-drill`, a fork of production whose volumes
  are copy-on-write, so production was never touched. Two synthetic people were written there
  through the services (areas, subtopics with imported content and an image, approved and rated
  cards, answered questions, settings, the day's review queue). The `backup` service exported
  them (`athenas-20261210-160342`), the database was flushed (every count 0), and the service,
  given the restore command from `docs/hosting.md`, loaded the newest export ("Installed 72
  object(s)"). All 16 row counts matched before and after (users 2, areas 2, concepts 2,
  subtopics 4, tracks 2, steps 2, settings 2, contents 4, blocks 12, images 2, questions 4,
  attempts 8, cards 8, review logs 8, review queue days 2, session events 8), and so did the
  checksums of every Markdown text and of the review logs. A new area after the restore took
  the next id. The fork expires on its own 4 h later. The production environment was created
  before the drill (through the connector, at Diogo's choice) but holds no one's data; T5 and
  the testers' accounts wait for this entry on `main`.
- Why: it reuses an export and a restore that already have tests, adds no code and no plan
  change, and costs cents of storage. A JSON per person answers "what do you keep about me"
  with the data itself.
- Cost: both the database and its exports live in the same Railway account, so losing the
  account loses both; a download of Diogo's own data is the only copy outside it, and only when
  he makes one. The export holds password hashes (D-046), so the volume is as private as the
  accounts. A day's writes after 03:00 are lost if the database is lost before the next run.

### D-048: Courses are copied from `backend/catalog/`, their cards enter active, and any card can be reported

- Date: 2026-12-10. Source: slice C1 of `docs/plan-courses.md` (D-045), after T3 (D-046) and T4
  (D-047), with Diogo's ok to go on building.
- Decision:
  - The catalog lives in `backend/catalog/<slug>/`, not in `catalog/` at the repo root as D-045
    put it: the backend image copies only `backend/`, so the folder ships beside the code that
    reads it, at the same path in dev, CI and the host. `backend/catalog/README.md` gives the
    format: the folder the `athenas-tema` skill writes, plus `description`, `version` and
    `checked_on` in `tema.json`. C1 ships no course; the tests use a synthetic one in
    `backend/tests/catalog/`.
  - `GET /api/courses/` lists the catalog from the files, with the person's copy (track and
    version) when there is one. `POST /api/courses/<slug>/start/` runs `start_course` under the
    import's advisory lock: images the person lacks, area and track found ignoring case (the
    track by its course slug first, so a renamed copy is still found), concepts and subtopics
    reused by name, steps in the course's order, and text only where a subtopic has none. The
    same call tops up a copy of an older version. `Track` gains `course` and `course_version`.
  - The cards a course brings enter active, as Diogo chose in D-045; cards the person already had
    keep their state. Active cards still pass the new card cap, so a course does not flood a day.
  - "Reportar erro" (`POST /api/flashcards/<id>/report/`, an optional note) takes only an active
    card and suspends it for its owner, with `reported_at` and the note on `Flashcard`. A
    re-import with the same text keeps it suspended; a changed text returns it to its earlier
    state and clears the report. The admin lists cards read only, with a filter for reported
    ones: that is where Diogo finds what to fix in a course.
  - Screens: "Cursos" in the navigation (list, "Começar este curso", "Abrir", "Atualizar"), and
    "Reportar erro" under a revealed card in Revisões. The Revisões note now says that course
    cards enter review directly.
  - Tests: the agent wrote `backend/tests/test_courses.py` (10 tests). Every catalog folder passes
    `scripts/theme.py check` plus the three keys; starting copies with active cards; starting
    again keeps edited text and adds what a new version has; concepts join by name; each person
    gets a copy; an unknown slug is 404; the person's own image is kept; a reported card leaves
    review until its text changes; only an active card can be reported. Each of the five rules in
    `start_course` and the report guard was broken on purpose, and a test failed each time.
- Why: it reuses `import_content`, `_named`, the serializers' ordering and `save_image`, so a copy
  follows import rules that already have tests, and a report needs no new card state.
- Cost: a copy never receives a fix to text it already has, so a card reported in a course stays
  suspended for that person even after the course is fixed, until an update can replace text
  nobody studied (not in C1). The catalog is checked in CI and pytest, not at start time. The
  admin shows every person's cards to a superuser.

### D-049: "Gerar com IA" runs Claude Opus 5.5 in a job beside the request, three times a day per person

- Date: 2026-12-10. Source: slice G1 of `docs/plan-courses.md` (D-045, section 3.3), after C1
  (D-048), with Diogo's ok to go on building. The `anthropic` SDK was approved on 2026-10-30
  (plan-testers section 9, question 3).
- Decision:
  - "Novo tema" gains "Gerar com IA" beside "Copiar pedido", shown only when the backend has
    `ANTHROPIC_API_KEY`. It sends the request text the screen already builds, with `origem:
    claude`, and the answer lands in the same box. The check and the save are the paste path's:
    nothing is created before the person checks it, and the cards stay pending (D-007). Paste
    keeps working, with or without the key.
  - `POST /api/generations/` saves a `Generation` row (person, request, status, answer, error,
    model, tokens, searches, estimated cost in US$) and, once committed, runs it in a daemon
    thread of the web process; `GET /api/generations/<id>/` is what the screen polls every 5 s.
    The run's id stays in the screen's draft, so a closed page picks it up again. A row still
    running 20 minutes after it started is marked failed when read ("Gerar de novo"); a late
    finish never overwrites that. `GET /api/generations/` says whether the key is set and how
    many runs are left.
  - The call (`content/ai.py`, the one function tests replace): `claude-opus-5-5`, adaptive
    thinking at effort `high`, streaming with `max_tokens` 64,000, a 15 minute deadline, the
    `web_search` (at most 8) and `web_fetch` (at most 10, 20,000 tokens a page) server tools so
    the "Fontes" are pages opened in the run, `pause_turn` resumed in the same container up to 4
    times, and server-side refusal fallbacks (`fallbacks: "default"`, beta
    `server-side-fallback-2026-07-01`): a declined request is re-run on the model Anthropic
    recommends for that category, and text the declined model wrote before the switch is
    dropped. A final refusal, an API error (with its message) or a lost connection becomes a
    failed row with a sentence the person can read.
  - Quota: 3 runs per person per Bahia day, counted from the table. A run that failed before
    Claude wrote anything (no output tokens) and a run past the 20 minute mark do not count. Two
    starts at once are serialized on the person's row.
  - The admin lists runs read only, with tokens, searches and cost. `docs/hosting.md` asks for a
    monthly spend limit in the Anthropic Console before the key goes in.
  - Tests: the agent wrote `backend/tests/test_generation.py` (11 tests), with the API never
    called: without the key the button is off and the start says what is missing; a run fills
    the answer, logs its cost and imports nothing; failures keep their reason and what they
    spent; the quota (three a day, free failures, the Bahia midnight, dead runs); a stale run
    turns failed and stays so; another person's run is 404 and an oversized request is refused;
    the run works in a real thread with its own connection; and, against a fake client, a paused
    search resumes in its container, fallback text is dropped and priced at the fallback's rate,
    and a refusal or an API error becomes a readable message. Breaking the container resume, the
    fallback drop, either quota exclusion, the guarded final write or the key check failed a
    test each time.
- Why: the thread and the row are the smallest way past gunicorn's 30 s timeout that keeps the
  answer when the page closes (plan 3.3); a worker service waits for a real redeploy loss. The
  web tools are what make "Fontes" verifiable. One key with a quota and a Console limit spares
  the testers an account of their own.
- Cost: a redeploy during a run loses it, and the person waits up to 20 minutes for "Gerar de
  novo". The cost column is an estimate from the published prices (US$4 and US$20 per million
  tokens, US$10 per 1,000 searches) and leaves out attempts a fallback replaced, which the API
  reports elsewhere. The request comes from the browser, so a signed-in person can send other
  text to Claude, up to 20,000 characters and three times a day. No run has reached the real API
  yet: the first ones, on the host with Diogo's key, give the measured cost.
- Note: D-064 raises the request to 80,000 characters, so it can carry a text of the person's own,
  and turns prompt caching on. The rest of this entry stands.
- Note: the day the quota counts is changed by D-083.

### D-050: Objective questions reach a person's bank only when a blind second call agrees with the key

- Date: 2026-12-11. Source: slice T7 of `docs/plan-testers.md` (sections 2, 3.4 to 3.6), as
  amended by `docs/plan-courses.md` (D-045: it reuses G1's client and job, adds "Gerar questões
  deste subtema", and sets 50 questions a day). Diogo took every recommended option of
  plan-testers section 9 on 2026-10-30, including the blind check as the gate (question 4), a
  bank per person (5), the question screens on the phone (6) and no real exam questions (7).
- Decision:
  - `ObjectiveQuestion` belongs to a concept, which is the subject; its area is the discipline.
    It keeps the format (A to E, or Certo ou Errado), statement, the five options, key,
    explanation, basis, the board as typed (a style, never a real exam), difficulty,
    `generated_by`, status (in the bank, discarded by the check, reported), what the check
    answered and why, and the report. `ObjectiveAnswer` is create-only, like attempts, and
    stores whether it was right against the key at that moment.
  - "Gerar questões" sends discipline, subject, board and format (or a subtopic, whose concept
    is the subject and whose text goes along as context, up to 20,000 characters); the backend
    writes the request, so this path sends Claude no free text beyond those fields. It runs as a
    `Generation` row of kind `questions`, in the same thread and with the same stale rule as
    D-049, for 10 questions per run and 5 runs per person per Bahia day (50 questions). A run
    that failed before Claude wrote anything stays free.
  - The run is two calls to `claude-opus-5-5` sharing one 15 minute deadline. The first writes
    the questions with the web tools of D-049 and hands them over through a strict client tool,
    `registrar_questoes`: JSON outputs (`output_config.format`) refuse citations, which web
    search results carry. The second gets only the statements and options, never key,
    explanation or basis, no tools, and answers through a JSON schema, with X for a question
    without exactly one right answer. A question goes to the bank only when the check gave its
    key and its fields are whole (statement, explanation, basis, five non-empty options for A to
    E, a key and difficulty of the format); every other one is saved as discarded with the
    reason, never shown, and the run's line says how many passed. A late finish of a run marked
    stale saves nothing.
  - The screen "Questões" (new entry in the navigation) shows one question at a time with its
    discipline, subject, board, difficulty and "Gerado por Claude". Key, explanation and basis
    arrive only in the answer's response. Showing a question starts a session event of the new
    kind `objective`, and the answer completes it, so a day with answers is a day of use. Filters
    (discipline, subject, board ignoring case, difficulty, and not answered, wrong, or all, where
    wrong means the latest answer was wrong) live in the URL; the default is not answered.
    "Gabarito errado" takes the question out of that person's bank and keeps it, with the note,
    for review in the admin. Practice gains "Gerar questões objetivas deste subtema".
  - The question screen, its answer and sign-in work from 360 px wide; the rest stays desktop.
  - Tests: the agent wrote `backend/tests/test_objective_questions.py` (20 tests) with the API
    never called: only questions the check answered with the key reach the bank, a malformed one
    is discarded even when the check agrees, a failed or late run saves nothing, the quota is
    5 runs and apart from theory, the request needs the key and a subject or one's own subtopic,
    a subtopic's text goes along, the bank never shows a key before the answer and filters as
    above, answering reveals the key, records history and counts as a day, an answer needs a
    letter of its format and ends one event once, the report, isolation between people, the
    export, and against a fake client that the check never sees the key, that a declined
    model's tool call is dropped, and that both calls are billed. Breaking any of 16 of these
    rules in the code failed a test each time.
- Why: a wrong key is the costliest failure for someone studying for an exam, and approving
  questions one by one would bury the testers in admin work (plan-testers 3.4). Writing the
  request on the server keeps the key from serving other text on this path.
- Cost: the check is the same model, so it catches ambiguity and slips but not a misconception
  both calls share; "Gabarito errado" is the guard behind it. Nothing checks that the basis
  cites a page the run really opened. A run counts against the quota even when the check keeps
  few of its 10. Board names are free text, so "Cespe" and "Cebraspe" are two boards. No run
  has reached the real API: the first ones, after G1's first real run, give the measured cost
  per question kept.
- Note: D-063 makes the board optional and the wording of both calls fit any subject. The rest of
  this entry stands.

### D-051: Reading is one page per subtopic, sources are numbered notes, and the cards are a part of their own

- Date: 2026-12-13. Source: Diogo, after the first real "Gerar com IA" run (D-049): the generated
  text felt shallow, links in the middle of the text broke the reading while the sources still
  had to show, the cards read as one more block, and moving between blocks got in the way of
  taking the content in. He called the reading screen the biggest bottleneck. D-050 is reserved
  by the objective questions slice (T7).
- Decision:
  - Study shows the whole subtopic on one sheet, in document order (spec 4.8.1 now says so). Beside
    it, "Neste subtema" lists the sections with their read marks and the one being read; a click
    scrolls to it. The block toolbar, "Li este bloco e avançar" and Bloco anterior / Próximo bloco
    are gone.
  - Read marks keep D-020's grain and endpoints, with no backend change: the section the reader
    reaches (its top above the upper third of the window) starts its reading event, once per
    section and visit, and the section's end on screen completes it. Reopening scrolls to the
    section of the latest reading event (D-017), so "continue where I stopped" still lands there.
  - In the text, a link to a source listed under "Fontes" becomes a small number that scrolls to
    that source, and "Fontes" closes the sheet as a numbered list with each full URL. Covered:
    `(fonte: <url>)`, `([site](url))`, `[label](url)` (the label stays), a bare URL and `[n]`. A
    link to anything not listed stays a link, inline code is left alone, and `[!ia]` callouts stay
    where they are (spec 4.2.8), since what they mark has to be seen in place.
  - The subtopic has three parts, as tabs that are links: Leitura, Prática and Cartões
    (`#/cartoes/<id>`). Cartões opens with a review goal, then the pending cards one at a time with
    the existing approval (spec 4.3, no "approve all"), then the active cards with the back
    folded; the reviewing itself stays in Revisões, under the caps. In reading, the "Flashcards"
    block is a pointer to that part, and reaching it marks the block read, so completion
    (spec 4.4.4) is unchanged.
  - The "Novo tema" request, which "Gerar com IA" also sends, asks for 2 or 3 subtopics instead of
    2 to 4, an "Explicação" of 600 to 1,200 words in two to four `###` parts with the why, the
    mechanism and a limit case or counterexample, an "Exemplo" commented step by step, and
    citations as `[1]`, numbered by the order of "Fontes", with no links inside the text.
- Why: one page removes every switch without touching history: the events, the read marks, the
  completion rule and resuming work as before. Numbers keep each claim checkable (product
  principle "do not treat well written text as correct") while the sentence reads through. Cards
  are reviewed, not read, so they get a place with a goal instead of a turn in the reading.
  Fewer, longer subtopics keep a round inside the 15 minute deadline.
- Cost and risks:
  - Scrolling past a section marks it read, so skimming counts. Completion still needs an attempt
    rated right or partial, which is what checks understanding (spec 4.8.3).
  - The text is fetched before the events start, so a re-import while the page is open can mark a
    section read whose new text this visit did not show (the window D-023 closed for one block
    at a time). One person, one tab: accepted, noted in the code.
  - Longer answers cost and take more, about half again by estimate; the run that prompted this
    entry has its measured cost in the admin. The prompt asks for depth, not only length; whether
    the text stops reading shallow is for Diogo to judge on the next rounds.
  - Text written before this entry keeps its inline links; they turn into notes only when their
    URL is under "Fontes".
  - Frontend only, no migration. The agent checked it by hand in Chromium at 1440x900 against the
    dev backend on Postgres 16 (scrolling through marks every section read, reopening resumes at
    the last one, a note scrolls without changing the route) and extended
    `npm run check:markdown` with the citation cases.

### D-052: Subtopic station, adaptive home resume, rich practice and contextual reviews

- Date: 2026-12-14. Source: Diogo asked for an overhaul of the study experience on top of D-051
  (PR #58) and D-050 (PR #57), focused on reading craft, active practice, continuity across a
  subtopic's parts, navigation and review context.
- Decision:
  - A subtopic's four screens (`Leitura`, `Prática`, `Cartões`, `Caderno`) share one station
    header (`SubtopicHeader`): breadcrumb, a concept sibling picker (`Subtema k de N`),
    `StudyStatusBadge`, `GeneratedByBadge`, and four part links carrying live section, question and
    card counts (`subtopic_station`), with pending cards highlighted. Confirming completion or
    finishing a part offers the next uncompleted sibling or track step (`next_for_subtopic`).
  - Reading craft on top of D-051: fenced code segments carry their fence language (`Segment.language`)
    and a copy button; clicking a citation `[n]` opens an inline source inspector card with a link
    to `#fonte-n` and a return jump to the cited passage, and programmatic jumps pause the scroll
    observer briefly so skipped sections are never marked read by accident; `###` subheadings under
    `Explicação` appear indented under `"Neste subtema"`; Focus Mode (`F` hides the sidebar, and the
    sticky aside repeats `"Sair do foco"` at its top), reading
    scale (`A-` / `A+`), a collapsible `"Ideia central"` reminder and a synthesis scratchpad live in
    `localStorage`, the scratchpad sharing the `"Explicar com minhas palavras"` draft key with
    Practice.
  - Rich Practice: question prompts and reference answers render `Segments` and `Markdown`
    (`prompt_segments`, `reference_segments`), while Diogo's own answer and past attempts stay
    plain text with their line breaks, keeping D-050's `"Gerar questões objetivas
    deste subtema"` action in the station header; on desktop, a submitted answer and its
    reference answer sit side by side; submitting `"Explicar com minhas palavras"` reveals a
    deterministic self-check mirror built from the subtopic's own `Ideia central`, `Resumo para o
    caderno` and three self-check prompts (no AI call in the study loop, D-030); post-submit tools
    let the learner consult the subtopic's `Explicação` and `Fontes` or create a manual card on the
    subtopic (`QuickCardFromPractice`, front prefilled, back left for Diogo to write since a manual
    card enters review at once), with `Ctrl+Enter` to submit, `1`/`2`/`3` to self-rate,
    `?item=` deep links from Reading and Notebook, and a one-click jump to the next unanswered
    question.
  - Adaptive `Início`, grouped navigation and Roadmap inspector: `POST /api/home/` adds `resume`
    and `flagged_subtopics` (empty during a return session, D-026) while keeping `last_stop` and
    `next_steps` unchanged. `resume` follows the subtopic last read, the same reading event as
    `last_stop`, so opening Prática or Cartões elsewhere does not move it, and it is null during a
    return session, which shows only the point where Diogo stopped (spec 4.7). It never traps the
    learner on a completed subtopic: it moves from reading to Practice when all blocks are read, to
    completion when ready, then to the next subtopic still to finish in its concept and along its
    track (or to preparing that track's next concept when it has no subtopic yet), then any
    track's next step, any other subtopic, any track concept still to prepare, or pending card
    curation, and says all is done only when none of these is left (spec 4.5.2 now says so). It
    offers `"Iniciar com foco"`, which starts the Pomodoro unless a focus round is already
    running, alongside navigation. The sidebar groups daily routine links (`Início`, `Roadmap`, `Revisões`,
    `Questões`) above `Acervo` and shows today's due count from `GET /api/nav-summary/`. Clicking a
    step on `Roadmap` opens a floating `Popover` inspector with its subtopics, leaving
    `.scenic__board` at its fixed height so D-035's foliage cutout stays aligned.
  - Side-effect-free queue peek, manual card edits and filterable `Biblioteca`: `today_queue_peek`
    and `reviews_today_peek` (`record_offer=False`) compute today's due cards for `/api/nav-summary/`
    and `SubtopicSerializer.has_cards_due` (`CardsDueBadge` in `Biblioteca`, kept separate from
    `ReviewFlagBadge`, spec 3.2 Q5) without writing `DailyReviewQueue` rows outside `Início` and
    `Revisões` (D-041). `PATCH /api/flashcards/<id>/` (`lookup_value_regex = r"\d+"`) updates `front`
    and `back` on `manual` cards only, leaving `ReviewLog`, `fsrs_card` and `due` untouched
    (spec 3.3). A manual card is fixed by editing it, so `Revisões` and `Cartões` offer
    `"Editar cartão"` on it instead of D-048's `"Reportar erro"`; a manual card reported before
    this entry returns to review once its text changes, as a re-import does for a Markdown card,
    and `Cartões` lists those under `"Fora da revisão"` with only the edit. A manual card never
    carries the subtopic's `generated_by`.
    `Revisões` shows `Área · Conceito · Subtema`, `GeneratedByBadge`, `Markdown` for cards from the
    Markdown (a manual card shows as typed),
    session progress within today's capped queue (never overdue totals, spec 4.6.4), a post-reveal
    link to the subtopic's reading and inline manual card editing. `Biblioteca` adds search,
    URL-synced filter chips (`?filtro=`), collapsible concepts and a compact row `Popover` menu.
  - No database migration in this slice.
- Why: reading, practicing and curating cards belong to one continuous loop on a subtopic; removing
  dead ends on `Início` and `Roadmap` and bringing Markdown, code and provenance to Practice and
  `Revisões` makes active recall and verification as smooth as reading, without altering FSRS
  scheduling, completion rules or history tables.
- Cost and risks:
  - `SubtopicViewSet.list` runs one read-only `today_queue_peek` and one grouped pending-card count
    per request; acceptable at v1 collection sizes, and read-only so `DailyReviewQueue` is never
    polluted.
  - Session progress on `Revisões` tracks the highest remaining count seen during the current page
    visit (`sessionTotal`), so reloading mid-session resets the bar's denominator to what remains
    today.
  - Manual card text edits keep earlier `ReviewLog` rows attached to the edited wording, matching
    spec 3.3's rule that editing a card never erases its history.
  - Tests: the agent wrote `backend/tests/test_study_station.py` (8 tests) and extended
    `backend/tests/test_home.py`, `backend/tests/test_owner_isolation.py` and
    `backend/tests/test_review_scheduling.py`.


### D-053: The navigation shows a dot for today's reviews, and no box carries a side stripe

- Date: 2026-12-16. Source: four items the review of PR #59 left open (D-052), closed in this
  thread's first slice. Diogo chose on 2026-12-16 to build the question bank slices before the
  testers start; D-054 to D-056 are reserved by the next slices of the same PR.
- Decision:
  - The "Revisões" item in the navigation shows a dot when there are cards for today, with
    "(há cartões para hoje)" for screen readers, instead of D-052's count. The count stays on
    Início and in Revisões, which record the day's queue (D-041). `/api/nav-summary/` keeps its
    fields.
  - A jump inside the reading (a section from "Neste subtema", a citation to "Fontes" and back)
    keeps the read marks paused until the scroll ends (`scrollend`, with a 2 second fallback for
    a jump that does not move), instead of a fixed 750 ms that a long smooth scroll outlasted. A
    trip to a source and back still marks nothing.
  - Cartões also lists, under "Fora da revisão", the manual cards on the subtopic's concept that
    were reported before D-052, so they can be edited back into review; they had no screen.
  - "Ideia central", "Confusões comuns" and the callouts (including `[!ia]`) lose their 3 px top
    or side rule and keep a full hairline in their own color over their tint.
- Why: a number always on screen pulls against reviewing without pressure, and a day that opened
  straight into a subtopic showed it without recording the queue. The other three were defects:
  sections marked read by a jump nobody read, cards stuck with no way back, and a stripe pattern
  `docs/design-system.md` already ruled out for quotes.
- Cost and risks: a reader who never opens Início or Revisões learns only that there is
  something, not how much. A browser without `scrollend` holds the marks up to 2 seconds after a
  jump. A concept with no subtopic still has no Cartões screen for its manual cards. Frontend
  only, no migration and no new test; checked by hand in Chromium.

### D-054: The question bank filters by format, by a right latest answer and by words in the statement

- Date: 2026-12-16. Source: "Banco de Questões com filtros avançados" in Diogo's vault, second
  slice of the question bank plan he chose that day.
- Decision:
  - Questões adds three filters to D-050's: Formato ("A a E" or "Certo ou Errado"), "Acertadas"
    in Situação (the latest answer was right, the mirror of "Erradas") and a search in the
    statement. All of them live in the URL like the others, so a filtered bank is still a link.
  - The API names the format filter `question_format`, because DRF reads `?format=` as the
    response format. The search is `q`, at most 100 characters, trimmed; a blank one filters
    nothing.
  - The search runs when the person presses Buscar or Enter, not on each key, because every
    change reloads the bank and goes back to its first question.
  - It ignores case but not accents: "acao" does not find "ação". Matching without accents
    needs the Postgres `unaccent` extension and a migration, which this slice does not take.
  - A question links only to its concept (subject), never to a subtopic, so there is no
    subtopic filter. "Gerar questões objetivas deste subtema" in Prática now opens the bank on
    the subtopic's subject, where the questions it generates land. A subject with no question
    yet shows as "Ainda sem questões" in Assunto instead of a blank choice.
- Why: the vault asked to find the questions worth redoing (wrong ones, right ones to confirm,
  one format the exam uses) without going through the whole bank. The subtopic link would only
  work for questions generated from now on and would make "Remover subtema" choose between
  blocking (409) and losing the link; the subject already answers "questions about what I just
  read".
- Cost and risks: a question generated from one subtopic shows up with every question of its
  subject. A search with a typo or a missing accent finds nothing and says so with the usual
  "Nenhuma questão com estes filtros". No migration. The agent wrote the new test assertions in
  `backend/tests/test_objective_questions.py`.

### D-055: Desempenho counts the first answer of each question per day, by discipline and subject

- Date: 2026-12-16. Source: "Estatísticas e Gráficos de desempenho" in Diogo's vault and T8 in
  `docs/plan-testers.md`. The plan held T8 until the testers asked for it; Diogo chose on
  2026-12-16 to build it before they start.
- Decision:
  - Questões gains part links, "Banco" and "Desempenho", like a subtopic's station; the
    navigation keeps "Questões" marked and gets no new entry. Desempenho lives at
    `#/desempenho` and reads `GET /api/objective-questions/performance/`, which writes nothing.
  - For each discipline and each of its subjects it shows answers and accuracy over the last 7
    and the last 30 days in `America/Bahia` (today and the 6 or 29 days before).
  - One answer counts per question per day, the first. The key shows right after each answer
    (D-050) and "Erradas" invites an answer again at once, so counting every answer would
    measure memory of a key just seen; counting only the latest would hide the mistakes. A
    retry on another day counts again. This is the rule `late_card_accuracy` uses for cards.
  - A percentage shows only from 5 answers; below that the screen shows how many answers there
    were. The rule lives on the server (`questions.MIN_ANSWERS`), with the count always shown.
  - Questions reported with "Gabarito errado" leave the count, since their key is in doubt;
    their answers stay in history.
  - Order is by name, never by accuracy. The bar is one color whatever the score and repeats
    the number beside it, hidden from screen readers. No chart of days, so a day without
    answers never shows as a gap. Each subject links to its wrong questions in the bank.
  - The screen works from 360 px wide, like the bank.
- Why: the vault asked to see where the knowledge stands per discipline before an exam. Counting
  the first answer of the day is the most honest number that still lets a later retry show
  progress.
- Cost and risks: the number of answers is lower than the clicks a person remembers, and the
  intro says why. A reported question that the admin reactivates brings its old answers back
  with their old result. Tests written by the agent in `backend/tests/test_objective_questions.py`
  (Bahia day edges, first answer per day, the 5-answer minimum and name order, reported
  questions, another person's answers). No migration.
- Note: the day answers count on is changed by D-083.

### D-056: Cadernos freeze the bank's questions under a name, and a simulado hides the key until it is handed in

- Date: 2026-12-16. Source: "Cadernos de Questões Personalizados" and "Gerador de Simulados" in
  Diogo's vault, and T9 in `docs/plan-testers.md`. Diogo's choice that day named "cadernos com
  simulados", which is his ok for the scope: `docs/plan-testers.md` section 2 had left saved
  question notebooks out ("the filter lives in the URL"); this entry supersedes that line.
- Decision:
  - Names. A "caderno de questões" is `QuestionCollection` in the code, because "caderno"
    already names notebook mode (D-036, `#/caderno/<id>`); the screen always says "caderno"
    inside Questões. A simulado is `MockExam`. Both live in the `content` app, each with an
    `OWNER` path, so isolation, the personal export and the backup take them in.
  - Caderno. "Salvar como caderno" in the bank freezes, under a name unique per person, the
    questions the current filters show (at most 200), so its size and progress stay put while
    the bank grows. Choosing it in the new "Caderno" filter shows only its questions, and the
    other filters still work inside it. Deleting a caderno keeps its questions, every answer and
    the simulados drawn from it.
  - Simulado. Under the new part link "Simulados", a simulado draws at random up to 10, 20, 30 or
    50 questions from the whole bank or one caderno, with no time limit or with 30 minutes to 4
    hours. All its questions are on one page; each choice is saved as a draft that can change,
    and nothing shows the key, the explanation or the basis until it is handed in. The server
    holds the end time: a choice after it is refused, and the first read after it hands the
    simulado in with what was marked.
  - Handing in turns each marked choice into an ordinary `ObjectiveAnswer`, each with its own
    completed `objective` event, through the bank's `record_objective_answer`. So a simulado
    counts for the day of use like the bank, feeds Desempenho and moves questions between
    "Erradas" and "Acertadas". `ObjectiveAnswer` gets no new column: the link lives on the
    simulado's item, which keeps the draft choice and points at the answer.
  - The result shows right answers over the questions that count, in all and per discipline,
    then each question with its key, the person's choice, the explanation and the basis, and
    "Gabarito errado". A blank counts as wrong. A question taken out of the bank while the
    simulado was open is skipped and does not count, and the result says so.
- Why: a frozen caderno is what concurseiros know from the sites the testers use, and it is the
  natural source for a simulado; a saved filter would change under the person's feet. Drafts on
  the simulado keep history create-only: an answer exists only once it is final.
- Cost and risks: a simulado's answers carry the moment it was handed in, so one left open with a
  time limit and read days later counts as answered on that later day. A simulado without a time
  limit that is never handed in records nothing. Choices are saved one request at a time; a
  failed save shows under its question and is undone on screen. One additive migration (content
  0013, four new tables, no change to an existing column). Tests written by the agent in
  `backend/tests/test_mock_exams.py` (the frozen caderno, the hidden key and the answers at the
  end, the time limit, a question reported mid-simulado, drawing from a caderno, another
  person's rows, the export).
- Note: the day an expired simulado counts on is superseded by D-091.

### D-057: Testers set their own password from a one-time link, and a username locks after five misses

- Date: 2026-12-16. Source: `docs/plan-login.md`, which Diogo accepted with "siga" the same day
  (slices A1, A2 and A4). It amends D-044's "no password reset by link"; everything else in
  D-044 holds.
- Decision:
  - Accounts are still made only by Diogo in `/admin/`, now without a password. The admin action
    "Gerar link de acesso" shows a link `/#/acesso/<uid>/<token>` built with Django's
    `default_token_generator`. The token sits after the "#", and the screen sends it in a POST
    body to `POST /api/auth/access/`, so no access log holds it. It dies once the password
    changes, at the next sign-in, or after `PASSWORD_RESET_TIMEOUT`, set to 2 days.
  - The screen "Criar sua senha" shows the username, the password rules, "Mostrar senha" and the
    data note (what is stored, where, who can read it, how to ask for deletion). Saving runs the
    same validators as the admin and signs the person in. A forgotten password is the same action
    again; the login screen says so. There is still no email and no sign-up page.
  - Five wrong passwords for one username lock it for 15 minutes from the last try, in the app
    (429, "Muitas tentativas...") and in `/admin/`, because the check lives in the auth backend
    (`config.auth.ThrottledBackend`). The count lives in Django's default cache, per gunicorn
    worker. A right password, or a new password from a link, clears it. Each miss is logged with
    the username, never the password.
  - No site may frame the app: `XFrameOptionsMiddleware` for Django's responses, the same header
    from nginx for the screens. HSTS for one day over https; it rises to a year after a week
    without problems.
  - `manage.py delete_owner <username>` lists a person's rows per model and, with `--confirm`,
    deletes them, children before parents, and then the account. It refuses a superuser. This is
    the one place where attempts and review logs are deleted (spec 3.3 keeps the app from doing
    it): an explicit request of the person, run by Diogo. Daily exports keep the data until they
    expire (30 days), and the note says so.
- Why: Diogo no longer types or sends anyone's password, a tester can recover with no email
  service, and the first-access note can promise deletion because the tool exists. No new
  dependency and no migration.
- Cost and risks: a link read by someone else within 2 days takes the account (the tester then
  sees "Este link não vale mais" and tells Diogo). Anyone who knows a username can lock it for 15
  minutes. With two workers the real limit is up to ten misses, and a restart clears the count.
  Diogo is the only way to recover access. Tests written by the agent:
  `backend/tests/test_access_link.py`, `test_delete_owner.py` and three in `test_login.py`.

### D-058: A second theme, Grafite e Lavanda, chosen in Configurações and kept in the browser

- Date: 2026-12-16. Source: Diogo asked for "um outro tema para o site, seguindo essa versão mais
  escura", with four reference images and a palette from his Codex session (Início, Roadmap,
  Biblioteca, Revisões). This lifts the "light theme only in v1" rule of `AGENTS.md` on his
  request. D-057 is reserved by the login plan (PR #61).
- Decision:
  - The light theme stays the default. The dark one is the same set of color tokens redefined
    under `:root[data-theme="dark"]` in `tokens.css`: graphite `#1C1C23`, raised `#292931`,
    divider `#49444F`, pearl `#F0EDF3`, grey lilac `#B9B2C2`, dusty lavender `#C5B6DA` for
    actions, links, focus and progress, aubergine `#4B415D` for the current page in the
    navigation. Type, spacing, shapes and components are shared; no screen has its own dark rule.
  - Success, error, warning and info keep their hues, lightened for the dark surface, so lavender
    never stands in for a state.
  - Four tokens were added so the screens stay token-only in both themes: `--color-on-amber` (the
    arrow in the way-forward disc), `--color-nav-current` and `--color-nav-current-text` (the
    current page, which the light theme keeps on the primary green), `--color-emblem` (the owl,
    now a CSS mask instead of an `<img>`), plus `--shadow-board` and `--scene-filter`.
  - Início and Roadmap keep their panoramas: in the dark theme a CSS filter (brightness, less
    saturation, a small hue shift) turns the sunset into a graphite and mauve dusk, on the photo
    and its foliage alike, so they stay aligned. No new image.
  - Configurações has an "Aparência" panel with one switch. The choice is saved in the browser
    (`localStorage`, key `athenas-theme`), not in the API, and an inline script in `index.html`
    applies it before the first paint, so any screen, including one shown before an account
    exists, opens in the chosen theme without a flash.
  - The dark tokens apply on screen only: printing the notebook keeps the light tokens.
- Why: redefining tokens is the shortest change that themes every screen at once, because the
  screens already use only tokens. A browser preference needs no migration in the month of use
  and works before login.
- Cost and risks: the theme does not follow the person to another browser and is not in "Baixar
  meus dados". The filtered panoramas approximate the reference images, which show a painted
  dusk; a dedicated dusk photograph per scene would be closer. The theme does not follow the
  system's `prefers-color-scheme`. Frontend only, no migration and no new test; checked by hand
  in Chromium at 1440x900 in both themes.

### D-060: Drafts belong to an account, an ended session asks for the password over the screen, and a deploy reaches returning browsers

- Date: 2026-12-25. Source: the audit Diogo asked for before the testers start, on a local copy
  with synthetic accounts, and an independent review of its first fixes. Only what loses, exposes
  or blocks was fixed; the rest is a list in the pull request.
- Decision:
  - The drafts of "Novo tema" and of "Gerar questões" are kept in the browser under the account's
    name. Before, the next account in the same browser saw the last one's theme and pasted answer.
    The drafts of Prática and Biblioteca stay as they are: their keys are subtopic ids, which
    belong to one account.
  - Leaving an account also clears the address, which can hold a search or an area's name. A tab
    that comes back into view starts over when another account signed in meanwhile.
  - The session stays at two weeks (D-057, docs/plan-login.md 3.6), so in a 28 day test everyone
    meets its end. A request refused for that shows the sign-in over the open screen and goes again
    once the same person is back, so the answer being saved is saved. The screen below is covered
    and inert, never hidden: Leitura measures its sections to tell which ones were read.
  - In a simulado the picks of one question go to the server one at a time, in the order they were
    made, also after leaving the screen and coming back, and handing in waits for all of them. If
    one is lost meanwhile, the simulado stays open and says so.
  - A card cannot be rated while a card form is open on the same screen (Prática and Revisões),
    because rating takes the unsaved text away.
  - A used access link offers the way to the sign-in: it is the only address a tester was sent.
  - nginx compresses text, keeps the hashed files of `/assets/` for good, makes the browser ask for
    `index.html` on every visit and answers 404 for a file of an older build.
- Why: each one was reproduced on the build in production or, for the first fixes, on the branch.
  Repeating the refused request in `api.js` covers every screen at once; a longer session would
  only move the day it happens.
- Cost and risks: an unsaved "Novo tema" draft written before this version stays in the browser but
  no longer shows, because nothing says whose it was. With a dead connection, handing in a simulado
  waits until the browser gives up on the pending pick. "Baixar meus dados" is a plain link, so it
  does not bring up the sign-in. The ended screen stays in the page's memory under the sign-in until
  someone signs in or the tab closes. Frontend and nginx only: no migration, no new dependency and
  no new automated test (`AGENTS.md`); checked by scripts in Chromium at 360, 390 and 1440 px, not
  on a real iPhone.

### D-061: A tester's 28 days start at their first sign-in, and the phase needs 2 of the 3 testers

- Date: 2026-12-25. Source: section 7 of `docs/plan-testers.md`, which asks for this entry before
  anyone starts. Diogo asked for the launch's open items to be closed. The agent took the plan's
  recommended reading and filled what it left open, listed apart below. D-059 (first courses) is
  reserved by a parallel PR.
- Context: `day28` counted every account from Diogo's day 1, 2026-10-17 (D-029). That window closed
  on 2026-11-13, so a tester would read "hypothesis not confirmed" on their first day. D-046 left
  this for the launch.
- Decision, as the plan has it:
  - Window: four blocks of 7 Bahia days per tester, from the day of their own first sign-in. A day
    of use is D-038's: a Bahia day with at least one completed activity, of any kind.
  - A tester meets the bar with 3 or more days of use in at least 3 of their 4 blocks.
  - The phase works if at least 2 of the 3 testers meet the bar. Diogo is not one of the three: his
    month keeps D-010, D-029 and D-038 as they are.
  - At the end each tester answers five short questions (what they used, what they missed, what
    they used instead).
- Decision, filled by the agent:
  - No extension and no tie-break, so 2 of 4 blocks does not meet the bar. The plan counts "their 4
    blocks", and D-010's 14 extra days allow no new features, which does not fit three windows that
    start on different days.
  - The three are the first three people invited. Someone who never signs in, stops or asks to be
    deleted still counts in the 3, so a no-show cannot improve the result afterwards.
  - Each of the three has 14 days, from the first of these sign-ins, to sign in too. Whoever comes
    later can use the app, but did not meet the bar. Meeting it takes at least 17 days, so the list
    closes before anyone can have met it.
  - The phase is read when those 14 days are over and every window that started in them has ended,
    or sooner if nothing still open can change the result.
  - Days a tester could not use the app (an outage, a lost password) stay in their blocks. The
    verdict names those days, the features that shipped inside the windows and any reminder to use
    the app that Diogo sent. None of them changes the reading.
  - At least 2: the phase worked. The portfolio phase comes next, as in D-010; inviting more people
    is a new decision (`docs/plan-login.md` 3.1).
  - Fewer than 2: the phase did not work. A written diagnosis from the session events and the
    answers comes before any new feature, and the next decision is Diogo's, as in D-010.
  - The five answers explain the numbers and do not change the reading.
  - This repository is public, so the verdict says tester A, B and C and the blocks each one met,
    never a name, a username or a date.
- How it is computed: the first sign-in is the account's first session event, because the access
  link (D-057) opens Início, which records `app_opened`; Django's `last_login` keeps only the
  latest. Someone who closes the page before Início loads has no event yet, so their window starts
  at the next visit. No new column and no migration. `day28 --user <username>` prints the four
  blocks, the support metrics over the same days and whether that tester met the bar. A superuser
  is read as Diogo. One run per tester; the 2 of 3 and the 14 days are checked by hand.
- Why: a rule written after the first numbers bends to them (D-010, D-038), and one shared start
  date would take days away from whoever signs in later.
- Cost and risks: signing in with a tester's own link to try it starts their window, so try links
  with a throwaway account (`docs/hosting.md`). The three know Diogo and may use the app as a
  favor: "works" means at least 2 of these 3 used it on 3 or more days in 3 of their 4 weeks, not
  that strangers would. Tests written by the agent: `backend/tests/test_day28_metric.py` and
  `test_owner_isolation.py`.

### D-062: A deletion on request also clears the admin's log, and no export outlives 30 days

- Date: 2026-12-25. Source: the review of the launch PR (#64) compared the first-access note with
  the code. The note says that the account and the data go at once and the daily copies within 30
  days, and two details made it false. It amends D-047 and D-057.
- Decision:
  - `delete_owner` also deletes the rows about that account in the admin's log of actions. Django
    keeps the username in them, and creating an account in `/admin/` writes one.
  - An export is kept for an hour less than 30 days, so the daily run of its 30th day removes it.
    With the full 30 days, a run that started a little earlier than the one that made the export
    left it for a 31st day.
  - Restoring an export made before a deletion brings the person back, so `delete_owner` runs
    again after it (`docs/hosting.md`).
  - Diogo's data goes into the host (T5) before the first tester signs in, or not with
    `loaddata`: it overwrites the rows that have the same ids, whoever owns them.
- Why: the note is what a tester reads about their data, so the code has to do what it says.
  Changing the code leaves the note and the testers' guide as they are.
- Cost and risks: the 30 days depend on the daily run. If the `backup` service stops, its exports
  stay until it runs again, and it never removes the newest one. A wrong password still leaves the
  username in the host's logs until they expire. Tests written by the agent: one in
  `backend/tests/test_delete_owner.py` and one in `test_backup.py`.

### D-063: Athenas is for studying any subject, and exam prep is one use of it

- Date: 2026-12-25. Source: Diogo, in the project chat ("percebi que o Athenas acabou ficando
  muito focado pra concursos. Gostaria que ele fosse um app pra estudos no geral [...] nao precisa
  descartar as mecânicas criadas para a área de concurso, mas seria bom não generalizar"). It
  amends D-042 and D-050 where they assume that the person studies for a public exam.
- Decision:
  - The board of "Gerar questões" is optional. Without one, the request names no board, the
    question is kept with an empty one and shows no "Estilo" tag, and Questões has no Banca filter
    until a question in the bank has a board. Certo ou Errado names Cebraspe only when the person
    types it.
  - What Claude is told fits any subject: the official text in force for a law or a rule, and the
    primary source or the reference work for the rest. The check answers as someone who knows the
    subject, not as a candidate. The basis, the blind check as the gate, the quota and no real
    exam questions stay as in D-050.
  - With nothing to resume and no subtopic yet, Início asks "O que você quer estudar?" and opens
    Novo tema, with Questões beside it. It used to open the Biblioteca, which is empty in a new
    account. Someone who has subtopics and has not read any still goes to the Biblioteca:
    `POST /api/home/` gains `has_subtopics` to tell one from the other.
  - The exam mechanics (both formats, cadernos, simulados, Desempenho and the courses) stay for
    everyone, with no switch.
  - What someone studies for belongs to the theme (its goal) or to the question (its board), never
    to the account. There is no "concurseiro" profile: the same person studies for an exam and
    learns a language.
- Not decided here: new functions for the general public. They change the scope, so each one waits
  for Diogo's choice and gets its own entry.
- Why: someone who does not study for an exam could not generate one question without naming a
  board, and their first screen led to an empty Biblioteca. Novo tema, reading, practice, cards,
  reviews and the Roadmap already served any subject, so the entrance is what had to change.
- Cost and risks: outside law the source is less firm than an article, so a wrong key may pass the
  check more often; "Gabarito errado" is still the guard. No run with the new wording has reached
  the real API, because the session that wrote it had no key: the first one on a subject outside
  law is the one to read question by question. The testers' guide and video still show the board
  as required and speak to exam candidates. Questions made before keep their board. No migration.
  Tests written by the agent: `backend/tests/test_objective_questions.py` and `test_home.py`.

### D-064: A theme can come from the person's own text, pasted into Novo tema

- Date: 2026-12-25. Source: Diogo's choice on the decision card that followed D-063 ("Base neutra +
  meu material"). It is the first new function for the general public, and extends D-040 and D-049.
- Decision:
  - Novo tema gains "Seu material", an optional field for a class, an article or a handout, up to
    60,000 characters (about 20 pages). The text opens the same request, for "Gerar com IA" and for
    "Copiar pedido"; the answer, the check, the save and the pending cards do not change. With the
    field empty, the request is the one it was before, to the byte.
  - The track then follows the text, in its order: 1 to 5 concepts by its size, and no subject it
    does not treat. One round still writes one concept, so the text stays in the screen's draft for
    the next one, until a link opens the screen for another track. A longer text goes in parts, into
    the same track: the screen says so and sends nothing, instead of cutting it.
  - The text is the main source, and the web only checks it and explains what it mentions. What
    comes from it carries no number, and "Fontes" ends with `- Material próprio: <tema>`, also with
    no number, so an AI that counts it never shifts the numbers of the links. A page that
    contradicts the text becomes a `[!ia]` callout with both sides, never a silent correction.
  - The check takes that line as a source, and "Copiar pedido de correção" repeats it in a round
    with a text, where asking only for a link would invite a made-up one. The warning itself does
    not name it, because an AI that had no text would then claim there was one. The reading shows
    sources with no link under the numbered ones; it used to drop them as soon as one source had a
    link.
  - The text is something to study, never orders to the AI: the request and the system prompt say so.
  - The server takes requests of up to 80,000 characters, from 20,000 (D-049).
  - Calls with the web tools turn prompt caching on. Each search and each opened page rereads the
    whole prompt, and from the cache it costs a twentieth of the price. The cost column now prices
    what is written to the cache and read from it. The blind check of D-050 is one pass with no
    tools, so it stays without it.
  - The field says where the text goes: to Anthropic, or to the AI the person pastes the request
    into.
- Left out: PDF, photo, a link in place of the text, and a theme taken from the text by itself. Each
  waits for someone to miss it.
- Why: whoever studies for a class or a job already has the text and wants to remember it, and Novo
  tema could only write from the web. Reading, practice, cards and reviews work on any text, so one
  field in the request is the smallest step. Saving the text as it is would skip the questions and
  the cards, which are what the cycle runs on.
- Cost and risks: a mistake in the text that the AI does not notice becomes a card, and the reading
  cannot tell a sentence taken from the text from one the AI forgot to cite. A text at the limit adds
  about US$0.15 to a run by the published prices, and would add up to US$1.40 without the cache;
  neither was measured. No run with a text, and no call with the cache on, has reached the real API,
  because the session that wrote them had no key: after publishing, make one run and read its row in
  the admin before anyone else uses it. A signed-in person can now send Claude four times more text
  of any kind, three times a day. The text is kept in the run's row, so it is in the person's own
  export, in the backups for 30 days and within the admin's reach, and `delete_owner` removes it. No
  migration. Tests written by the agent: `backend/tests/test_generation.py`,
  `test_objective_questions.py` and `test_theme_import.py`.

### D-065: The review screen says what Parcial is for

- Date: 2026-12-26. Source: Diogo's choice on the decision card of that day ("Incluir antes dos
  links"), which asked whether this line should go in before the testers get their links. It is
  idea A2 of the study plan written from the neuroscience research. Spec 4.6.2 names the three
  ratings and maps parcial to Hard, and gives the screen no words about them.
- Decision:
  - Under the three rating buttons, the review screen shows one line: "Parcial é para quando você
    lembrou com esforço. Se faltou o essencial, marque Errei."
  - It is plain text inside the "Como foi?" group, there on every card once the answer is shown:
    no tooltip, nothing to open or to dismiss, so a phone shows what a desktop shows.
  - Nothing else changes. The labels, the keys, the mapping to Py-FSRS and the scheduling stay as
    spec 4.6.2 and D-025 have them. Practice keeps "Parcial" for an answer that was partly right
    (spec 4.8.3); the line is on the review screen only.
- Why: in everyday Portuguese "parcial" reads as "I got part of it", and Py-FSRS takes Hard as a
  recall that worked. On a new card rated Acertei three times, each time when it came due, the
  fourth rating sets the next review 10 minutes later for Errei, 32 days later for Parcial and 46
  days later for Acertei (through `rate_card`, retention 0.9, fuzzing off; the app's fuzzing moved
  the 32 days between 28 and 37 in 2,000 runs). A card whose core was missed would leave for a
  month. The testers' guide and the presentation video do not explain the ratings, so the screen
  is the only place that can.
- Cost and risks: nobody has measured how Parcial is used, so the gain is a guess, and the line
  stays on screen for someone who no longer needs it. "O essencial" is left to the person's own
  judgment. It goes in before the testers get their links: published after a tester's first
  sign-in, it would change the screen inside that tester's 28 days (D-061). The video shows the
  review screen without it. Renaming the rating or changing what it maps to would change spec
  4.6.2 and is not decided here. No migration and no new test: it is screen copy.

### D-066: The session opens with the day's reviews, in one touch

- Date: 2026-12-26. Source: Diogo's request to implement the study plan (thread "Implementar as
  melhorias do estudo"); the option taken is the plan's recommendation (C3 and the first part of
  H5), and it stands only when Diogo merges this PR.
- Decision:
  - It changes spec 4.5.2 and the order of the home screen in D-052. While there are reviews for
    the day, Início leads with the warm-up: "Revisar" opens the first card, and the opening lines
    say how many cards there are and what comes after. "Continue de onde parou" becomes the second
    action ("Pular para a leitura", or the wording of its step), so the warm-up is skipped in one
    touch. With no reviews, Início leads with the same step as before.
  - The number is the one Início already showed, within the caps and never the overdue total (spec
    4.6.4). "Revisões de hoje" stays on the board as the count, with no button of its own.
  - "Iniciar com foco" starts the Pomodoro and opens the warm-up while there is one.
  - D-026 stays as it is. In a return session the reviews come first, at most 5, because finishing
    another activity ends it, and the second action is the point where the person stopped. No text
    mentions the absence.
  - The end of the review queue leads to the focus step instead of back to Início.
  - `GET /api/session/` answers what is left of the warm-up and the focus step. It records nothing
    of the day: `app_opened` is recorded only by `POST /api/home/`, and the day's offered queue by
    it and by Revisões (D-041). `POST /api/home/` gains `warmup`, and its `resume` in a return
    session is now the last stop as a reading step, which the screen used to work out by itself.
- Left out: the questions missed on another day (`missed` answers 0 until D-067), closing the
  session, and a session sized to the time the person has. No setting turns the warm-up off.
- Why: the firm reason is practical, people reach their reviews when the session opens with them.
  Recalling what was studied has strong evidence; putting it at the opening is a design choice, with
  medium to weak evidence.
- Measures it should move, both read-only (spec 4.11.3): the share of the day's capped reviews done
  (`reviews_done`), up, and the seconds from opening the app to starting an activity
  (`open_to_start`), down. The failure threshold and the guard are written here before publishing,
  after the baseline is measured.
- Cost and risks: someone who opens the app to read now meets the reviews first, and one more step
  before the new content can cost constancy. The day-of-use metric (D-061) can rise without more
  study, because a first unit now ends in minutes, so minutes and items per day are read with it. No
  migration. Tests written by the agent: `backend/tests/test_home.py` and
  `test_owner_isolation.py`.

### D-067: A question missed on another day returns in the warm-up

- Date: 2026-12-26. Source: Diogo's request to implement the study plan (thread "Implementar as
  melhorias do estudo"); the option taken is the plan's recommendation (id C1, minimal version), and
  it stands only when Diogo merges this PR.
- Decision:
  - It moves one narrow form of history-based recommendation into scope (spec 2.2): questions missed
    on another day return in the warm-up. Spec 2.2 asks for Diogo's ok for any change to that list,
    so this entry stands only with his ok at merge. Every other history-based recommendation stays
    out.
  - An objective question is on the list when it is in the bank and its latest answer, given on a
    Bahia day before today, was wrong or marked "Chutei" (D-071). Answers from a simulado count like
    any other (D-056).
  - An open question of Prática is on the list when it is not archived, has a reference answer, and
    its latest attempt, made on a Bahia day before today, was rated "Errei".
  - Answering it again takes it off the list. Wrong again, or guessed again, it returns the next
    day. The list is derived on every read: no table, no date and no migration.
  - At most 5 a Bahia day (`MISSED_CAP`, a constant and not a setting), objective and open together.
    Objective questions come first, then open ones, each block with the longest waiting first. One
    of the day's list redone today keeps its slot, also when it is contested right after. What is
    beyond the cap waits and is never counted on a screen; redoing it by another way (a simulado,
    "Erradas", Prática) takes no slot from the day's list.
  - A return session has no such questions. Finishing any activity other than a review ends it and
    lifts its cap of 5 reviews (D-026). Once it ends, the list is back, as the normal caps are.
  - `GET /api/session/` and `POST /api/home/` carry the count left and the next one in `warmup`
    (D-066). Início names both parts, as in "3 cartões e 2 questões para refazer". "Revisões de
    hoje" keeps counting cards only (D-005, spec 4.6.4), and so does the dot in the navigation.
  - Questões gains "Para refazer" in Situação, which opens the day's list; the other filters only
    narrow it, and never bring in what the cap left out. Its end leads to the next step of the
    session: the open questions to redo when there are any, also when an objective one was skipped
    and stays on the list, and then the focus step. With no objective question left the list says
    so and offers the same step, because an open one may still wait in Prática. In Prática, a
    question answered again offers that next step too, and never the objective list: what was
    skipped there stays in the warm-up of Início.
  - The help of "Chutei" now says that the question returns on another day.
  - The notebook's question still never looks at earlier answers (D-036).
- Left out: scheduled dates and a ladder of intervals (the full version, a later wave); "Parcial" and
  "Explicar com minhas palavras", which do not bring anything back; a setting for the cap; any
  count of what waits.
- Why: today only cards come back by themselves, and a missed question depends on the person
  remembering the "Erradas" filter. Trying again on another day, with feedback, has medium to strong
  evidence in the plan's sources.
- Measure it should move, read-only (plan, "Como medir se funcionou"): recovered misses, the questions
  answered wrong that were answered right on another day, read together with how many were never
  redone. It takes the first answer of the day, as in D-055, and leaves contested questions out. The
  failure threshold and the guard are written here before publishing, after the baseline is
  measured.
- Cost and risks: for open questions the self-assessment decides what returns, so a generous judge
  gets less back. Repeating the same question can teach its answer and not the idea, and on a repeat
  the explanation adds little over the key. More steps before the new content can cost constancy, so
  the block is capped and skipped in one touch. A timed simulado left open is handed in by the
  first read after its time, and its answers carry that moment (D-056): read on a later day, they
  count as given on that day, which can take questions off that day's list with nothing redone. Two
  more queries on each load of Início and of the session. Tests written by the agent:
  `backend/tests/test_missed.py`.
- Note: what is on the list, "Parcial" staying out and the order are superseded by D-075, and when
  a return session shows the list by D-082.

### D-068: The reading ends in recall, with the text out of sight and one touch to skip

- Date: 2026-12-26. Source: Diogo's request to implement the study plan (thread "Implementar as
  melhorias do estudo"); the option taken is the plan's recommendation (id N1), and it stands only
  when Diogo merges this PR.
- Decision:
  - It extends D-052 and spec 4.8.1 and 4.8.3: "Explicar com minhas palavras" becomes the end of the
    reading. Under the last section, "O que ficou da leitura?" leads with "Escrever o que lembro",
    which opens Prática's explanation form, focused and worded for this moment
    (`?item=explicacao&de=leitura`). It is the same attempt, event, draft and self-assessment: no
    second form, no new kind of attempt and no new endpoint. The link to it inside the reading's
    Prática section is gone, so the page has one invitation.
  - Nothing waits for it. "Pular para as perguntas" leads to Prática with nothing open, or to
    Cartões when the subtopic has no question, and "Pular" in the form keeps what was typed as a
    draft. Read marks, questions and the completion suggestion work the same for someone who always
    skips. While completion is suggested there, "Concluir subtema" is the secondary button, so the
    reading ends in one primary. In Prática it is secondary too while an answer form is open.
  - Someone who already wrote an explanation is led to the questions, with "Escrever de novo" as the
    quiet option. A completed subtopic keeps its next step first. The reading's payload gains
    `explained` for that. A subtopic with no content has no such panel.
  - After sending, the mirror of D-052 reads "Confira e complete": the core of the text beside the
    answer, then the rating. Completing means comparing and, if wanted, a new attempt; an attempt is
    never edited (spec 3.3). A text with neither "Ideia central" nor "Resumo para o caderno" has no
    core to show, so the mirror links to the reading and the answer waits, already sent, for the
    rating.
  - The side panel's scratchpad becomes "Notas da leitura", with its own key in the browser
    (`athenas:notas:<subtopic>`), and stops being the explanation's draft. The notes stay out of the
    recall form and come back beside the answer after it is sent, labeled as written with the text
    in view. They stay until the person erases them.
  - Text already stored under the shared key stays where it is, as Prática's draft, because nothing
    says on which screen it was typed. While a draft is there, "Notas da leitura" opens by itself and
    links to it. So an old note may still show up once in the recall form, which is better than
    losing it.
  - Once an item in Prática is saved or closed, its address drops `?item=`, so a reload does not ask
    for the same step again.
  - D-021 is unchanged and is why the step ends in a rating. D-024 is unchanged too; its cost is
    below.
- Left out: a pause per section (N2), checking by key ideas (N6), a line saying why the step helps
  (H8), and any change to the completion criteria.
- Why: reading, reciting and then checking has medium evidence, and explaining in one's own words
  medium to strong. With the notes prefilled, the step would be copying, not recalling.
- Measure it should move, read-only (spec 4.11): readings followed by an explanation of the person's
  own, up. Before measuring, "reading finished" and the window until the explanation have to be
  defined from the events, because the read mark goes away when the text changes, and scrolling
  through counts as reading. The failure threshold and the guard are written here before publishing,
  after the baseline is measured.
- Cost and risks:
  - It is the step with the most friction in the plan, and more steps can cost constancy.
  - A recall written right after reading tests recent memory and flatters the self-assessment.
  - An explanation rated "Parcial" with the text still fresh already brings the completion
    suggestion with no question answered (D-024). Recall as the default end makes that path the
    common one. Changing the criteria is v1 scope (spec 2.2) and waits for Diogo; N6 is the planned
    guard.
  - Opening the form and skipping leaves an `explanation` event without `completed_at`, which the
    metric reads as abandoned (D-021).
  - Notes live in one browser, as the drafts do, and are not in the backup. No migration.
- Tests written by the agent: `backend/tests/test_study_reading.py`.

### D-069: The session closes with one recall, the next step and the day of return

- Date: 2026-12-26. Source: Diogo's request to implement the study plan (thread "Implementar as
  melhorias do estudo"); the option taken is the plan's recommendation (item C5), and it stands only
  when Diogo merges this PR.
- Decision:
  - It changes spec 4.5.2 and D-052: on a day with an activity completed, a completed subtopic no
    longer leads with the next one. Leitura and Prática lead with "Fechar a sessão", and the next
    subtopic stays beside it as a text button. On a day with nothing done yet they lead with the
    next subtopic, as before. Pending cards are offered as before. It adds the closing to spec 4.5
    and one table to spec 3.2.
  - The recall ("o que ficou de hoje?") is kept in a new create-only table, `SessionRecall` (owner,
    text, created at), one row per save. It is not an `Attempt`, which needs a subtopic and a
    self-assessment, and there is nothing to rate here. It is not a `SessionEvent`, so closing cannot
    make a day of use by itself (D-061) and cannot end a return session (D-026). Leaving without
    writing stores nothing.
  - `POST /api/session/recall/` only creates: text is required, up to 10,000 characters, and nothing
    lists, changes or deletes a recall. The person finds it in "Baixar meus dados".
  - The day of return is the next Bahia day, always after today, on which the review queue has a
    card, read from what is already stored. It is tomorrow when an active card is due by the end of
    tomorrow, with the ones the cap left out, whose past date is never rewritten (D-011), or when
    cards never reviewed wait for the new card cap. Otherwise it is the day of the earliest due date
    among active cards. With no such card the line does not show. Someone who set the new card cap to
    0 takes no new card, so those do not count. In this wave only cards have a day of return.
  - `GET /api/session/closing/` answers that day, the resume step and whether today already has a
    recall. It writes nothing. The screen shows the day in words, "amanhã" or the weekday and date,
    with no number of cards.
  - The screen (`#/fechar`, outside the navigation) has the recall, "Por hoje está bom.", the next
    step as text, the day, a line about waiting some minutes before a similar subject, a line that
    leaves repeating for tomorrow, and a link back to Início. When everything is done the next step
    would be exploring courses, so that line does not show.
  - The draft stays in the browser per account until it is saved (D-060). An error keeps the text.
  - `GET /api/session/`, `POST /api/home/` and the subtopic screens gain `studied_today`: an
    activity was completed today, and opening the app is not one. With it, the end of a step offers
    a quiet "Fechar a sessão" beside the focus step, and Início shows "Encerrar por hoje" once the
    warm-up is empty. Neither shows on a day with nothing done, nor beside a step of the warm-up.
  - Closing is the step itself, under "Por hoje está bom.", only when no step of the session is
    left. A step that was only passed over still counts as left: reviews skipped at the opening, or
    a focus step that is the screen already open. There the quiet "Fechar a sessão" shows beside
    what the screen itself offers: "Responder próxima", "Concluir subtema" or, with every question
    tried and none passed, only the items, which stay open to a new attempt.
  - In Prática that end of a step shows under a question answered again (D-067) and under the last
    item left to answer. On a completed subtopic it stands in for the bar of next steps while it
    shows, so the screen has one group of them; when the session cannot be read, the subtopic's own
    next steps show in its place. The bar also waits while an answer form is open, which holds the
    screen's primary action.
- Left out: reading earlier recalls in the app, what the person got right today (H7), the line of
  reason per step (H8), and a day of return for questions. The end of Cartões still leads with the
  next subtopic, because it closes a part and not a subtopic.
- Why: the plan ends the session with a recall because retrieving what was studied has strong
  evidence, and stops offering a new subject at the moment the person could rest. A quiet pause has
  medium evidence and a small effect, so the text says it can help and promises nothing.
- Measure: none of the plan's measures names C5 alone. The natural read-only one is the days of use
  that end with a saved recall over the days of use. The guard is the days of use per block (D-061):
  a function that teaches more and drives the person away loses. The failure threshold and the guard
  are written here before publishing, after the baseline is measured.
- Cost and risks:
  - The routine "warm up, focus, close" was never tested as a package, and one more step may cost
    constancy.
  - `studied_today` follows the day an activity was completed. A timed simulado left open is handed
    in by the first read after its time (D-056), so opening Simulados on a later day can make that
    day one with an activity completed, with nothing else done.
  - The recall is personal writing kept on the server. It is in the person's export, in the daily
    backups for 30 days and within the admin's reach, and `delete_owner` removes it (D-057, D-062).
  - The first-access note (`Access.jsx`) lists "suas respostas" and does not name this text. It was
    left as it is: whether to name it, and tell the testers who already read the note, is Diogo's to
    decide before publishing.
  - Rolled back without undoing the migration, the code from before this entry does not know the
    table. Its `flush` stops at the table's link to the account, so the restore steps fail, and
    `delete_owner` fails for an account with a saved recall. `migrate activity 0004`, run before the
    rollback, removes the table and the recalls in it; the backups made until then keep them.
  - One additive migration. Tests written by the agent: `backend/tests/test_session_closing.py`, and
    the new key in `test_home.py`, `test_owner_isolation.py` and `test_review_scheduling.py`.
- Note: the day of return and what the closing says are extended by D-075 and D-077.

### D-070: The review log keeps how long the review took

- Date: 2026-12-26. Source: Diogo's request to implement the study plan (thread 'Implementar as
  melhorias do estudo'); the option taken is the plan's recommendation (A3), and it stands only when
  Diogo merges this PR. It extends D-018 and D-025, in what the review log stores. No migration, and
  nothing changes on screen.
- Decision:
  - Rating a card also stores, in the `review_duration` of `ReviewLog.fsrs_log`, the whole
    milliseconds between the start of its `review_session` event and its completion. It is the field
    Py-FSRS already has for this, and it was always null. `rate_card` stays the only writer (D-018)
    and receives the number from `record_review`, which completes the event (D-025).
  - The number covers trying to recall, reading the back and rating, all together, plus any time
    spent editing the card on the way. It is not the time to recall.
  - The app does not detect idleness, so a tab left open inflates the number, and it is stored as it
    came. Whoever reads it uses the median and drops near-zero and very long values. It is never
    negative: a clock that steps back gives zero.
  - A simulado never goes through this path: it answers questions and rates no card.
  - Reviews from before this entry stay without a duration, because history is never rewritten. Their
    time can only be matched from the events by moment, in a read-only command that is not part of
    this slice.
- Left out: a duration for the objective answer, which would need a column; one for the open
  question, whose attempt can already be matched to the event that holds it; and any use of the time
  to change the schedule, the queue or the caps.
- Why: the app already measured this time and threw it away at the moment of saving. Kept with the
  review, it needs no matching by moment. The measure it serves is minutes per review (plan, "Como
  medir se funcionou"), which the estimated load per retention (A7) and the session that fits the day
  (second part of H5) depend on. The failure threshold and the guard are written here before
  publishing, after the baseline is measured.
- Cost and risks: a few bytes per review. The field is part of the row, so the duration is now in the
  person's own export ("Baixar meus dados") and in the backups. It does not judge the person and no
  screen shows it. Read without the median and the cuts above, a few forgotten tabs would make the
  load look larger than it is. Tests written by the agent:
  `backend/tests/test_review_scheduling.py`.

### D-071: "Chutei" marks an answer as a guess, saved with the answer

- Date: 2026-12-26. Source: Diogo's request to implement the study plan (thread "Implementar as
  melhorias do estudo"); the option taken is the plan's recommendation (item N3), and it stands
  only when Diogo merges this PR. It extends D-050: one new field in the history of objective
  answers.
- Decision:
  - `ObjectiveAnswer` gains `guessed`, false by default, in an additive migration. No answer
    already in history is rewritten: the ones from before read as not marked. The default is kept in
    the database too, so the code from before this column still saves answers if the app is rolled
    back without undoing the migration.
  - In Questões, before the key appears, an optional "Chutei" switch sits above "Responder". It
    starts off in each question and never blocks the answer.
  - The mark is the person's own, made at the moment of the answer and sent with it. It can never
    be added or removed later, like the rest of the answer.
  - After a marked answer, right or wrong, a line above the explanation says that it is worth
    reading calmly. The verdict stays as it was.
  - No number changes. A right guess is still right in Acertadas and Erradas, in Desempenho
    (D-055) and in the simulado's result.
  - A simulado records its answers with `guessed` false: its choices are drafts, answered with the
    key hidden until the end, and its screen has no switch.
- Left out: confidence levels, the simulado, open questions, cards, and the list of what returns on
  another day. That list is D-067, which can read `guessed` from the latest answer; until it does,
  the switch's help text promises no return.
- Why: a right guess looks like knowledge, and today it leaves "Não respondidas" with nothing to
  tell it apart. The explanation matters most there: in the plan's sources, feedback on a right
  answer given with low confidence helped retention.
- Measure: it serves "erro recuperado", the read-only measure of the D-067 list (plan, "Como medir
  se funcionou"), and calibration later. By itself it is expected to move nothing measurable:
  declaring confidence does not teach (in the direct test the plan cites, 32% against 33%). The
  failure threshold and the guard are written before publishing, after the baseline is measured.
- Cost and risks: one more control on the answer screen, and one more Tab stop before "Responder".
  People may ignore it or mark everything, and then the mark says nothing. An unmarked answer means
  "not marked", never "was sure". Tests written by the agent:
  `backend/tests/test_objective_questions.py` and one assert in `test_mock_exams.py`.

### D-072: Focus mode on Prática, Questões and Revisões too, with the browser's full screen

- Date: 2026-12-26. Source: Diogo's request to implement the study plan (thread "Implementar as
  melhorias do estudo"); the option taken is the plan's recommendation (id B1), and it stands only
  when Diogo merges this PR. It changes no registered rule: it extends the Focus Mode of D-052, which
  existed only in Leitura, and what `docs/design-system.md` hides in it stays the same.
- Decision:
  - Leitura, Prática, Questões and Revisões share one focus mode (`useFocusMode`), with the same
    button ("Modo foco", "Sair do foco"), the same `F` key and one remembered choice per browser. It
    hides the navigation, and with it the dot of Revisões, and the scenery.
  - Entering it, by the button or by `F`, also asks the browser for full screen. It is asked only on
    that gesture and never required: when the browser refuses it or has none, the mode works in the
    window and no error shows. A choice restored on load applies the layout alone.
  - Leaving the mode ends full screen, and leaving full screen by the browser ends the mode. Moving
    between the four screens keeps both. Any other screen brings the navigation back and ends full
    screen; the choice stays remembered, as before.
  - `F` and Escape do nothing while the person types in a field, nor with Ctrl, Alt or Meta. In
    Leitura, Escape used to leave the mode from inside the scratchpad, and no longer does. A chosen
    alternative in Questões is not typing, so `F` works there. In Leitura, Escape still closes the
    source inspector first, and in Leitura and Prática it closes the open list of subtopics before
    it leaves the mode.
  - A click on the button with the mouse leaves no focus on it, so Space and Enter keep their use on
    the screen, as in Revisões, where they show the answer. From the keyboard the button keeps its
    focus. The second way out, in Leitura's side panel, follows the same rule: it hands the focus to
    the button in the header only from the keyboard. The button also shows while Leitura or Prática
    is loading or failed to load.
  - In focus mode Prática takes the 72rem of its own sheet, so the header does not run wider.
- Measure: none of the plan's read-only measures is tied to this one. The expected effect is modest
  and stays unmeasured, because focus mode and the pomodoro write no session event. With no measure
  there is no failure threshold to set; if one is ever tied to it, the threshold and the guard are
  written before publishing, after the baseline is measured.
- Left out: the simulado, which the plan does not name; blocking sites; hiding the clock; a
  "distraction note" (B3, B4); any change to the pomodoro (D-037).
- Why: a screen without irrelevant elements is well supported in direction, and the mode already
  existed. Focus mode itself was never tested in a trial, so the app promises nothing about it.
- Cost and risks: in full screen the browser takes Escape for itself, before the page. There, one
  Escape leaves full screen and the mode even while typing or with the source inspector open;
  nothing typed is lost. The pomodoro's button and time stay hidden with the navigation, as they
  already were in Leitura, but its notice still shows. The iPhone has no full screen for a page. No
  automated tests: it is PLUMBING (spec 2.3).

### D-073: The theme request asks for one idea per part, varied examples, labeled steps and cards in two directions

- Date: 2026-12-26. Source: Diogo's request to implement the study plan (thread "Implementar as
  melhorias do estudo", ideas B2 and N10); the option taken is the plan's recommendation, and it
  stands only when Diogo merges this PR.
- Decision:
  - It extends D-040, D-049 and D-064: the text of the request in "Novo tema" changes, the same for
    "Copiar pedido" and "Gerar com IA", with "Seu material" empty or filled. The empty-field request
    is no longer the one from before D-064; this is its new version. No parser, contract or spec
    rule changes.
  - Explicação: one idea per part, and no curiosity or story that does not serve the Objetivo.
  - Exemplo: two or three examples of the same idea in situations that look different. Only the
    first is commented step by step; the others are a few lines each.
  - The request knows the subject only as free text (theme and area, D-063), so the rules of one
    subject are conditional. "Se o tema for de programação": each step of the first example opens
    with a code comment that says what the step achieves. A comment, and not a heading, because the
    request allows no other `##` and the label then stays next to its code. "Se o tema for um
    idioma": each new word or expression gets two ordinary cards, with a label each, one to
    recognize it and one to produce it.
  - The two cards count toward the limit of six per subtopic, which does not grow. Every card still
    enters pending and is approved one by one.
  - Images stay out of this path (D-033, D-040).
  - It changes only what is generated from then on. Subtopics that exist keep their text.
- Measure: none in the app. The plan ties the rules to evidence on splitting text, irrelevant detail
  and transfer. The check is to read one generated subtopic per kind of theme (programming, a
  language, another subject) before anyone else uses it. As there is no measure, there is no
  baseline to take; if Diogo picks one, its failure threshold and guard are written before
  publishing, after the baseline.
- Left out: images; the `athenas-tema` skill, which still has the old rules and needs the same
  wording applied by Diogo or a local session (the plan's figure next to the passage belongs only
  there); the objective questions prompt; hints (N9).
- Why: the request already asked for parts with a subtitle, a commented example, a limit case and a
  question of applying, so only what was missing was added, inside the lines that existed.
- Cost and risks: the request grows by 622 characters. That is well under one US cent per run at the
  input price in `content/ai.py`, by an estimate of its tokens; the cost of the longer answer was not
  measured. More examples can stretch a subtopic past its 20 to 40 minutes: the word limit of
  Explicação did not change and the extra examples are a few lines each, but nothing checks it. In a
  language theme each word takes two cards to approve instead of one, which weighs on the rule of
  little time managing material; the limit of six keeps the total where it was, at the price of at
  most three words per subtopic. Not verified against the real API: the session that wrote it had no
  key, so whether a model follows the rules is unknown. No automated test pins the text of the
  request, before or after this change. No migration.

### D-074: Three steps of the session say in one line why they are there

- Date: 2026-12-26. Source: Diogo's request to implement the study plan (thread "Implementar as
  melhorias do estudo"); the option taken is the plan's recommendation (id H8), and it stands only
  when Diogo merges this PR.
- Decision:
  - It changes no registered rule. It extends the wording of Revisões and of the screens D-067 and
    D-068 built.
  - Revisões, on the first card of a visit and only while its answer is hidden, right before
    "Mostrar resposta": "Tentar lembrar antes de ver a resposta ajuda a guardar por mais tempo."
    Rating or reporting a card ends the first one, and opening the screen again starts a new visit.
  - Questões, in "Para refazer", once above the question and not on the empty or end states:
    "Refazer em outro dia costuma fixar mais do que repetir na hora." It does not say "o que você
    errou", because the list also holds right answers marked "Chutei".
  - The end of the reading, while no explanation exists: "Escrever sem olhar o texto costuma ajudar
    a lembrar depois." To make room, the paragraph above it went from three sentences to two, with
    the same content.
  - Each line is always visible, in the small secondary text of the screen (`t-meta`), read before
    the control it explains. It shows from what the screen already knows: nothing is stored, and
    there is no "seen" flag.
  - The sentences live together in `frontend/src/pages/why.js`, so the copy is reviewed in one place.
- Left out:
  - A line on the closing (D-069). Tried on the screen at 1440x900: the help under the field went to
    four sentences on two lines, and the screen already ends with two lines that give reasons, so a
    third read as a lecture.
  - A line on the warm-up of Início (D-066), which already has a label, a title, the count and
    "Depois: ...". More text beside the task costs attention.
  - A setting to hide the lines, a "saiba mais" link to sources, a line per card or per question,
    and lines on the sections of Leitura, on the ordinary questions of Prática and on "Chutei",
    which already explains itself (D-071).
- Why: left to choose, people reread and few test themselves, so the step that asks for effort says
  what the effort is for. Recalling before seeing and coming back on another day have strong evidence
  in the plan's sources; reciting after reading has medium evidence. The wording is of tendency.
- Measure: the plan gives none for H8 alone. It is read, read-only, through the measures of the steps
  it explains: recovered misses (D-067) and readings followed by an explanation of the person's own
  (D-068). The second is the closest, because there the line sits beside the choice to skip. The
  lines and the steps are published together, so the numbers cannot tell the effect of one from the
  other. The failure threshold and the guard are written before publishing, after the baseline is
  measured.
- Cost and risks: these lines were never tested, and they are text beside the task. A tendency is not
  a promise for one person. A line that is always there stops being read. No automated tests: it is
  PLUMBING (spec 2.3).

### D-075: Questions return in the warm-up on set days

- Date: 2026-12-26. Source: Diogo's request to implement the study plan and his choice to open its
  second wave (thread "Implementar as melhorias do estudo"); the option taken is the plan's
  recommendation (id C1, full version), and it stands only when Diogo merges this PR.
- Decision:
  - It extends the scope change of D-067 (spec 2.2), from questions missed on another day to
    questions that return on set days. Spec 2.2 asks for Diogo's ok for any change to that list, so
    this entry stands only with his ok at merge. It changes spec 4.5.5 and 4.5.6.
  - Each Bahia day with an answer has one result per question, the worst answer of that day. An
    objective question is a miss when any answer that day was wrong or marked "Chutei" (D-071), a
    simulado's answers included, and right otherwise. An open question is a miss when any attempt
    was rated "Errei", then partial when any was rated "Parcial", and right otherwise.
  - Step 1 returns 1 day after the day that put the question on it, step 2 after 7 days and step 3
    after 21 days (`LADDER`, a constant). Past step 3 the question is firm and does not return.
  - The step is read by going through the question's days in order. A miss always puts it on step 1
    and a partial always on step 2, also from firm. A first right answer puts it on step 3. A right
    day on or after the return day moves it one step up, and from step 3 to firm. A right day before
    the return day changes nothing, and a firm question stays firm.
  - The worst answer of the day decides, unlike the first answer of D-055. A repeat on the same day
    comes right after the key was shown, so being right there proves little, while a later miss is
    real.
  - So "Parcial" now returns, in a week, and a first right answer returns once, after three weeks.
  - The day's list reads only the days before today, so it does not move while the person answers.
    It holds the questions whose return day is today or earlier and that are still offered: in the
    bank, or, for an open one, not archived and with a reference answer. One of them redone today
    keeps its slot, also when it is contested or archived right after.
  - The order is the lower step first, then the earlier return day, then objective before open, then
    id. The first 5 are the day's list (`MISSED_CAP`, unchanged). What the cap leaves out keeps its
    return day and competes again the next day, and no screen counts it.
  - A return session has none of these questions while it has a review left (D-026, D-067, D-082).
    The API keys and "Para refazer" stay as they are. The empty state of "Para refazer" now says
    that right answers return too, later.
  - The day of return of D-069 counts questions: it is the earlier of the cards' day and the first
    day, always after today, with a question to redo. `GET /api/session/closing/` gains
    `return_with`, which says whether reviews, questions or both return on that day, and the screen
    says it in words, with no count.
  - The plan expected the number of the day, the dot in the navigation and the stored queue to count
    questions too (D-005, D-022, D-041, D-053). They stay cards only: the warm-up line already names
    both parts (D-067), and one more rule changed is one more to approve.
- Left out: a stored schedule, a memory model, a setting for the cap or the intervals, telling the
  person when a question returns, and any change to cards.
- Why: one return the next day shows that the correction was understood, not that it lasts. In
  the plan's sources, spacing and retrieval with feedback have strong evidence, and redoing what was
  missed on different days has medium to strong evidence, from one group of authors. One or two
  answers give no data for a memory model, so fixed steps are enough.
- Measure it should move, read-only: recovered misses, read with the command of D-076. The failure
  threshold and the guard are written here before publishing, after the baseline is measured.
- Cost and risks:
  - The warm-up is rarely empty for someone who answers many questions, since each question right at
    first returns once. The cap holds it to 5 a day, and lower steps go first, so late returns can
    wait long behind recent misses.
  - For open questions the self-assessment decides what returns, so a generous judge gets less back.
  - The answers already in history count from the first load, so old misses and old right answers
    whose day has passed are on the list at once, within the cap.
  - Every load of Início, of the session and of the closing reads all the answers of the person, in
    a fixed number of queries. A comment in `content/questions.py` says when to store the step.
  - The simulado caveat of D-067 still holds: one left open is handed in by the first read after its
    time, and its answers count on that day.
  - After 3 or more days away, the day of return opens as a return session, and its questions show
    after its reviews, at once when it has none (D-082).
  - No migration. Tests written by the agent: `backend/tests/test_missed.py` and
    `backend/tests/test_session_closing.py`.

### D-076: A read-only command measures recovered misses and distinct right days

- Date: 2026-12-26. Source: Diogo's request to implement the study plan and his choice to open its
  second wave (thread "Implementar as melhorias do estudo"); the option taken is the plan's
  recommendation (id C2), and it stands only when Diogo merges this PR.
- Decision:
  - `python backend/manage.py study_measures [--user NAME] [--today DATE]` prints two tables in
    Markdown, for objective and for open questions. As `day28`, it reads inside a read-only
    transaction, and asks for `--user` when there is more than one account.
  - Recovered misses: of the questions with a day of miss, how many have a right day after the first
    one, how many were redone on a later day and never right, and how many were never redone on a
    later day.
  - Distinct right days: how many answered questions have 0, 1, 2 and 3 or more right days. Three
    right answers on one day are one day. Three or more is the plan's "firm". It is not the firm of
    the ladder, which a first right answer reaches with one more right day.
  - A day has the same result as in the ladder of D-075, its worst answer, and a guess is not right.
    It replaces the first answer of the day that D-067 named for its measure.
  - Questions the app no longer offers are left out: contested, discarded, archived, or open with no
    reference answer.
  - It changes no screen and no rule. The functions live beside the ladder and share its day
    results, so the measure and what returns cannot drift apart.
- Left out: a screen, any goal, cards, the period of the answers and a history of the numbers.
- Why: D-067 and D-075 need one number read the same way before and after publishing. Being right on
  three different days is a simple sign that something lasts, with no estimate behind it.
- Measure: this entry is the measure of D-067 and D-075 and moves nothing by itself. The failure
  threshold and the guard are written in those entries before publishing, after the baseline is
  measured with this command.
- Cost and risks: the ladder brings back both what was missed and what was right, so distinct right
  days grow with use and are no proof of learning alone. A question counts as recovered even when it
  is missed again later. Tests written by the agent: `backend/tests/test_missed.py`.

### D-077: The closing says how many questions were recovered today

- Date: 2026-12-26. Source: Diogo's request to implement the study plan and his choice to open its
  second wave (thread "Implementar as melhorias do estudo"); the option taken is the plan's
  recommendation (id H7), and it stands only when Diogo merges this PR.
- Decision:
  - It extends D-069 and changes spec 4.5.6: right under "Por hoje está bom.", the closing says
    "Hoje você acertou uma questão que tinha errado em outro dia.", or "Hoje você acertou N questões
    que tinha errado em outro dia."
  - It counts the questions, objective and open together, that were on step 1 of D-075 before today,
    which means their latest day was a miss, and that have a right result today. A guess is not
    right, and a day with any miss is a miss, so a later miss today takes the question off the
    count. A question counts whether or not it was on the day's list.
  - At zero the line does not show, and nothing says that there was none.
  - It is a plain sentence, with no icon, badge, points or total that adds up from day to day. The
    number is of today only and is not stored: `GET /api/session/closing/` answers it as
    `recovered_today`.
- Left out: the same line on Início or after an answer, a list of the questions, partial answers and
  cards.
- Why: it tells the person something true about what they can now do. In the plan's sources,
  feedback about competence supports motivation, while points and rewards can take its place.
- Measure: the plan names none for H7 alone. It is read through the recovered misses of D-076. The
  failure threshold and the guard are written before publishing, after the baseline is measured.
- Cost and risks: for open questions the self-assessment decides. A right answer marked "Chutei"
  counts as a miss in D-075, so the sentence can say "tinha errado" of a question that was guessed
  right. A question contested right after a right answer still counts that day. Tests written by the
  agent: `backend/tests/test_session_closing.py`.

### D-078: New cards wait for room, and a return session opens with the likeliest recalls

- Date: 2026-12-26. Source: Diogo's request to implement the study plan and his choice to open its
  second wave (thread "Implementar as melhorias do estudo"); the option taken is the plan's
  recommendation (ids A4 and H1), and it stands only when Diogo merges this PR.
- Decision:
  - It changes D-022: new cards no longer take their slots first. Due cards fill the Bahia day
    first, lowest retrievability first, and new cards take only the slots left, up to what remains
    today of the new card cap, in creation order. When the due cards reach the review cap, no new
    card enters that day; one enters again once the pile is below the cap.
  - This reverses on purpose the reason D-022 gave for reserving slots, "keeps a backlog from
    freezing new material": a backlog now freezes new material until it is below the cap.
  - It changes D-026, and makes an exception to spec 4.6.5 and D-011: in a return session, the at
    most 5 cards are the due cards with the highest retrievability, not the lowest, and no new card
    enters. With fewer than 5 due cards, the session has only those. When it ends (D-026 keeps
    saying when) or has no review left (D-082), the rest of the day follows the normal rule, and the
    cards already reviewed count toward the cap.
  - "Revisões de hoje: N", Revisões, the dot in the navigation, the marks of the Biblioteca and the
    day's stored queue (D-041) read the same function, so they follow with no change of their own.
    N still never exceeds the remaining cap and drops by one for each card rated.
  - Stored due dates are never rewritten (D-011), and the day of return (D-069) keeps its rule: with
    cards never reviewed and nothing due tomorrow, tomorrow has room for one; with the pile at the
    cap, tomorrow has due cards. No migration.
  - The help of "Cartões novos por dia" says that they enter in the slots the day's reviews leave
    free.
- Left out: lighter weekdays with a lower cap, which the plan's A4 also mentions, because they need
  a setting and a screen and the plan's roadmap names only the new cards; any notice that cards are
  held, how many or why; a setting for either rule; any change to the order in which the review
  screen shows the day's cards (same-day repeats, then new, then due).
- Why: Anki's own rule is that new cards come out of what the reviews leave, and a pile only shrinks
  when less enters than leaves. That is documentation and the logic of the algorithm, with no trial.
  Opening a return with what is most likely to be recalled is an inference of the plan (H1), with no
  trial behind it either: what it cites is a small bonus paid for coming back after a miss, in gyms.
- Measures it should move, read-only (plan, "Como medir se funcionou"), neither built here: real
  retention in reviews, split by the previous rating (A4); and returning after three days away with
  an activity on another day in the seven days that follow (H1). The failure threshold and the guard
  are written here before publishing, after the baseline is measured.
- Cost and risks:
  - Someone with a long pile sees no new card for days, and nothing tells them.
  - In a return session the most forgotten cards wait longer.
  - Someone back after days with new cards and something due sees the new ones only after the last
    due card of the return session is rated. With nothing due they come at once, within the normal
    caps (D-082).
  - Tests written by the agent: `backend/tests/test_review_scheduling.py`,
    `backend/tests/test_home.py` and `backend/tests/test_session_closing.py`.

### D-079: A wrong choice shows the line written for that alternative

- Date: 2026-12-26. Source: Diogo's request to implement the study plan and his choice to open its
  second wave (thread "Implementar as melhorias do estudo"); the option taken is the plan's
  recommendation (id N4), and it stands only when Diogo merges this PR. It extends D-050: one new
  field on the objective question, filled by the same run that writes the question.
- Decision:
  - An A to E question keeps five short lines, `ObjectiveQuestion.option_notes`, one per alternative
    in the order of the alternatives: why a wrong one is wrong and why the right one is right. They
    cite no letter, because the screen adds it. Certo ou Errado has no alternatives and changes
    nothing.
  - The lines are born with the question: `registrar_questoes` gains `comentarios` for A to E, and
    the general explanation is now asked only why the key is right. No AI is called while studying.
  - They are stored, without spaces around them, only when there are exactly five and none is blank.
    Otherwise none is stored, because a line out of place would explain the wrong alternative.
    Missing or bad lines never discard a question: what reaches the bank is decided as in D-050.
  - After a wrong answer, Questões shows the line of the marked alternative, under "Por que não é a
    B", above the explanation. A finished simulado shows it in each question answered wrong, without
    opening "Explicação e base". A right answer, a blank one, Certo ou Errado, a question with no
    lines and one contested while the simulado was open show nothing.
  - The lines give the key away. The blind check never receives them, and neither the question
    before its answer nor a simulado still open carries them. The server picks the one line, as
    `choice_note`, so the others are never sent.
- Left out: showing the five lines, lines for Certo ou Errado, writing lines for the questions that
  already exist, any AI call while studying, and the questions of the ready-made courses.
- Why: a wrong alternative that someone marks can also be learned, and feedback corrects it. One
  line per alternative was never tested: it is the plan's own extension of that finding.
- Measure: none of the plan's measures names N4 alone. The failure threshold and the guard are
  written here before publishing, after the baseline is measured.
- Cost and risks:
  - Each run writes a little more per A to E question, so it costs a little more. How much was not
    measured: no run with the new request has reached the real API.
  - A line can be wrong, and the blind check does not read it. "Gabarito errado" stays the way out.
  - When the lines are not stored, the explanation may no longer say why the others are wrong.
  - An export or a backup from this version does not load into the previous one, which does not know
    the field. One from before loads here, with no lines.
  - One additive migration (content 0015). The column has a database default, so the code from
    before it still saves questions if the app is rolled back without undoing the migration: the
    previous version's tests passed on the new schema. Tests written by the agent:
    `backend/tests/test_objective_questions.py`, `test_mock_exams.py` and `test_backup.py`.

### D-080: A question can carry hints, asked for one at a time before answering

- Date: 2026-12-26. Source: Diogo's request to implement the study plan and his choice to open its
  second wave (thread "Implementar as melhorias do estudo"); the option taken is the plan's
  recommendation (id N9), and it stands only when Diogo merges this PR.
- Decision:
  - It extends the content contract (spec 4.1 and 4.2.4): between a question's line and its
    reference answer there may be hint lines, `Dica: <text>`, one hint per line. "Dica" is contract
    text, never translated or reworded.
  - The label is read as tolerantly as "Resposta de referência:" (D-040), at the start of a line
    only: with a number (`Dica 1:`), bold or italic (`**Dica:**`, `**Dica 2:** ...`), after a list
    marker, a quote marker or an emoji, in any case. A mention inside a sentence and a line inside a
    code block are not hints. Hints keep the document's order, whatever number the label has, and a
    blank one is dropped.
  - It narrows the gap "Texto entre ### P e a resposta de referência" of D-040's checks: a hint line
    is no longer one, any other text there still is, a hint's second line included. A `Dica:` line
    after the reference answer stays in the answer, as any line there does, and shows as a gap of
    its own. A question with no hint is not a gap.
  - `PracticeQuestion.hints` stores them. A re-import updates them and keeps the attempts, like the
    prompt (spec 4.2.6).
  - They show in two places: the preview of the import, which says how many each question has, and
    Prática, before sending, where "Pedir uma dica" shows the next one above the field, the text
    typed stays, and the button leaves with the last hint. They never show in the reading, in the
    notebook or after sending.
  - The request of "Novo tema" (D-040, D-073) asks for two hints per question, the first pointing
    where to look and the second closer to the answer, neither giving it away.
- Left out: recording which hints were opened, since history gets no new column in this wave: it is
  not kept after the form closes either; any limit on how many hints a question has; hints for
  "Explicar com minhas palavras" and for objective questions; writing hints for the content that
  already exists; any AI call while studying.
- Why: failing many times with no feedback teaches little, and a hint with a brake avoids the harm
  of the ready answer (the plan names Bastani et al. 2025 for the brake). It costs no key, no chat
  and nothing per use.
- Measure: none. Hint use is not recorded, so nothing can say whether hints helped, and there is no
  baseline to take. If a measure is chosen later, its failure threshold and guard are written before
  publishing it, after the baseline is measured.
- Cost and risks: a hint written by an AI can give the answer away or be wrong, and nothing checks
  it but the person. An answer given after a hint is rated like any other, so "Acertei" can mean
  less than it did. Old content has no hints until it is written again, and adding them changes the
  text of Prática, so that section loses its read mark (D-015). A text saved before this change that
  already had `Dica:` lines gets them as hints when the migration runs: content 0016 adds the column
  with a database default and then reads each stored text once, as 0005 did for `origem`. From then
  on the reading leaves those lines out, as it does for every hint. An export made before this
  change holds those texts and no hints, and `loaddata` runs no migration, so the README's restore
  gains a step that reads them again. The `athenas-tema` skill keeps the old request until Diogo
  rewrites it on his PC. The test suite of the code from before the migration passes on the new
  schema, so a rollback of the code alone keeps importing. That old code never writes the column:
  hints already stored stay as they were, and questions it imports get none. After the update, only
  saving such a text again in the subtopic's editor fills them, because pasting the same theme again
  and `scripts/theme.py push` skip a text that did not change; until then its `Dica:` lines show
  only in the editor. An export made after this change does not load into the code from before it,
  which does not know the field. Tests written by the agent:
  `backend/tests/test_hints_and_ideas.py`.

### D-081: A reference answer made of key ideas is checked idea by idea, and the app suggests a rating

- Date: 2026-12-26. Source: Diogo's request to implement the study plan and his choice to open its
  second wave (thread "Implementar as melhorias do estudo"); the option taken is the plan's
  recommendation (id N6), and it stands only when Diogo merges this PR.
- Decision:
  - It changes spec 4.8.3: after sending, the rating of a question can come with a suggestion. The
    completion suggestion (D-024) and the shortcuts and comparison of Prática (D-052) rely on that
    rating and do not change.
  - A reference answer is a list of ideas when all of it is one Markdown list, with `-`, `*` or
    `1.`, of two to five top-level items. An indented line continues its item, and blank lines
    between items are fine. Any other shape (a paragraph, one item, six or more, a sentence before
    or after the list, two lists) keeps the screen as it was, and so does an answer with a code
    block, or with a stored picture or an `[!ia]` callout on a line of its own, because the
    checklist shows text only.
  - It is computed from the stored answer each time, so content from before gets it when its answer
    already has that shape. No migration. An answer saved from a list indented under a bulleted
    label was stored without the indent of its first item, so it gets the checklist only after its
    text is saved again in the editor.
  - Under "Resposta de referência", each idea is a checkbox, with its text shown as the list item
    was: a single line is inline text, so a `#` or a `>` that opens it stays on the page. Once one
    is touched, a line under the rating says, for example, "Pelas ideias marcadas: Parcial. A
    avaliação é sua.", and that button gets a tint and the line as its description. None marked
    suggests Errei, some Parcial, all Acertei.
  - The suggestion never rates by itself: nothing is selected or sent, and the three buttons and the
    keys 1, 2 and 3 work whatever is marked, from a focused checkbox too.
  - The request of "Novo tema" (D-040, D-073) asks for the reference as a list of two to five short
    ideas and, only when the question asks for an example of the person's own, for one model example
    in a paragraph.
- Left out: storing the marks; a checklist for "Explicar com minhas palavras"; showing the model
  example in a special way; rewriting the references that already exist.
- Why: checking by ideas makes the self-assessment of texts and definitions more accurate, and does
  not work for one's own examples (Nederhand et al. 2018, in the plan). That rating opens the
  completion suggestion (D-024) and decides which questions come back (D-067, D-075).
- Measure: none is recorded here. The plan's measure for the self-assessment, retention after each
  rating, is read elsewhere, and the marks are not in it. For it, the failure threshold and the
  guard are written before publishing, after the baseline is measured.
- Cost and risks: an AI may answer in a list where a paragraph was better. A person may tick boxes
  generously, and the suggestion then agrees with them. Every idea weighs the same. A reference that
  was a list of steps or examples, not of ideas, gets the checklist too. The checklist shows only
  for references in that exact shape. Tests written by the agent:
  `backend/tests/test_hints_and_ideas.py`.

### D-082: A return session holds questions and new cards back only while it has a review

- Date: 2026-12-26. Source: the review of this same PR (thread "Implementar as melhorias do
  estudo"), which followed the day of return of D-075 to the letter and found no question on it; the
  option taken is the reviewers' recommendation, and it stands only when Diogo merges this PR.
- Context: D-067 keeps the questions to redo out of a return session, because finishing one ends it
  and lifts its cap of 5 reviews (D-026), and D-078 keeps new cards out of it. D-026 ends a return
  session after 5 reviews or another activity. With fewer than 5 cards due, or a review cap below 5,
  the reviews never end it. So a day of return named for its questions (D-075), reached after 3 or
  more days away, showed none of them until something else was completed, and someone with new
  cards and nothing due saw no card on that day or on any day after it.
- Decision:
  - It changes D-026, D-067, D-075 and D-078, and spec 4.5.3 and 4.7. A return session holds the
    questions to redo and the new cards back only while its queue has a review to offer. With none,
    from the start or after the last one, the day's queue follows the normal caps and order (spec
    4.6), the cards already reviewed counting toward them, and the warm-up and "Para refazer" show
    the day's questions.
  - The queue decides, not whether a card is due: with a review cap below 5, cards can still be due
    when the return session has nothing more to offer.
  - When a return session is on and when it ends stay as D-026 says. So does what Início shows in
    it: the point where the person stopped, with no next steps and no flagged subtopics, until
    another activity is completed.
  - Nothing changes while a review is left: at most 5, the due cards most likely to be recalled, no
    new card and no question (D-078).
- Left out: ending the return session itself when its queue empties, which would also change what
  Início shows after an absence; a cap of its own for the new cards of such a day; any text on the
  screen about it.
- Why: the hold exists to protect the first reviews of a return. With none left it protects
  nothing, and it kept back what the closing screen had named for that day.
- Cost and risks:
  - Someone back after days with nothing due gets the day's new cards at once, up to their own cap
    for new cards, where D-078 gave none and D-026 at most 5.
  - With fewer than 5 cards due, the new cards and the questions come right after the last review,
    with no need for 5.
  - Each read in a return session builds the review queue once more, to know whether it has a card.
  - When the hold lifts, "Revisões de hoje: N" grows once, by what the normal caps let in, where
    D-078 says N only drops. Revisões now adds up the cards rated in the visit, at each reload of
    the queue and together with N, instead of reading them off the highest N seen. So its progress
    line does not go back at that moment, never shows one count with the other's total, and does
    not count as done a card that left N for another reason (a lower cap, another tab, a return
    session that starts in an open tab): its total falls with N instead.
  - The day's stored queue (D-041) grows at that moment too. For the same reviews, the share of
    the day's reviews done on a return day reads lower than before this entry, so return days from
    before and after it do not compare on that measure.
  - No migration. Tests written by the agent: `backend/tests/test_session_closing.py`,
    `backend/tests/test_missed.py` and `backend/tests/test_home.py`.

### D-083: Each person's day follows their time zone and turns at the hour they choose

- Date: 2026-12-27. Source: Diogo's request to build five deliveries of the study plan's third wave
  (thread "Implementar as melhorias do estudo"); the option taken is the plan's recommendation (id
  A5) where it has one and the agent's where the plan left it open, and it stands only when Diogo
  merges this PR.
- Context: every product day was the calendar day of `America/Bahia` from midnight, for everyone
  (spec 3.3). Someone who studies past midnight had one session cut into two days, and someone in
  another time zone had the day shifted.
- Decision:
  - It changes spec 3.3 item 4 and the day of D-022, D-026, D-041 (the day a queue is stored
    under), D-049, D-055, D-067, D-069 and D-075. It leaves D-010, D-029, D-038 and D-061 as they
    are.
  - A person's day is a calendar day in their time zone that turns at their hour. The default is
    Bahia at midnight, so nothing changes for anyone until they change their own setting.
  - `organization/days.py` is the one place a product day comes from. The caps, the day's queue, the
    return session, the questions to redo, the closing, Desempenho, the quota of "Gerar com IA",
    `study_measures` (D-076) and the date in the name of the data export all read it. A day ends
    where the next one begins, which around a change of clocks is not 24 hours later.
  - The measurement keeps the Bahia day from midnight: the day 28 metric, a tester's window and the
    three support metrics of D-041. The `day28` command reads its days of use with `measured_days`,
    apart from `session_days`, which is now the person's. For the same events it prints the same
    thing whatever the setting is.
  - Past days are read again by the current setting, and its history is not kept. The only day
    stored is the one of an offered queue (D-041), which keeps the day it was written under. So
    changing the zone or the hour in the middle of a day moves the limits of "today", and the day's
    counts are made again inside them: a cap can open or close a few slots once.
  - `PATCH /api/settings/` takes `timezone`, only a name both Python and PostgreSQL know, because
    both turn instants into days, and `day_start_hour`, from 0 to 6 (the model keeps a wider bound,
    as in D-037). The name is "Area/City" or UTC, the forms a device normally reports: a short name
    such as "CET" is in one system's list and not in another's, so it is refused everywhere. A
    device set to "EST5EDT", or to one of the three names like it, reports that very name: its
    zone is refused, and nothing of that save goes through until the page is loaded again.
  - Browsers still report some zones by a name the backend image's list no longer carries
    ("Asia/Calcutta" for "Asia/Kolkata", and the like for Argentina, Ukraine, Vietnam, Nepal and
    others). Such a name is stored under the one that replaced it, read from the system's own list
    of links (`tzdata.zi`), with no new dependency. A name the system has stays as it came. The
    screen compares the saved zone with the device's by the name the browser gives each.
  - Configurações gains "Seu dia": the zone in use, the hour the day turns, and, when the device is
    in another zone, a line that says so with one action to use it, saved with the page's own
    "Salvar".
  - `GET /api/session/closing/` gains `return_tomorrow`, so the screen no longer assumes a zone to
    say "amanhã".
  - A test fails when code in `activity`, `content` or `organization` reads a day in one of the
    usual ways without `organization.days`. It reads the text of the code, so it is a net and not a
    proof. The lines of the measurement are marked "Bahia day" and are the exception.
- Left out: the day 28 verdict on the person's own day, which is Diogo's to decide after the windows
  close, since its rule was written before the numbers; another default than Bahia at midnight;
  setting the zone without the person asking; a history of the setting; an hour after 6; a list of
  zones to choose from.
- Why: the day decides what is asked of a person and when a return is made lighter, so it should end
  when their day ends. One setting per person fixes both cases, and keeping the measurement apart
  keeps its verdict comparable with the numbers already collected.
- Cost and risks:
  - The plan says this must not enter with a tester's window open. A tester who changes the setting
    changes their own caps and return session inside the window, and the product's days and the
    verdict's days then differ for them.
  - `reviews_done` joins the day a queue was stored under, now the person's, with the Bahia day of
    the reviews. A review in the hours where the two days differ, as many as the person's day is
    apart from Bahia's, is counted against another day's queue, or against none. For someone far
    from Bahia that support number can read 0%. It decides nothing (D-041).
  - Moving the zone back and forth moves the start of "today", so it can also free runs of "Gerar
    com IA" beyond the daily quota, which cost money. Nothing stops it; the spend limit in the
    Anthropic Console (D-049) is the ceiling.
  - On the night of a change of clocks, the day turns one hour off.
  - Each reading of a day asks the database for the setting, so the screens make a few more small
    queries, a number that does not grow with the history.
  - The screen offers only the zone of the device, so someone who wants another one has to open
    Configurações on a device set to it.
  - The old zone names depend on a file of the base image. With another image that lacks it, a
    device that reports one of them has its zone refused again, and a test says so. The `tzdata`
    package would carry every name; it is a new production dependency, so it waits for Diogo's ok.
    The list of zones of the production database was not read; the current names are in every
    list.
  - `.claude/rules/backend.md` still names `timezone.localdate()`, and `AGENTS.md` still says that
    every product day is Bahia's. Only Diogo changes them, on his machine.
  - Nobody has used it yet.
  - The columns came with migration `organization/0007_settings_day.py`, with database defaults, so
    the code from before it keeps working. Tests written by the agent: `backend/tests/test_days.py`
    and `backend/tests/test_person_day.py`.

### D-084: A plan of when and where, looked at once a week, with a reminder for the person's calendar

- Date: 2026-12-27. Source: Diogo's request to build five deliveries of the study plan's third wave
  (thread "Implementar as melhorias do estudo"); the option taken is the plan's recommendation (ids
  H3 and H4) where it has one and the agent's where the plan left it open, and it stands only when
  Diogo merges this PR.
- Decision:
  - It extends spec 4.5 (items 7 and 8) and 4.7. Configurações gains "Seu plano": "Depois de
    [rotina], abro [o quê]", with an optional plan B and an optional hour. Both parts of the
    sentence come together, or neither. "Depois de" joins the article of the routine ("do café").
    The parts are stored as typed and the server writes the sentence: words the screen already
    says ("depois", "de", "abro", "se não der") go when typed again, with a mark after them or
    not, the sentence brings its own comma and full stop, and it keeps a closing "!", "?" or "…"
    the person chose. A plan B that starts with "se" is the person's own condition and stays
    whole ("Se não der tempo, leio no ônibus"). A part with no word in it is stored empty.
  - Início shows the day's reviews, the plan and the week as lines under one rule.
  - Início shows the plan as one quiet sentence on its board, under the reviews of the day, with a
    link to change it. Nothing checks whether it was followed, and no text says it was not.
  - Once a week (Monday to Sunday of the person's days, D-083), Início invites the person to keep
    the plan or change it. With a goal and no plan it asks to keep things as they are, and names no
    plan. With no plan and no goal (D-085), one line offers to write a plan, with "Agora não". It
    stays until it is answered. The server stores when, in `plan_answered_at`.
  - Saving a change to the plan or to the goal in Configurações answers it too: the person has just
    looked at them.
  - It never shows before the first study, nor on a day after 3 or more full days without study
    (`RETURN_AFTER_DAYS`), even once the return session of that day ended. A return session shows no
    plan, no week and no invitation, so D-026 stays as it is.
  - `GET /api/plan/reminder.ics` gives a calendar file, written by hand: one event repeating every
    day at the plan's hour, as a floating local time, with a display alarm and an identifier that is
    stable for the person. Without a plan or an hour it answers 404 and the screen does not offer
    it. The screen says that the reminder lives in the person's calendar, that its days are changed
    there, and that Athenas does not know whether it rang.
  - Organization 0008 adds the columns, nullable or with a database default.
- Left out: a reminder sent by the app (e-mail, browser notification, push), a required hour, days of
  the week in the plan, more than one plan, any record of whether the plan was followed, and a
  history of plans.
- Why: in the plan's sources, a plan tied to a routine helps to start (strong evidence) and, made
  once, does not sustain completion (strong), so it comes back once a week. That weekly renewal is a
  bet with no test. A fixed hour did worse than a flexible one, so the hour serves only the reminder.
  A reminder makes people open the app (medium) and does not guarantee study.
- Measure: none is recorded here. Whether the plan was followed is not known, by design.
- Cost and risks:
  - The invitation is one more thing on Início, and the lines make the board taller. Measured on a
    1440x900 window: the page still fits with a plan and a week, and with the invitation to write a
    plan. It scrolls 33 px with both lines once the opening also offers "Encerrar por hoje", and
    from 17 to 89 px on the days the weekly invitation shows beside a plan or a week.
  - Someone with no plan and no goal is offered to write a plan every week, also after "Agora
    não", which holds it only until the next Monday. Asking once and never again is a one-line
    change, if the weekly offer reads as insistence.
  - The reminder repeats every day, also for someone who wants 3 days a week, who has to change it in
    their calendar. After a change to the plan, the old event stays there until the file is
    downloaded and imported again.
  - Whether importing it again replaces the event depends on the calendar app. The file was read as
    text and tested against the format's rules, not opened in a real calendar.
  - The "Depois de" joining knows the articles, "de", "do", "da", "dos", "das" and "que". Another
    opening, such as "às 7h", still reads oddly.
  - A rollback of the code alone keeps working, and the plans stay stored. An export made after this
    change does not load into the code from before it, which does not know the fields.
  - Nobody has used any of it yet. Tests written by the agent: `backend/tests/test_plan_and_week.py`

### D-085: An optional weekly goal, any days, with slack and no state of failure

- Date: 2026-12-27. Source: Diogo's request to build five deliveries of the study plan's third wave
  (thread "Implementar as melhorias do estudo"); the option taken is the plan's recommendation (id
  H6) where it has one and the agent's where the plan left it open, and it stands only when Diogo
  merges this PR.
- Decision:
  - It is the first decision about goals: the app had none. The plan leaves this choice to Diogo, so
    merging this PR is that choice. It extends spec 4.5 (item 9) and 4.7.
  - Configurações gains "Sua semana": how many days of study the person wants in a week, from 1 to
    7, or no goal, the default. Any days count, and the screen names the slack ("4 dias de estudo e 3
    de folga, em qualquer ordem").
  - A day of study is a day with an activity completed (`session_days`); opening the app is not one.
    The week goes from Monday to Sunday of the person's days (D-083).
  - With a goal, Início shows one line: "2 de 4 dias nesta semana"; once reached, that the person got
    there and the other days are slack; and, when the days left can no longer reach it, only the days
    done. The server then sends no goal, so no screen can name it, the weekly invitation (D-084)
    included. A week with no study shows no number.
  - The days of study since the beginning show beside the week, when there are more than the week's
    own. That number never goes back.
  - A new week is an invitation ("Semana nova: 4 dias quaisquer"), and nothing is said about the week
    that ended. A return session shows none of this.
- Left out, for good reason: streaks, points, medals, any state or text of failure, counting weeks in
  a row, a percentage or a bar, past weeks, and a reminder sent by the app.
- Why: in the plan's sources, a goal with slack planned in holds people after a miss, and a streak
  keeps people while it is whole and discourages them when it breaks (both medium evidence). Setting
  the count back to zero helped who was doing badly and hurt who was doing well (medium, read in a
  summary), so the total stays in view.
- Measure: none is recorded here. If one is chosen, its failure threshold and guard are written
  before publishing it, after the baseline is measured.
- Cost and risks:
  - A goal can still read as a charge to some people, even with no text of failure. It is off until
    the person sets it.
  - Someone who knows their goal can notice that the line stopped naming it.
  - Each load of Início reads all the days of study of the person once more.
  - Nobody has used any of it yet. Tests written by the agent: `backend/tests/test_plan_and_week.py`

### D-086: A memory panel shows what stayed, in numbers that only accumulate

- Date: 2026-12-27. Source: Diogo's request to build five deliveries of the study plan's third wave
  (thread "Implementar as melhorias do estudo"); the option taken is the plan's recommendation (id
  H2, with C2 as its measure) where it has one and the agent's where the plan left it open, and it
  stands only when Diogo merges this PR.
- Decision:
  - It changes spec 2.2, which keeps a metrics dashboard out of v1 and asks for Diogo's ok for any
    change to that list. The plan says this choice is his: merging this PR is that choice. The page
    is described in spec 4.12.
  - "Memória" is a page of its own, `#/memoria`, in the main navigation after Questões. It reads
    `GET /api/memory/`, which writes nothing.
  - It shows three numbers, and no calendar cuts any of them: firm items, completed subtopics and
    days of study.
  - Firm items are the questions and cards right on three or more different days. Three right
    answers on one day are one day. For questions it is the "3 or more (firm)" of D-076, from the
    same day results and the same constant (`FIRM_DAYS`): the worst answer of the day, a guess or a
    partial is not right, and only questions still offered count.
  - D-076 left cards out of its command, and the page counts them: active cards with three or more
    days whose first rating was not "Errei". A same-day repeat comes right after the answer was
    shown, so it neither adds nor takes a day. "Parcial" counts as recalled, as in Py-FSRS and in
    the accuracy of D-041. The command itself does not change.
  - Under the completed subtopics the page says how many concepts have all of theirs completed. The
    days of study carry the first one in words.
  - Below, one row per area with its firm items and completed subtopics, sorted by name, as
    Desempenho does (D-055), so nothing reads as a ranking. An area with neither has no row.
  - A number still at zero is not shown, and a new account sees a sentence about what will show
    here.
  - The page gives one reason for the three days, as a tendency, and never says how far an item is
    from firm.
  - In a window up to 979 px tall the items of the navigation sit closer, so that one more item does
    not push Configurações out of view at 1440x900.
  - It does not change D-055: there is no chart of days there, and none here.
- Left out: charts, periods, goals, the chance of recall, a history of the numbers, the list of the
  firm items, and showing the panel on Início.
- Why: Desempenho shows how much the person gets right in 7 and 30 days. This page shows something
  else, what stayed. In the plan's sources, following one's progress has strong evidence, outside
  studying, and a broken streak discourages, with medium evidence, so nothing here can break.
- Cost and risks:
  - The numbers can go down, only by what the person does: reopening a completed subtopic, adding
    one to a completed concept, archiving a question (by importing a text without it) or reporting
    one, suspending a card, or missing a question later on the day that made it firm. A completed
    subtopic cannot be deleted, since its text and its answers hold it (409). Moving one to
    another concept, which the API takes and no screen offers, can leave a completed concept
    empty. Changing the time zone or the hour the day turns (D-083) regroups the days. Time alone
    never lowers them, so a firm item may be forgotten by now and still count.
  - "Three days" is a convention. The sources themselves refuse it as a universal rule.
  - For open questions and cards the person's own rating decides what is firm.
  - An item that stops being firm in the ladder of D-075, after a miss, stays firm here: the word
    has the meaning of D-076.
  - The answers already in history count from the first load, so the page does not start at zero for
    someone who already studied.
  - Each load reads the person's whole history, in a fixed number of queries. A comment in
    `activity/memory.py` says when to store it.
  - A number that only grows can still read as a score.
  - Nobody has used the page yet.
  - No migration. Tests written by the agent: `backend/tests/test_memory_panel.py`

### D-087: A check before reading, "Já conheço isto", can stand in for the reading

- Date: 2026-12-27. Source: Diogo's request to build five deliveries of the study plan's third wave
  (thread "Implementar as melhorias do estudo"); the option taken is the plan's recommendation (id
  A1) where it has one and the agent's where the plan left it open, and it stands only when Diogo
  merges this PR. The plan says that skipping the reading is Diogo's decision: merging this PR is
  that decision.
- Decision:
  - It changes D-024 and spec 4.4.4, and adds spec 4.8.5. A subtopic is suggested complete when it
    has blocks and one attempt rated right or partial, and either every block was read or its check
    was passed. The criteria stay fixed: nothing here can be configured (spec 2.2). The person still
    confirms, a completed subtopic can still be reopened, and reading stays available.
  - The check is the first three questions Prática offers for the subtopic, in its order (not
    archived, with a reference answer), or two when there are only two. With fewer there is none.
  - It is passed when the first attempt at each of them was rated "Acertei" and came before the
    subtopic's first completed reading event. "Parcial" does not pass: in doubt, give support. A
    later attempt neither repairs nor undoes it, and "Explicar com minhas palavras" is not part of
    it. It is read from the history each time, so it follows the current questions after an import,
    and first answers given in Prática before reading count the same way.
  - While it can still pass and no block was read, the reading shows one line at the top with "Já
    conheço isto". It opens Prática with only those questions, one at a time
    (`#/pratica/<id>?conferir=1`), with no hints (D-080). Each answer is an ordinary attempt, with
    its event, key ideas (D-081) and place on the ladder of D-075.
  - The first answer that is not "Acertei" ends it, with one action, to the reading at its start.
    Passed, it offers completing, reading anyway or going on in Prática. Leaving in the middle keeps
    the answers and the draft, and the check goes on from the next question.
  - Before this, a first section that fits the window was marked read on arrival, which would have
    ended every check before the offer was seen. Now, while the offer is on the page, the reading
    opens at its start and only the read marks wait: a section seen starts its event at once, so
    "where I stopped" keeps the order of the visit, and its mark waits until the offer leaves the
    screen and the scroll stops. Leaving the reading by any way other than the check, a reload, a
    closed tab or "Sair" included, marks the sections seen to their end, as arriving did before:
    the browser finishes those requests after the page is gone, and signing out waits for them.
    So ignoring the offer reads as it always did and the day counts as a day of study. A click on
    the offer with any button is leaving by the check, also when it opens in another tab: the
    reading left behind then marks nothing on leaving, only when it is read on. A page the browser
    kept and shows again after such marks loads anew, since its offer no longer holds. With no
    offer nothing changes.
  - The API gains `completion_reason` (`read` or `check`) and `check` (its state and its question
    ids), so each screen words the suggestion by its reason. Início leads to confirming a subtopic
    whose completion is suggested, also when it is only the next one or the first of a track, and
    the "next subtopic" of a completed one leads the same way. The return session still shows only
    the point where the person stopped (spec 4.7).
  - A check that stopped keeps its one action, to the reading, until every section was read. From
    then on its address is plain Prática.
  - The request of "Novo tema" (D-040, D-073) says how much support each level gets, and asks for
    the first questions of Prática to cover the central ideas, from the most basic one.
- Left out: a stored result; a check made of objective questions; a check that adapts its questions;
  changing what Prática shows outside the check; a level set by the result.
- Why: support helps a beginner and gets in the way of someone who already knows the subject. The
  plan rates that as strong in direction, and its authors advise giving support when in doubt.
- Measure: none is chosen. If one is, its failure threshold and guard are written before publishing
  it, after the baseline is measured.
- Cost and risks:
  - The person rates their own answers, so a generous judge skips the reading.
  - Hints opened in Prática outside the check are not recorded (D-080), so a first answer given with
    them counts. So does one given after looking at the text without finishing a section, or after
    copying it in Caderno, which is not a reading event.
  - A miss in the check returns the next day in the warm-up (D-075).
  - Contents from before this entry were not written with the first questions as a check, so theirs
    may miss the central ideas.
  - Subtopics with first answers already right before any reading are suggested at once.
  - While the offer is on screen, the reading's progress stays at zero, and what was seen is marked
    only on leaving, so the next screen can show the progress from before for a moment. On a
    reload or a closed tab the marks depend on the browser finishing two small requests after the
    page is gone, which a browser that is being closed or a lost connection can still drop. A mark
    that fails on the way out, by any exit, is dropped without a word and not tried again: the
    screen that would say so is gone. Seeing the first screen and leaving ends the offer for that
    subtopic, as any reading does.
  - A click of the other button on the offer counts as taking the check even when the menu it opens
    is closed again, so that visit marks what was seen only if it is read on. A browser that opens
    the check in another tab without telling the page of any click leaves the first tab marking on
    leaving, which ends the check.
  - The request's new rule never ran against the real AI, and the `athenas-tema` skill keeps the old
    request until Diogo rewrites it.
  - Nobody has used any of it. No migration.
- Tests written by the agent: `backend/tests/test_completion_rules.py`

### D-088: A profile page shows the days of study in a year's grid and a level per theme

- Date: 2026-12-30. Source: two requests from Diogo in the same thread. First: "quero no site uma
  aba de perfil onde fica lá as métricas de estudo, como seu nível em cada tema, dias estudados",
  like GitHub's commit grid. Then, on the first version: separate Tema from Assunto and give the
  level to the Tema; combine progress, study time and the quality of the answers; five stages
  (Iniciante, Básico, Intermediário, Avançado, Especialista), the last one the strictest, with
  proficiency proofs; and a minimum of subtopics, with proven mastery of each Assunto in enough
  depth before Especialista opens. The requests are his ok for the change to spec 2.2. The numbers
  below are the agent's choice, after three independent critical readings of a first draft; none
  was measured against real use.
- Decision, the page:
  - "Perfil" (`#/perfil`) sits at the foot of the navigation, above Configurações. It reads
    `GET /api/profile/`, which writes nothing. Spec 4.13 describes it.
  - The grid has 53 weeks, from Monday to Sunday, with today in the last column. A day of study is
    the person's day (D-083) with a completed activity, as in `session_days`. Its tone follows the
    activities completed: 1 to 4, 5 to 14, 15 to 29, 30 or more. The limits are fixed, so a strong
    day never fades the others.
  - A day without study shows only its date when pointed at, and the days before the first study
    are fainter. There is no streak, no goal and no count of empty days (D-005).
  - The three totals of the memory panel (D-086) are not repeated here: the page links to Memória
    and to Desempenho.
- Decision, Tema and Assunto:
  - On this page a Tema is a track of the Roadmap and its Assuntos are the track's concepts; a
    Subtema is a subtopic. The level belongs to the Tema. An Assunto has facts and one mark,
    "Domínio comprovado", and no scale of its own.
  - A theme has a row once it has a completed subtopic, an answer or study time. Themes come by
    name, never by level (D-055). An assunto in two themes counts in both. An assunto in no theme,
    such as one made by the question bank, is listed apart with its facts and no level.
  - An assunto with no subtopic yet is "em preparação" and stays out of every ask.
- Decision, the facts, per theme and per assunto:
  - Progress: subtopics completed over the subtopics the theme has.
  - Study time: the time between two marks of activity in a row, when it is 15 minutes or less,
    goes to the assunto of the later mark. A mark is the start or the end of an activity. The
    length of each event would not do: a reading event starts and ends as a section crosses the
    window. An objective answer and a card review name no subtopic (D-017), so each is matched to
    the event of its kind completed just before it, which the same transaction guarantees. A
    finished simulado adds its length, at most 2 minutes per question chosen, shared by its
    questions; its answers, all saved as it ends, leave no mark of their own.
  - Items: objective questions still in the bank, open questions Prática still shows and active
    cards. Questions are read from `day_results` and cards as the memory panel reads them, so
    "firme" means the same on both pages: a question's day is its worst answer and a guess is a
    miss (D-075), a card's day is its first rating and "Parcial" counts as recalled (D-086). On an
    open question "Parcial" is not right, as in `day_results`. An item is right by its last day,
    recalled when right on 2 different days, firm on 3.
  - Material: the theme's open questions and active cards. The objective bank has no fixed size,
    so generating questions never lowers a level. A theme with no card and no open question is
    not asked to cover them.
- Decision, the five levels. Each one asks everything the levels before it ask:

  | Level | Progress | Answers | Also |
  | --- | --- | --- | --- |
  | Iniciante | the theme began | | |
  | Básico | a quarter of the subtopics, at least 1 | 5 items answered, 50% right | |
  | Intermediário | half, at least 3 | 65% right, a quarter of the material answered | |
  | Avançado | two thirds, at least 6, with 1 in every assunto | 80% right, half of the material answered | 3 items recalled in every assunto |
  | Especialista | all, with 3 or more in every assunto | every assunto with proven mastery | the theme's proof |

  - Time: every level asks 10 minutes of study for each subtopic it asks completed. It is a floor
    against clicking through, not a pace.
  - Proven mastery of an assunto: 3 or more subtopics, all completed; 10 or more items answered,
    80% right; 80% of its material answered; and 5 firm items.
  - The theme's proof: a finished simulado with, among its questions of the theme's assuntos, 20
    or more that count (3 times the assuntos when that is more), 3 or more from every assunto, and
    80% right. A question does not count when its key was shown to the person from 14 days before
    the simulado began until it ended: by an answer, or by another simulado that ended with it,
    which shows the key of a blank too. Any finished simulado with those questions is a proof,
    whatever it started from. It counts as the simulado's own page does (D-091).
  - A simulado can now start from a theme. It draws in turns between the assuntos, and first the
    questions that would count, so the proof the page offers can be passed. The page offers it
    only when the theme has enough of them; when the bank has the questions and their keys were
    shown lately, it says they count again in 14 days.
  - A proof holds for the theme as it is: it is judged against the assuntos the theme has today,
    so a new assunto with subtopics asks a new proof.
  - The page shows only what the next level asks, with what the person has, and the facts of each
    assunto. An ask the theme's own material cannot meet (too few subtopics, too few objective
    questions) is shown as that, not as something the person owes.
  - The minimum of subtopics is the same for every theme, 3 per assunto and 6 in the theme for the
    two top levels. Diogo allowed it to vary by theme; that needs a column and waits for his ask.
- Decision, against the level of the material: four of the five names are the words of the
  material's level (spec 3.2), by Diogo's list, so the page always writes "Nível no tema" and says
  the two are different things. The level reads the study status, since he asked for progress. It
  reads neither the perceived difficulty nor the review need, and the four fields of a subtopic
  stay independent (spec 3.2).
- Left out: streaks, points, a level per area or per assunto, a history of the level, a weighted
  score (the gates can be read on the page, a score cannot), and accuracy over time, which is in
  Desempenho.
- Cost and risks:
  - Every number is a convention. The time floor in particular is one constant nobody measured.
  - Especialista is closed to most themes as they are generated today: the theme skill writes 2
    to 4 subtopics per concept and at most 12 per theme, and writes no objective question. The
    page says what the theme lacks. Changing what is generated is a separate decision.
  - For open questions and cards the person's own rating decides. Up to Avançado nothing is
    checked against a key; Avançado asks recall on a second day, Especialista on a third and the
    proof.
  - A level goes down only by something the person does: a wrong answer, reopening a subtopic,
    adding subtopics, questions, cards or an assunto to the theme, importing a text without an
    item, or removing an assunto from the track. Never because time passed. The page says so.
  - Only three asks are shown as missing material: too few subtopics in the theme, too few in an
    assunto, and too few objective questions. An assunto with subtopics and almost no item still
    shows its asks on items as open.
  - A proof that fails spends the theme's questions for 14 days, and so does a new assunto after
    a proof was passed.
  - "Shown" is what the history can date: an answer, or the end of a simulado. Reopening an old
    result shows its keys again and leaves no trace. A timed simulado that ran out ends at its
    limit, whenever it is read (D-091): read long after, its keys are fresh in the person's mind
    and old in the history; and one that ran out while a proof was open makes that proof's
    questions stale when it is read, which can take a passed proof back.
  - Time measured is less than time studied: thinking away from the screen is not there, and a
    pause longer than 15 minutes inside one activity counts nothing.
  - A tester who only uses Questões has every assunto outside a theme and so no level.
  - The pairing of answers to events rests on the order of two writes in one transaction
    (`record_objective_answer`, `record_review`). Changing that order breaks the study time of
    those kinds; `backend/tests/test_profile.py` holds it.
  - The grid shows gaps by its nature, which D-055 avoided. Diogo asked for it.
  - Each load reads the person's whole history in a fixed number of queries. A comment in
    `activity/profile.py` says when to store it.
- No migration. Tests written by the agent: `backend/tests/test_profile.py`.

### D-091: The real findings of an outside code review, and the rules they settled

- Date: 2026-12-30. Source: a full code review by another AI that Diogo brought, asking for a
  thread to take care of it. Each finding was reproduced before it was fixed; the false ones and
  the ones left out are listed in the PR.
- Decision, only where the fix sets a rule the spec did not:
  - A simulado whose time ran out counts on the day it ended, not on the day it is opened again.
    Its answers and their events carry that moment. This supersedes that cost of D-056.
  - A blank question reported before the simulado ended does not count, like a marked one. It used
    to count as wrong. One reported after the end changes nothing.
  - A run of "Gerar questões" that comes back with no question fails and says so, instead of
    ending as done with zero. A run that breaks midway still records the tokens it used.
  - Every tab of the browser is told when someone signs in or out. One left on another account
    starts over at once, and one of the same account asks for the password or lets go of it. They
    used to notice only when looked at again, and until then wrote into the new account.
  - Under the sign-in that covers a screen (D-060), the screen's keyboard shortcuts do nothing. No
    card is rated while the "Novo cartão" form is open either.
  - In study text, a single lower-case ASCII word between double underscores (`__init__`) is shown
    as written, since it is a Python name far more often than bold. `**word**` still is bold.
    Fenced code shows as code in questions, answers and cards too.
  - Below 1200px the open navigation stays under the bar wherever the page is scrolled to, and
    scrolls by itself when it is taller than the window.
  - The filled part of a progress bar is bronze, as `docs/design-system.md` already said.
  - CI also runs `make check`: the Markdown self-check, the frontend build and a check for missing
    migrations (Diogo's ok, 2026-12-30).
- Why: each of these lost a write, showed a wrong count or left the person stuck.
- Cost and risks:
  - Simulados that expired before this entry keep the day they were counted on: history is never
    edited.
  - The AI connection fix (the database connection closes before the call to Claude) was tested
    with a fake client, never with a real run.
  - `__word__` in one lower-case ASCII word is no longer bold in content that already used it so.
- No migration and no new dependency. Tests written by the agent:
  `backend/tests/test_review_findings.py` and `frontend/scripts/check-markdown.js`.
