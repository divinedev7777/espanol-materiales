#!/usr/bin/env python3
"""Build Anki .apkg files from semicolon-separated deck .txt files.

Usage:
    ./build_apkg.py 07_31_family/07_31-family.txt
    ./build_apkg.py 07_31_family/07_31-family.txt --deck 07_31_family --out out.apkg
    ./build_apkg.py 07_31_family/            # every .txt in that folder
    ./build_apkg.py decks/ --recursive       # every .txt in the tree below decks/
    ./build_apkg.py decks/08_17/ --bundle    # one 08_17.apkg with 08_17::* subdecks

Defaults: deck name and output file are derived from the .txt's own name,
e.g. 07_29-31/07_29-31-vocab.txt -> deck "07_29-31-vocab", 07_29-31/07_29-31-vocab.apkg
Each .apkg is written next to its source .txt.

Run ./setup.sh once first to create the .venv with genanki installed.
"""

import argparse
import hashlib
import re
from pathlib import Path

import genanki

IMG_SRC = re.compile(r'src="([^"]+)"')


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


def read_media(cards: list[tuple[str, str]], base_dir: Path) -> list[str]:
    """Files referenced by <img src="..."> in the cards, looked up next to the .txt."""
    media = []
    for front, back in cards:
        for src in IMG_SRC.findall(f"{front} {back}"):
            if src.startswith(("http://", "https://", "data:")):
                continue  # remote/inline, nothing to pack
            path = base_dir / src
            if not path.is_file():
                raise SystemExit(f"{base_dir}: missing media file {src!r}")
            if str(path) not in media:
                media.append(str(path))
    return media


def build(txt_path: Path, deck_name: str, out_path: Path) -> int:
    cards = read_cards(txt_path)
    deck = genanki.Deck(stable_id(deck_name), deck_name)
    for front, back in cards:
        deck.add_note(genanki.Note(model=MODEL, fields=[front, back]))
    media = read_media(cards, txt_path.parent)
    genanki.Package(deck, media_files=media).write_to_file(out_path)
    return len(cards)


def subdeck_name(bundle: str, txt_path: Path) -> str:
    """'08_17' + 08_17-demostrativos.txt -> '08_17::demostrativos'."""
    stem = txt_path.stem
    if stem.startswith(f"{bundle}-"):
        stem = stem[len(bundle) + 1 :]
    return f"{bundle}::{stem}"


def build_bundle(txt_paths: list[Path], bundle: str, out_path: Path) -> list[tuple[str, int]]:
    """One .apkg holding every .txt as a subdeck of `bundle`, so Anki nests them."""
    decks, built, media = [], [], []
    for txt in txt_paths:
        name = subdeck_name(bundle, txt)
        deck = genanki.Deck(stable_id(name), name)
        cards = read_cards(txt)
        for front, back in cards:
            deck.add_note(genanki.Note(model=MODEL, fields=[front, back]))
        decks.append(deck)
        built.append((name, len(cards)))
        media.extend(m for m in read_media(cards, txt.parent) if m not in media)
    genanki.Package(decks, media_files=media).write_to_file(out_path)
    return built


def collect_txts(paths: list[Path], recursive: bool) -> list[Path]:
    """Expand directories into the .txt files inside them, keep files as-is."""
    txts = []
    for path in paths:
        if path.is_dir():
            found = sorted(path.rglob("*.txt") if recursive else path.glob("*.txt"))
            if not found:
                where = "tree" if recursive else "folder"
                raise SystemExit(f"{path}: no .txt files in this {where}")
            txts.extend(found)
        elif path.is_file():
            txts.append(path)
        else:
            raise SystemExit(f"{path}: no such file or directory")
    return txts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("txt", type=Path, nargs="+", help="deck .txt file(s) and/or folder(s)")
    parser.add_argument("--deck", help="deck name (default: .txt file name without extension)")
    parser.add_argument("--out", type=Path, help="output .apkg path")
    parser.add_argument(
        "-r", "--recursive", action="store_true", help="for folders, also search subfolders"
    )
    parser.add_argument(
        "--bundle",
        nargs="?",
        const=True,
        help="pack every .txt into ONE .apkg as subdecks of this parent deck "
        "(default: the folder's name)",
    )
    args = parser.parse_args()

    txts = collect_txts(args.txt, args.recursive)

    if args.bundle:
        if args.deck:
            raise SystemExit("--deck does not apply to --bundle, use --bundle NAME")
        bundle = args.bundle
        if bundle is True:  # bare --bundle: name it after the folder given
            folders = {p.resolve() if p.is_dir() else p.resolve().parent for p in args.txt}
            if len(folders) != 1:
                raise SystemExit("bare --bundle needs a single folder, or pass --bundle NAME")
            bundle = folders.pop().name
        out = args.out or txts[0].parent / f"{bundle}.apkg"
        built = build_bundle(txts, bundle, out)
        for name, count in built:
            print(f"  {name} — {count} cards")
        print(f"{out} — deck {bundle!r}, {len(built)} subdecks, {sum(c for _, c in built)} cards")
        return

    if len(txts) > 1 and (args.deck or args.out):
        raise SystemExit("--deck/--out only work with a single input file")

    for txt in txts:
        deck_name = args.deck or txt.stem
        out = args.out or txt.parent / f"{deck_name}.apkg"
        count = build(txt, deck_name, out)
        print(f"{out} — deck {deck_name!r}, {count} cards")


if __name__ == "__main__":
    main()
