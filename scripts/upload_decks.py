#!/usr/bin/env python3
"""Upload a date folder's .apkg decks to Google Drive.

Usage:
    ./upload_decks.py 07_29-31
    ./upload_decks.py 07_29-31 --dry-run
    ./upload_decks.py 07_29-31 --yes

Creates a folder named after the local folder (e.g. "07_29-31") inside the
Drive parent folder (default: "Espanol A1 - anki"), then uploads every .apkg
in it. Only .apkg files are uploaded — .txt sources are ignored.

Every action that looks something up or changes Drive (finding the parent
folder, creating or reusing the date folder, creating or overwriting each
file) is reported to you with what was found and what is about to happen,
and asks for confirmation before proceeding. Pass --yes to auto-confirm
every prompt (e.g. for non-interactive/scripted runs).

--dry-run still authenticates and performs all the real lookups against
Drive (parent folder, date folder, each file), so it reports exactly what
state exists right now — it just skips every write (no folder/file is
created or overwritten) and skips confirmation prompts, since nothing is
actually about to happen.

First run opens a browser for Google sign-in and caches the result in
token.json. It needs credentials.json (an OAuth "Desktop app" client) in
this directory — see spec.md for the full first-time setup walkthrough
(Cloud Console project, OAuth consent screen, credentials, first run).
"""

import argparse
import re
import sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/drive.file"]
HERE = Path(__file__).resolve().parent
CREDENTIALS_FILE = HERE / "credentials.json"
TOKEN_FILE = HERE / "token.json"

FOLDER_MIME = "application/vnd.google-apps.folder"
APKG_MIME = "application/octet-stream"
DATE_FOLDER_RE = re.compile(r"^\d{2}_\d{2}")


def get_service():
    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CREDENTIALS_FILE.exists():
                sys.exit(
                    f"Missing {CREDENTIALS_FILE.name} — see the setup note at the "
                    f"bottom of {Path(__file__).name}"
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json())
        TOKEN_FILE.chmod(0o600)
    return build("drive", "v3", credentials=creds)


def confirm(message: str, assume_yes: bool = False) -> bool:
    """Print message and ask the user to confirm. Returns True to proceed."""
    if assume_yes:
        print(f"{message} [Y/n] y  (--yes)")
        return True
    while True:
        answer = input(f"{message} [Y/n] ").strip().lower()
        if answer in ("", "y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("Please answer y or n.")


def escape(name: str) -> str:
    """Escape a name for use in a Drive query string literal."""
    return name.replace("\\", "\\\\").replace("'", "\\'")


def find_folder(service, name: str, parent_id: str | None = None) -> str | None:
    query = [f"name = '{escape(name)}'", f"mimeType = '{FOLDER_MIME}'", "trashed = false"]
    if parent_id:
        query.append(f"'{parent_id}' in parents")
    result = (
        service.files()
        .list(
            q=" and ".join(query),
            fields="files(id, name)",
            spaces="drive",
            pageSize=10,
            includeItemsFromAllDrives=True,
            supportsAllDrives=True,
        )
        .execute()
    )
    files = result.get("files", [])
    if len(files) > 1:
        where = "the parent folder" if parent_id else "your Drive"
        sys.exit(f"Found {len(files)} folders named {name!r} in {where} — resolve the ambiguity first")
    return files[0]["id"] if files else None


def create_folder(service, name: str, parent_id: str) -> str:
    folder = (
        service.files()
        .create(
            body={"name": name, "mimeType": FOLDER_MIME, "parents": [parent_id]},
            fields="id",
            supportsAllDrives=True,
        )
        .execute()
    )
    return folder["id"]


def find_file(service, name: str, parent_id: str) -> str | None:
    result = (
        service.files()
        .list(
            q=f"name = '{escape(name)}' and '{parent_id}' in parents and trashed = false",
            fields="files(id)",
            spaces="drive",
            pageSize=2,
            includeItemsFromAllDrives=True,
            supportsAllDrives=True,
        )
        .execute()
    )
    files = result.get("files", [])
    return files[0]["id"] if files else None


def upload(
    service,
    path: Path,
    parent_id: str | None,
    folder_label: str,
    assume_yes: bool,
    dry_run: bool = False,
) -> tuple[str, str] | None:
    """Upload path into parent_id, replacing a same-named file.

    Returns (id, action) on success, or None if the user declined or this is
    a dry run. parent_id may be None in a dry run when the target folder
    itself does not exist yet (nothing to look up — the file is new either way).
    """
    existing = find_file(service, path.name, parent_id) if parent_id else None

    if existing:
        print(f"File '{path.name}' already exists in Drive folder '{folder_label}'.")
        if dry_run:
            print(f"  (dry run) would overwrite: {path.name}")
            return None
        if not confirm("It will be overwritten with the local copy. Proceed?", assume_yes):
            print(f"  skipped: {path.name}")
            return None
    else:
        print(f"File '{path.name}' does not exist yet in Drive folder '{folder_label}'.")
        if dry_run:
            print(f"  (dry run) would upload as new: {path.name}")
            return None
        if not confirm("It will be uploaded as a new file. Proceed?", assume_yes):
            print(f"  skipped: {path.name}")
            return None

    media = MediaFileUpload(str(path), mimetype=APKG_MIME, resumable=True)
    if existing:
        file = (
            service.files()
            .update(fileId=existing, media_body=media, fields="id", supportsAllDrives=True)
            .execute()
        )
        return file["id"], "updated"
    file = (
        service.files()
        .create(
            body={"name": path.name, "parents": [parent_id]},
            media_body=media,
            fields="id",
            supportsAllDrives=True,
        )
        .execute()
    )
    return file["id"], "uploaded"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="local date folder, e.g. 07_29-31")
    parser.add_argument(
        "--parent",
        default="Espanol A1 - anki",
        help="Drive parent folder name (default: %(default)r)",
    )
    parser.add_argument("--dry-run", action="store_true", help="list what would be uploaded")
    parser.add_argument("-y", "--yes", action="store_true", help="auto-confirm every prompt")
    args = parser.parse_args()

    local = args.folder
    if not local.is_dir():
        sys.exit(f"{local} is not a directory")

    name = local.resolve().name
    if not DATE_FOLDER_RE.match(name):
        sys.exit(f"{name!r} does not start with a MM_DD date — expected e.g. 07_29-31")

    decks = sorted(local.glob("*.apkg"))
    if not decks:
        sys.exit(f"No .apkg files in {local} — run build_apkg.py first")

    if args.dry_run:
        print("Dry run — reading current Drive state, nothing will be created or uploaded.\n")

    service = get_service()

    print(f"Looking up parent folder '{args.parent}' in Drive...")
    parent_id = find_folder(service, args.parent)
    if not parent_id:
        sys.exit(
            f"No Drive folder named {args.parent!r} found. Create it in Drive first, or "
            f"pass --parent. Note: with the drive.file scope this script only sees folders "
            f"it created or that you opened with it."
        )
    print(f"Found parent folder '{args.parent}'.")

    target_id = find_folder(service, name, parent_id)
    if target_id:
        print(f"The folder '{name}' already exists inside '{args.parent}'.")
        if not args.dry_run and not confirm("It will be used for the upload. Proceed?", args.yes):
            sys.exit("Aborted.")
    else:
        print(f"The folder '{name}' does not exist inside '{args.parent}'.")
        if args.dry_run:
            print(f"  (dry run) would create: {args.parent}/{name}/")
        else:
            if not confirm("It will be created. Proceed?", args.yes):
                sys.exit("Aborted.")
            target_id = create_folder(service, name, parent_id)
            print(f"Created Drive folder '{args.parent}/{name}/'.")

    acted_on_any = False
    for deck in decks:
        result = upload(
            service,
            deck,
            target_id,
            folder_label=f"{args.parent}/{name}",
            assume_yes=args.yes,
            dry_run=args.dry_run,
        )
        if result is not None:
            _, action = result
            print(f"  {action}: {deck.name}")
            acted_on_any = True

    if args.dry_run:
        print("\nDry run complete — nothing was changed on Drive.")
    elif acted_on_any:
        print(f"\nDone — https://drive.google.com/drive/folders/{target_id}")
    else:
        print("\nNothing was uploaded.")


if __name__ == "__main__":
    main()

# Full onboarding flow (Cloud Console project, OAuth consent screen,
# credentials.json, first run, and the drive.file scope's parent-folder
# visibility caveat) is documented in spec.md, not here.
