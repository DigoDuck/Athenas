# Login area for the testers: plan

Status: A1, A2 and A4 accepted by Diogo ("siga") and built on 2026-12-16 (D-057); A3 and A5
wait for the testers' first week. Proposed 2026-12-16. Diogo asked for it in the project chat ("planeje a área de login"),
after asking whether the testers can already create accounts. This file plans what slice L1 of
`docs/plan-testers.md` needs around signing in. It changes no code; each slice below is its own
PR. Every choice has a recommended option; until Diogo answers section 6, slices follow it.

## 1. What exists today (D-044, D-046)

- Django session login, CSRF on every write, `IsAuthenticated` on every endpoint
  (`backend/config/auth.py`). Endpoints: `GET /api/auth/me/`, `POST /api/auth/login/`,
  `POST /api/auth/logout/`.
- Accounts are made by Diogo in `/admin/`. No sign-up, no email, no password reset by link.
  Passwords need 12 characters and pass Django's common and numeric checks.
- Cookies are secure-only on the host (`DJANGO_SECURE_COOKIES=1`); a session lasts two weeks.
- Each account sees only its own data (D-046). An account that holds data cannot be deleted
  (`PROTECT`); Diogo deactivates it, which also ends its open sessions on the next request.
- Screen: `frontend/src/pages/Login.jsx`, the brand and a two-field form on a raised panel. "Sair"
  sits in the navigation footer and reloads the page after logout.

## 2. Gaps found while reading the code

These are real today, not hypothetical. The first three matter before any tester signs in.

1. **No limit on login attempts.** D-044 accepted this and relied on long generated passwords.
   That holds for the testers only if Diogo really generates them; a tester who picks their own
   password later (section 3.2) can pick a weak one that still passes the validators. The admin
   login at `/admin/` has no limit either, and it guards the superuser.
2. **No clickjacking header.** `XFrameOptionsMiddleware` is not in `MIDDLEWARE` and nginx adds no
   `X-Frame-Options` or `frame-ancestors`, so any site can frame the app and `/admin/`.
3. **Diogo knows every tester's password.** He types it in the admin and sends it over a chat.
   The password then sits in the chat history of both phones, and the tester has no screen to
   change it.
4. **No HSTS.** The host serves https, but nothing tells the browser to refuse plain http next
   time. Low risk on Railway, one setting to fix.
5. **"Delete on request" has no tool.** Risk 4 of `docs/plan-testers.md` promises deletion on
   request, and the first-login note will say so, but `owner` is `PROTECT` and no command deletes
   one person's rows in the right order. Promising it without the tool is a broken promise.
6. **The tester does not know their username.** Diogo picks it in the admin; nothing shows it to
   the tester except his message.

## 3. Decisions

### 3.1 How accounts are created

| Option | Cost | Risk |
| --- | --- | --- |
| **A. Diogo creates them in the admin (today), plus a first-access link (3.2). Recommended.** | none new | three people, three accounts: fits |
| B. Sign-up page behind an invite code | a screen, a code model or setting, a migration | a leaked code opens accounts, and each account carries 3 theory and 5 question generations a day of AI cost |
| C. Open sign-up | the same screen, plus abuse handling | anyone with the link spends the AI quota; LGPD covers strangers' data |

Recommended A. With three testers a sign-up page is code nobody needs, and every account is a
door to the AI quota (`GENERATIONS_PER_DAY` in `content/services.py`). Revisit only if the
testers' phase ends with "yes" and more people are invited.

### 3.2 First access and password recovery

| Option | Cost | Risk |
| --- | --- | --- |
| **A. One-time link generated in the admin, sent by Diogo over chat. Recommended.** | an admin action, one endpoint, one screen; no dependency, no migration | a link forwarded within its validity lets someone set the password |
| B. Email (Django's SMTP backend with a Gmail app password, or a sending service) | a secret on the host, a sender address, deliverability; a service is a new dependency | an app password tied to Diogo's Gmail lives on the host |
| C. Diogo sets and resets passwords in the admin (today) | none | gap 3: he knows every password, and it stays in chat history |

Recommended A, because one mechanism covers three needs: first access, a forgotten password and
"I think someone saw my password". How it works:

- Diogo creates the account with no password (the admin's "unusable password" option) and picks
  the action "Gerar link de acesso" on it. The admin shows the link; he copies it to the chat.
- The link is `https://<site>/#/acesso/<uid>/<token>`, built with Django's own
  `default_token_generator` (the one its password reset uses). The token is part of the hash, so
  it never reaches a server log or a `Referer` header.
- The token stops working as soon as the password changes or the person signs in, and after
  `PASSWORD_RESET_TIMEOUT` (set to 2 days instead of Django's 3: the link travels by chat).
- The screen "Criar sua senha" shows the username, the first-access note (3.4) and two password
  fields with the same validators as the admin. Saving signs the person in.
- A forgotten password is the same action again. The login screen says "Esqueceu a senha? Peça
  um novo link ao Diogo." No "forgot password" form, since there is no email to send to.

Contrapoint worth weighing: option A keeps Diogo as the single point for recovery. If he is
unreachable for days, a tester who forgets the password stops studying. With three people who
know him, that is acceptable; it is the first thing to change if the group grows.

### 3.3 Changing the password inside the app

Recommended: a "Senha" section in Configurações with the current password and the new one twice,
`POST /api/auth/password/`. Django's `update_session_auth_hash` keeps this session and ends the
others, which is what a person who suspects a leak wants. Alternative: no screen, and every change
goes through a new link from Diogo (cheaper, but gap 3 comes back every time).

### 3.4 First-access note (LGPD)

Recommended: the note lives on the "Criar sua senha" screen, above the button, so reading it is
part of the first access and no "seen" flag is stored. Text, in pt-BR: what is stored (username,
the email if Diogo typed one, study history, answers, generated content), where (the host's
region from T1), who sees it (only the person; Diogo as the admin can read the database), how to
ask for deletion (a message to Diogo) and how long a deletion takes. The same text stays under
Configurações, "Seus dados".

The deletion it promises needs gap 5 closed first: a management command
`delete_owner <name>` that lists that person's rows, deletes them from the leaves up with
`--confirm` and deletes the account, with a test that checks no other person's row changes. It
keeps no copy of what it deletes (a copy would defeat the request); the daily exports still hold
the data until they expire after 30 days, and the note says so.

### 3.5 Limiting login attempts

| Option | Cost | Risk |
| --- | --- | --- |
| **A. A counter per username in Django's cache, checked by a small auth backend, so `/api/auth/login/` and `/admin/` share it. Recommended.** | about 30 lines and a test; no dependency | the default cache lives in each gunicorn worker (2), so the real limit is twice the number; restarts reset it |
| B. `django-axes` | a production dependency (needs Diogo's ok), its tables, its admin | more moving parts than three accounts need |
| C. Nothing (D-044) | none | gap 1 stays |

Recommended A: 5 failures for the same username in 15 minutes lock that username for 15 minutes;
the login answers 429 "Muitas tentativas. Tente de novo em 15 minutos." Keyed by username, not by
IP, because behind Railway and nginx every request reaches Django from the same internal address.
The price: anyone who knows a username can lock it for 15 minutes. With three testers that is a
nuisance, not a breach. Failures are logged (username, never the password) so Diogo can see an
attack in the backend logs.

### 3.6 Headers and cookies

Recommended, all built into Django, one line each:

- `XFrameOptionsMiddleware` back in `MIDDLEWARE` (gap 2).
- `SECURE_HSTS_SECONDS` of one day at first, raised to a year after a week without problems,
  only when `DJANGO_SECURE_COOKIES=1` (use mode on `127.0.0.1` stays http). No
  `includeSubDomains`: the app lives on a Railway subdomain it does not own.
- Keep: `SESSION_COOKIE_HTTPONLY` (default on), `SameSite=Lax` (default), the CSRF cookie
  readable by the frontend (it must be), the two-week session.

Not recommended now: a second factor for the admin (a dependency, and Diogo is on a phone), a
secret admin path (obscurity; nginx routes `/admin/` by name and would need to change too).

### 3.7 The sign-in screen and the dark theme

- The screen keeps its shape: the brand, one form, one button. It gains "Mostrar senha" (a 12
  character password typed on a phone fails often), the "Esqueceu a senha?" line and, on the
  first-access screen, the username shown back.
- Colors come only from the tokens, so the dark theme another thread is building reaches this
  screen with no screen code. One thing the theme thread must decide with this screen in mind:
  **before sign-in there is no account, so a theme saved in Configurações cannot be read**.
  Recommended: the choice lives in `localStorage` and an inline script in `index.html` applies it
  before React paints, falling back to `prefers-color-scheme`. Per device, not per account; for
  four people that is fine. If the theme is stored on the server instead, the login screen flashes
  the light theme on every visit.
- The dark theme changes a written rule ("light theme only in v1", `AGENTS.md`). Diogo asked for
  it, which is his ok; its PR records that in a `DECISIONS.md` entry.
- Phone first: sign in works from 360 px (plan-testers 3.6), and the first-access link will be
  opened on a phone, from a chat app.

### 3.8 Signing out

Kept as it is. One addition worth its two lines: a 403 on any API call after the session expires
(two weeks, a deactivation or a password change elsewhere) sends the person to the login screen
with "Sua sessão terminou. Entre de novo." instead of a broken screen.

## 4. Slices

| Slice | Class | What | Needs | Size |
| --- | --- | --- | --- | --- |
| A1 | CORE (security) | Attempt limit (3.5) covering `/admin/`, `XFrameOptionsMiddleware`, HSTS, failure log. Tests for the limit and the headers | nothing | S |
| A2 | CORE | First-access link: admin action, `POST /api/auth/access/`, "Criar sua senha" screen with the note, `PASSWORD_RESET_TIMEOUT`, "Esqueceu a senha?" line, "Mostrar senha". Tests: a used, expired or altered token answers 400; a weak password answers 400; success signs in | A1, the note's text approved by Diogo | M |
| A3 | PLUMBING | "Senha" and "Seus dados" in Configurações, the expired-session message | A2 | S |
| A4 | CORE | `delete_owner` command and its isolation test (gap 5) | nothing | S |
| A5 | PLUMBING | Sign-in and first-access screens in the dark theme | the theme thread's tokens and its `localStorage` choice | S |

Order: A1 and A4 first (no screens, they close real gaps), then A2, then A3; A5 follows the theme.
None needs a migration or a new dependency. L1 (creating the three accounts) waits for A1, A2 and
A4 on `main` and in production.

## 5. Risks and contrapoints

1. **Building login polish before anyone uses the app.** The testers have not signed in once, and
   the plan's own reading (plan-testers 7) counts days of use. Only A1, A2 and A4 block the launch;
   A3 and A5 can wait for the first week's feedback. If time is short, A2 alone (without A3) is
   enough, since a new link replaces a password change.
2. **The link travels through a chat app.** Anyone who reads that chat within 2 days can take the
   account. Mitigation: the token dies at first use, so the tester sees "link já usado" if someone
   got there first and tells Diogo.
3. **A username lock is a denial of service.** Accepted at this size (3.5).
4. **Diogo is the only recovery path** (3.2). Accepted for three people.
5. **Diogo can read everyone's data.** True for any admin of a database; the note says so instead
   of hiding it.
6. **Production is behind main.** The coordinator's latest check: production does not have #59 and
   #60 yet. A1 to A4 add to that queue; each publication is a deploy that needs Diogo's ok.

## 6. Questions only Diogo answers

1. Accounts only through the admin, no sign-up (3.1)? Recommended: yes.
2. First access and recovery by a link he sends over chat, no email (3.2)? Recommended: yes.
3. The first-access note's text (3.4): the agent drafts it in A2; he approves the wording.
4. A3 and A5 now, or after the testers' first week (5.1)? Recommended: after.
