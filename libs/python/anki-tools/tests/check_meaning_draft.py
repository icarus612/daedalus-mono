#!/usr/bin/env python3
"""Render a draft of the meaning tables on a copy of a collection and check it."""

import argparse
import shutil
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path

import card_bench
from anki.collection import Collection

from anki_tools import (
    card_dedup,
    case_ban,
    immutable_words,
    immutable_words_plan,
    variant_pairs,
    word_meanings,
)
from anki_tools.audio_naming import strip_stress

_WORD_LIST = Path(__file__).parent / "data" / "source-word-list.md"


def _copy(collection: Path, folder: str) -> Path:
    copy = Path(folder) / "collection.anki2"
    shutil.copy2(collection, copy)
    wal = Path(f"{collection}-wal")
    if wal.exists():
        shutil.copy2(wal, f"{copy}-wal")
    return copy


def _targets() -> dict[tuple[str, str], tuple[str, str]]:
    """`(section, russian)` to `(note type name, GUID)`."""
    text = _WORD_LIST.read_text(encoding="utf-8")
    targets = {
        (row.pos, row.russian): (immutable_words.NEW_NOTE_TYPE_NAME, row.guid)
        for row in immutable_words_plan.parse_word_list(text)
    }
    for pair in variant_pairs.load_pairs():
        targets[pair.deck_leaf, pair.headword] = (
            variant_pairs.NOTE_TYPE_NAME,
            pair.guid,
        )
    return targets


def _add_layout(col: Collection) -> None:
    for name in (immutable_words.NEW_NOTE_TYPE_NAME, variant_pairs.NOTE_TYPE_NAME):
        note_type = col.models.by_name(name)
        if note_type is not None:
            immutable_words.add_meaning_layout(col, note_type)
            col.models.update_dict(note_type)


def _side_hits(col: Collection, note_id: int, type_name: str) -> list[str]:
    note = col.get_note(note_id)
    name = type_name.removeprefix("Russian - ").removesuffix(" (Ellis Version)")
    headword = strip_stress(case_ban.visible_text(note.fields[0]))
    hits = []
    for card in note.cards():
        template = card.template()["name"]
        for side, html in (("front", card.question()), ("back", card.answer())):
            shown = card_bench.as_the_card_script_shows(html)
            for violation in card_dedup.violations(shown, card_bench.STRUCTURAL):
                key = card_bench.violation_key(name, headword, violation)
                if key not in card_bench.ALLOWED and key not in card_bench.OPEN:
                    hits.append(f"{template} {side}: {violation}")
    return hits


def _ban_hits(meaning: word_meanings.Meaning) -> list[str]:
    return [
        f"{field}: banned case wording: {hit}"
        for field, value in zip(word_meanings.FIELD_NAMES, meaning.fields())
        for hit in case_ban.ban_hits(card_dedup.strip_use_pills(value))
    ]


def _check(
    col: Collection, meanings: Mapping[tuple[str, str], word_meanings.Meaning]
) -> list[str]:
    _add_layout(col)
    targets = _targets()
    hits = []
    for (section, russian), meaning in meanings.items():
        word = f"{section} {russian}"
        hits += [f"{word}: {hit}" for hit in _ban_hits(meaning)]
        type_name, guid = targets[section, russian]
        note_id = col.db.scalar(
            "select id from notes where guid = ? and mid = ?",
            guid,
            col.models.id_for_name(type_name),
        )
        if note_id is None:
            hits.append(f"{word}: missing from the collection")
            continue
        note = col.get_note(note_id)
        for field, value in zip(word_meanings.FIELD_NAMES, meaning.fields()):
            note[field] = value
        col.update_note(note)
        hits += [f"{word}: {hit}" for hit in _side_hits(col, note_id, type_name)]
    return hits


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft", type=Path, help="folder holding the draft tables")
    parser.add_argument("collection", type=Path, help="collection to copy")
    args = parser.parse_args(argv)
    try:
        meanings = word_meanings.load_meanings(args.draft, draft=True)
    except word_meanings.MeaningError as exc:
        print(exc)
        return 1
    with tempfile.TemporaryDirectory(prefix="anki-meaning-draft-") as folder:
        col = Collection(str(_copy(args.collection, folder)))
        try:
            hits = _check(col, meanings)
        finally:
            col.close()
    for hit in hits:
        print(hit)
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
