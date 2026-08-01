# Google Drive deck upload — spec

Documents what `upload_decks.py` does, why it's built the way it is, and the
full first-time onboarding flow a user goes through to get it working. This
file is the source of truth for that flow — the script itself only carries a
short pointer comment, not the full walkthrough.

## What it does

`upload_decks.py` takes a local date folder (e.g. `07_29-31/`, matching the
`MM_DD...` naming used across this project) and uploads every `.apkg` file in
it to Google Drive, under a folder of the same name inside a fixed parent
folder (default `Espanol A1 - anki`, overridable with `--parent`). `.txt`
sources are never uploaded.

### Flags

| Flag | Effect |
|---|---|
| `folder` (positional) | Local date folder to upload, e.g. `07_29-31` |
| `--parent NAME` | Drive parent folder name (default: `Espanol A1 - anki`) |
| `--dry-run` | Perform all real Drive lookups, report what would happen, write nothing |
| `-y`, `--yes` | Auto-confirm every prompt (for non-interactive/scripted runs) |

### Confirm-before-acting design

Every step that would change Drive state — reusing vs. creating the date
folder, uploading a new file vs. overwriting an existing one — first reports
what it found (already exists / doesn't exist yet) and then asks the user to
confirm before acting. This was a deliberate requirement: the script should
never silently create a folder or clobber a file. Example prompts:

```
The folder '07_29-31' already exists inside 'Espanol A1 - anki'.
It will be used for the upload. Proceed? [Y/n]

File '07_29-31-vocab.apkg' already exists in Drive folder 'Espanol A1 - anki/07_29-31'.
It will be overwritten with the local copy. Proceed? [Y/n]
```

`--yes` bypasses these prompts (auto-answers yes) for scripted use.

### Dry run

`--dry-run` is a *real* dry run, not a local-only preview: it authenticates
and performs the actual Drive lookups (parent folder, date folder, each
file), so what it reports reflects live Drive state. It just skips every
write (`create_folder`, file `create`/`update`) and skips the confirmation
prompts, since nothing is actually about to happen. Output is prefixed with
`(dry run)` on the lines describing what *would* occur.

If the target date folder doesn't exist yet during a dry run, there's
nothing to look up inside it — every local file is reported as "would upload
as new" without a per-file Drive query, since a nonexistent folder can't
contain anything.

### Idempotency / update semantics

Re-running the script for the same folder doesn't create duplicates: an
existing Drive folder with the same name is reused, and an existing file
with the same name is overwritten (`files.update`) rather than duplicated.

### Auth

- Scope: `https://www.googleapis.com/auth/drive.file` — the script can only
  see/manage files and folders it created itself, or that the user
  explicitly opened with it. It cannot browse the rest of the user's Drive.
- Practical consequence: the `--parent` folder must already be visible to
  the app (created through this script, or opened via the picker at least
  once) — see the onboarding flow below.
- Credentials: `credentials.json` (OAuth "Desktop app" client, downloaded
  from Google Cloud Console) must sit next to the script. First run opens a
  browser for consent; the resulting token is cached in `token.json` and
  silently refreshed on later runs.

### Supporting files

- `requirements.txt` — pinned dependency list (`genanki`,
  `google-api-python-client`, `google-auth-httplib2`,
  `google-auth-oauthlib`). Installed via `pip install -r requirements.txt`.
- `setup.sh` — creates `.venv/` and installs `requirements.txt` into it. Run
  once: `./setup.sh`.
- `build_apkg.py` — unrelated to Drive; builds `.apkg` files from the
  project's `.txt` deck sources. Runs before `upload_decks.py` in the normal
  workflow.

## Onboarding flow (first-time setup, step by step)

This is the complete path from "nothing set up" to "deck uploaded to Drive."
It only needs to be done once per machine (credentials.json / token.json are
reused after that).

### 1. Local environment

```
cd /home/thedivine/workspace/learning/spanish
./setup.sh
```

This creates `.venv/` and installs everything in `requirements.txt`. Nothing
Drive-related happens yet — this step is pure local Python setup.

### 2. Create a Google Cloud project

1. Go to https://console.cloud.google.com/
2. Create a new project (or reuse an existing personal one) — any name is
   fine, e.g. "spanish-anki-decks".
3. Make sure the new project is selected in the top project switcher before
   continuing — every following step happens inside this project.

### 3. Enable the Drive API

1. In the left sidebar (or search bar): **APIs & Services → Library**.
2. Search for "Google Drive API".
3. Click it, then **Enable**.

Without this the script's very first Drive API call fails with an
"API not enabled" error pointing back at this same page.

### 4. Configure the OAuth consent screen

1. **APIs & Services → OAuth consent screen**.
2. User type: **External** (this is a personal/unverified app, so External
   is correct even though only the owner will use it).
3. Fill in the required fields (app name, user support email, developer
   contact email) — none of this is shown to anyone but the account owner
   during consent, since the app stays unverified.
4. On the **Scopes** step, no changes are needed — the script requests its
   scope (`drive.file`) at runtime via the OAuth flow, not here.
5. On the **Test users** step, add the Google account that will run the
   script. Unverified apps only allow sign-in from accounts explicitly
   listed here — skipping this step causes the consent screen to reject the
   login with an "access blocked" error.
6. Save.

### 5. Create an OAuth client ID

1. **APIs & Services → Credentials → Create credentials → OAuth client ID**.
2. Application type: **Desktop app** (not "Web application" — the script
   uses a local loopback server for the redirect, which the Desktop app
   client type is set up for out of the box).
3. Give it any name, e.g. "spanish-decks-cli".
4. Create, then **Download JSON** on the resulting client.

### 6. Place the credentials file

Save the downloaded file as:

```
/home/thedivine/workspace/learning/spanish/credentials.json
```

The exact filename matters — the script looks for `credentials.json` next
to itself and exits early with a clear message if it's missing.

### 7. Prepare the Drive parent folder

Because of the restricted `drive.file` scope, the script cannot see a
pre-existing "Espanol A1 - anki" folder in the user's Drive unless the app
was involved in creating or opening it. Two ways to satisfy this:

- **Simplest:** don't pre-create the parent folder by hand — let the first
  run fail with the "no folder named ... found" message, then create it
  through Drive's UI, and on Google's file picker/consent screen make sure
  the app has been granted access to it (or just create the parent folder
  itself via a small one-off script call using the broader `drive` scope,
  then narrow back — see the scope note in the script's setup comment).
- **Recommended in practice:** create the "Espanol A1 - anki" folder
  manually in Drive first, under the account used for sign-in. On the very
  first OAuth consent, Google's consent screen for `drive.file` includes a
  picker step — select that folder there so the app is granted access to it
  specifically.

This is the one piece of the flow that's a little fiddly because of the
deliberately narrow scope; if it becomes a recurring pain point, switching
`SCOPES` in `upload_decks.py` to the full `drive` scope removes the need for
this step entirely, at the cost of the app being able to see the whole
Drive.

### 8. First run

```
.venv/bin/python upload_decks.py 07_29-31 --dry-run
```

Recommended first invocation: `--dry-run` performs real auth and real Drive
lookups without writing anything, so it's a safe way to confirm the whole
chain (credentials → consent → parent folder visibility → file lookups)
works before anything is created or overwritten.

What happens:

1. A browser window opens to Google's consent screen.
2. Sign in with the account added as a test user in step 4.
3. Google will show an "unverified app" warning (expected — this app was
   never submitted for verification, which is normal for a personal script).
   Click **Advanced → Go to (app name) (unsafe)** to proceed.
4. Approve the requested `drive.file` permission.
5. The browser shows a success page; control returns to the terminal.
6. `token.json` is written next to the script (permissions `0600`) — this
   caches the refresh token so future runs skip the browser step entirely
   until the token is revoked or the scope changes.

### 9. Real run

```
.venv/bin/python upload_decks.py 07_29-31
```

Walks through the confirm-before-acting prompts described above. Once
confirmed, the deck's `.apkg` files land in
`Espanol A1 - anki/07_29-31/` on Drive.

### Re-running later / on a new machine

- **Same machine:** `token.json` is reused silently; no browser prompt
  unless the token was revoked from the Google Account's
  [third-party access page](https://myaccount.google.com/permissions).
- **New machine:** `credentials.json` needs to be copied over (or steps
  2–6 repeated to mint a new one), then step 8 runs again to produce a new
  `token.json`.

## Open items / future onboarding improvements

Not built yet — noted here as the natural next steps if this becomes more
than a personal script:

- A `--setup-check` mode that verifies `credentials.json` exists, the Drive
  API responds, and the configured `--parent` folder is visible, printing a
  pass/fail per step instead of failing deep inside a Drive API call.
- Automating step 7 (parent folder visibility) by having the script offer to
  create the parent folder itself on first run if it's missing, rather than
  requiring the manual picker dance.
- Packaging steps 2–6 as a single `gcloud` CLI script for users comfortable
  with that tooling, as an alternative to the Cloud Console click-through.
