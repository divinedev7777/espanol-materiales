#!/usr/bin/env bash
# Create the local .venv with the deps used by build_apkg.py and upload_decks.py.
# Run once:  ./setup.sh
set -euo pipefail

cd "$(dirname "$0")"
VENV=".venv"

if ! command -v python3 >/dev/null 2>&1; then
    echo "python3 not found on PATH" >&2
    exit 1
fi

if [ ! -d "$VENV" ]; then
    echo "Creating virtualenv in $VENV ..."
    python3 -m venv "$VENV"
fi

echo "Installing dependencies ..."
"$VENV/bin/python" -m pip install --quiet --upgrade pip
"$VENV/bin/python" -m pip install --quiet -r requirements.txt

chmod +x build_apkg.py upload_decks.py

cat <<EOF

Done. Build the decks in a folder with:

    $VENV/bin/python build_apkg.py 07_29-31/*.txt

Upload that folder's .apkg files to Google Drive with:

    $VENV/bin/python upload_decks.py 07_29-31

(the upload needs credentials.json — see the setup note in upload_decks.py)
EOF
