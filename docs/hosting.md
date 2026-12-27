# Hosting on Railway

The hosted Athenas (D-042, D-043) runs on Railway as four services in project `athenas`: `web` (nginx
with the built frontend, the only public one), `backend` (Django and gunicorn), `Postgres`
(the template's, version 18) and `backup` (the daily export, see Backups). The
browser sees one origin; nginx forwards `/api/` to the backend over Railway's private network.
The same images run use mode through `docker-compose.yml`.

Everything runs in Railway's `sfo` region (US West, California), the database and backup volumes
included. The first-access screen (`frontend/src/pages/Access.jsx`) tells each person that their
data is in the United States, so moving to another region means changing that sentence too.

No real data goes in until login (T2), data per person (T3) and the restore drill (T4) are on
`main` (`docs/plan-testers.md`).

## One-time setup in the Railway dashboard

Everything here works from a phone browser. Service names matter: the variables below refer to
`web`, `backend` and `Postgres` by name.

1. New project, "Deploy from GitHub repo", `DigoDuck/Athenas`. Rename the service it creates to
   `backend`. Do not generate a public domain for it.
2. In the project, add a PostgreSQL database. Keep its name `Postgres`.
3. Add the same GitHub repo again as a second service and rename it `web`. In its settings, set
   Root Directory to `frontend`, generate a Railway domain (target port 80), and set the
   healthcheck path to `/api/health/`.
4. `backend` variables:

   ```text
   RAILWAY_DOCKERFILE_PATH=backend/Dockerfile
   DJANGO_SECRET_KEY=<at least 50 random characters from a password manager>
   DJANGO_ALLOWED_HOSTS=${{web.RAILWAY_PUBLIC_DOMAIN}},healthcheck.railway.app
   DJANGO_SECURE_COOKIES=1
   DJANGO_SUPERUSER_USERNAME=diogo
   DJANGO_SUPERUSER_PASSWORD=<another password from the password manager>
   POSTGRES_DB=${{Postgres.PGDATABASE}}
   POSTGRES_USER=${{Postgres.PGUSER}}
   POSTGRES_PASSWORD=${{Postgres.PGPASSWORD}}
   POSTGRES_HOST=${{Postgres.PGHOST}}
   POSTGRES_PORT=${{Postgres.PGPORT}}
   GUNICORN_BIND=[::]:8000
   ANTHROPIC_API_KEY=<a key from the Anthropic Console; without it "Gerar com IA" stays hidden>
   ```

5. `web` variables:

   ```text
   BACKEND_URL=http://${{backend.RAILWAY_PRIVATE_DOMAIN}}:8000
   PORT=80
   ```

6. Project settings, Environments: turn on PR environments. If "focused" PR environments is
   offered, turn it off: a preview where only `web` deploys has no backend to proxy to.
7. In `web` and `backend` settings, turn on "Wait for CI" where Railway offers it, so a red PR
   never deploys.

Each service builds the last stage of its Dockerfile (`use`). The backend runs its migrations on
every start, as use mode does.

## Accounts

The backend creates the `DJANGO_SUPERUSER_USERNAME` account on start when it does not exist, and
never changes it afterwards, except to set the password of an account the D-046 migration made
without one. Diogo signs in at `/admin/` with it to create the testers' accounts (Users, Add)
and to reset a forgotten password. There is no sign-up page and no email.

`/admin/` cannot delete an account that holds data (D-046): to pause someone, uncheck "Active".
To erase a person who asks for it, or a throwaway account, run
`python manage.py delete_owner <username>` in the `backend` container: it lists their rows, and
run again with `--confirm` it deletes them and the account (D-057). For a tester, run `day28`
first, because the rows it reads go too.

A tester's 28 days start at their first sign-in (D-061). To try the access link, use a throwaway
account: signing in with a tester's own link starts their window. Send the three links close
together: whoever first signs in more than 14 days after the first of them does not meet the bar.

## Gerar com IA

"Novo tema" shows "Gerar com IA" only when the backend has `ANTHROPIC_API_KEY` (D-049). Before
setting it, set a monthly spend limit for the key's workspace in the Anthropic Console: the
daily quota in the app (3 runs per person) is the only other limit. Each run is a row under
Content, Generations in `/admin/`, with its tokens, searches and estimated cost in US$. A run
takes a few minutes in a thread of the web process; a redeploy in the middle loses it, and the
screen offers "Gerar de novo" about 20 minutes later. The tests never reach the API: after
publishing a change to the calls (`content/ai.py`), make one run and read its row.

"Questões" uses the same key for its batches of 10 objective questions (D-050): 5 batches per
person a day, logged in the same table with kind "questões objetivas". Content, Objective
questions in `/admin/` lists the ones the blind check discarded and the ones a person reported
with "Gabarito errado", for review.

## Backups

- The host (D-047): a fourth service, `backup`, built like `backend` (`RAILWAY_DOCKERFILE_PATH`
  and the `POSTGRES_*` variables, `DJANGO_SECRET_KEY=${{backend.DJANGO_SECRET_KEY}}`,
  `BACKUP_DIR=/backup`), with a volume at `/backup`, start command
  `python manage.py backup --force`, cron `0 6 * * *` (03:00 in Bahia) and restart policy Never.
  Each run writes one export and removes those older than 30 days. "Run now" in the service
  makes one on demand.
- Restore: in `backup`, set the start command to
  `sh -c 'E=$(ls -d /backup/athenas-*[0-9] | tail -1) && python manage.py flush --noinput && python manage.py loaddata "$E/data.json"'`
  (or name the export instead of the newest), redeploy, check the log, then put the export
  command back. It replaces everything in the database, so make an export first. An export from
  before a deletion brings that person back: run `delete_owner` for them again (D-062). An export
  from before D-080 has no hints: after it loads, run the `python manage.py shell -c "..."` of the
  README's step that reads them again, as the start command inside the same `sh -c '...'`.
- Each person: Configurações, "Baixar meus dados" downloads a JSON of their own rows, without
  the account. It is a copy for them, not a restore path.

## Previews

Each pull request gets its own environment with its own empty database and a `web` domain that
Railway posts on the PR. The thread runs its smoke test (health, the main screens) against it
before asking for a merge. The environment is deleted when the PR closes.

## When something breaks

- Roll back: open the service, Deployments, pick the last good deployment, Redeploy. This works
  from a phone and changes no code.
- `502` from `/api/` with a healthy backend: the private network may be IPv6 only in this
  environment. Add `GUNICORN_BIND=[::]:8000` to `backend` and redeploy.
- `400 Bad Request` from `/api/`: the domain is missing from `DJANGO_ALLOWED_HOSTS`.
