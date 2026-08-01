#!/usr/bin/env python3
"""Build an Anki .apkg from a semicolon-separated deck .txt file.

Usage:
    ./build_apkg.py 07_31_family/07_31-family.txt
    ./build_apkg.py 07_31_family/07_31-family.txt --deck 07_31_family --out out.apkg

Defaults: deck name and output file are derived from the .txt's own name,
e.g. 07_29-31/07_29-31-vocab.txt -> deck "07_29-31-vocab", 07_29-31/07_29-31-vocab.apkg

Run ./setup.sh once first to create the .venv with genanki installed.
"""

import argparse
import hashlib
from pathlib import Path

import genanki


def stable_id(text: str) -> int:
    """Deterministic Anki id from a string, so re-exports update the same deck."""
    digest = hashlib.md5(text.encode("utf-8")).hexdigest()
    return int(digest[:12], 16) % (1 << 31) + (1 << 30)


MODEL = genanki.Model(
    stable_id("spanish-decks-basic-model"),
    "Basic (spanish decks)",
    fields=[{"name": "Front"}, {"name": "Back"}],
    templates=[
        {
            "name": "Card 1",
            "qfmt": "{{Front}}",
            "afmt": "{{FrontSide}}<hr id=answer>{{Back}}",
        }
    ],
    css=""".card {
  font-family: sans-serif;
  font-size: 22px;
  text-align: center;
  color: black;
  background-color: white;
}""",
)


def read_cards(txt_path: Path) -> list[tuple[str, str]]:
    cards = []
    for lineno, raw in enumerate(txt_path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):  # blank or #separator/#html header
            continue
        if ";" not in line:
            raise SystemExit(f"{txt_path}:{lineno}: no ';' separator -> {line!r}")
        front, back = line.split(";", 1)
        cards.append((front.strip(), back.strip()))
    if not cards:
        raise SystemExit(f"{txt_path}: no cards found")
    return cards


def build(txt_path: Path, deck_name: str, out_path: Path) -> int:
    cards = read_cards(txt_path)
    deck = genanki.Deck(stable_id(deck_name), deck_name)
    for front, back in cards:
        deck.add_note(genanki.Note(model=MODEL, fields=[front, back]))
    genanki.Package(deck).write_to_file(out_path)
    return len(cards)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("txt", type=Path, nargs="+", help="deck .txt file(s)")
    parser.add_argument("--deck", help="deck name (default: .txt file name without extension)")
    parser.add_argument("--out", type=Path, help="output .apkg path")
    args = parser.parse_args()

    if len(args.txt) > 1 and (args.deck or args.out):
        raise SystemExit("--deck/--out only work with a single input file")

    for txt in args.txt:
        deck_name = args.deck or txt.stem
        out = args.out or txt.parent / f"{deck_name}.apkg"
        count = build(txt, deck_name, out)
        print(f"{out} — deck {deck_name!r}, {count} cards")


if __name__ == "__main__":
    main()
