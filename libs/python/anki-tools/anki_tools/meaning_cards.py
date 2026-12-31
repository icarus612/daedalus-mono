#!/usr/bin/env python3
"""Put the meaning fields, templates and text on the live word and pair notes."""

import argparse
import copy
import os
from dataclasses import dataclass
from pathlib import Path

from anki.collection import Collection
from anki.errors import AnkiException, DBError
from anki.notes import Note

from anki_tools import immutable_words, variant_pairs, word_meanings
from anki_tools.audio_naming import get_anki_collection_path, strip_qualifier
from anki_tools.immutable_words_plan import SourceDocumentError, parse_word_list

SOURCE_PATH = Path(__file__).parent.parent / "tests" / "data" / "source-word-list.md"
NOTE_TYPE_IDS = (immutable_words.NEW_NOTE_TYPE_ID, variant_pairs.NOTE_TYPE_ID)


class Refusal(Exception):
    pass


@dataclass(frozen=True)
class Entry:
    section: str
    russian: str
    guid: str
    deck: str
    note_type_id: int
    values: list[str]


@dataclass(frozen=True)
class Change:
    entry: Entry
    note: Note
    values: dict[str, str]


@dataclass(frozen=True)
class Snapshot:
    notes: dict[int, tuple[str, dict[str, str]]]
    cards: dict[int, dict[str, object]]
    revlog: dict[int, tuple]


_CARD_COLUMNS = (
    ("note", "nid"),
    ("deck", "did"),
    ("ordinal", "ord"),
    ("type", "type"),
    ("queue", "queue"),
    ("due", "due"),
    ("interval", "ivl"),
    ("ease", "factor"),
    ("reps", "reps"),
    ("lapses", "lapses"),
    ("flags", "flags"),
    ("data", "data"),
)


def snapshot(col: Collection) -> Snapshot:
    names = {
        model["id"]: [field["name"] for field in model["flds"]]
        for model in col.models.all()
    }
    notes = {
        note_id: (guid, dict(zip(names[mid], flds.split("\x1f"))))
        for note_id, guid, mid, flds in col.db.all(
            "select id, guid, mid, flds from notes"
        )
    }
    columns = ", ".join(column for _, column in _CARD_COLUMNS)
    cards = {
        row[0]: {label: value for (label, _), value in zip(_CARD_COLUMNS, row[1:])}
        for row in col.db.all(f"select id, {columns} from cards")
    }
    revlog = {row[0]: tuple(row) for row in col.db.all("select * from revlog")}
    return Snapshot(notes, cards, revlog)


def compare(before: Snapshot, after: Snapshot) -> list[str]:
    """Every difference outside the four meaning fields."""
    differences = []
    for kind, old, new in (
        ("note", before.notes, after.notes),
        ("card", before.cards, after.cards),
        ("review", before.revlog, after.revlog),
    ):
        differences += [f"{kind} {key} removed" for key in old.keys() - new.keys()]
        differences += [f"{kind} {key} added" for key in new.keys() - old.keys()]
    for note_id, (guid, fields) in before.notes.items():
        if note_id not in after.notes:
            continue
        new_guid, new_fields = after.notes[note_id]
        if new_guid != guid:
            differences.append(f"note {note_id} guid changed")
        differences += [
            f"note {note_id} field {name!r} changed"
            for name, value in fields.items()
            if name not in word_meanings.FIELD_NAMES and new_fields.get(name) != value
        ]
    for card_id, columns in before.cards.items():
        if card_id not in after.cards:
            continue
        differences += [
            f"card {card_id} {label} changed: {value!r} -> "
            f"{after.cards[card_id][label]!r}"
            for label, value in columns.items()
            if after.cards[card_id][label] != value
        ]
    differences += [
        f"review {key} changed"
        for key, row in before.revlog.items()
        if key in after.revlog and after.revlog[key] != row
    ]
    return differences


def _entries(source: str, tables: str) -> list[Entry]:
    meanings = word_meanings.load_meanings(tables)
    rows = parse_word_list(Path(source).read_text(encoding="utf-8"))
    entries = [
        Entry(
            row.pos,
            row.russian,
            row.guid,
            row.deck,
            immutable_words.NEW_NOTE_TYPE_ID,
            word_meanings.meaning_for(row.pos, row.russian, meanings).fields(),
        )
        for row in rows
    ]
    entries += [
        Entry(
            pair.deck_leaf,
            pair.headword,
            pair.guid,
            pair.deck,
            variant_pairs.NOTE_TYPE_ID,
            word_meanings.meaning_for(pair.deck_leaf, pair.headword, meanings).fields(),
        )
        for pair in variant_pairs.load_pairs()
    ]
    return entries


def _resolve(word: str, entries: list[Entry]) -> Entry:
    section, separator, russian = word.rpartition(":")
    matches = [
        entry
        for entry in entries
        if russian in (entry.russian, strip_qualifier(entry.russian))
        and (not separator or entry.section == section)
    ]
    if not matches:
        raise Refusal(f"--replace {word}: unknown word")
    if len(matches) > 1:
        choices = ", ".join(f"{entry.section}:{entry.russian}" for entry in matches)
        raise Refusal(f"--replace {word}: ambiguous, one of {choices}")
    return matches[0]


def _layouts(col: Collection) -> tuple[list[dict], list[str]]:
    """The note types that need saving, and the fields they lack."""
    changed: list[dict] = []
    missing: list[str] = []
    for note_type_id in NOTE_TYPE_IDS:
        current = col.models.get(note_type_id)
        if current is None:
            raise Refusal(f"no note type with id {note_type_id} in the collection")
        names = {field["name"] for field in current["flds"]}
        missing += [
            f"{current['name']}: {name}"
            for name in word_meanings.FIELD_NAMES
            if name not in names
        ]
        updated = copy.deepcopy(current)
        immutable_words.add_meaning_layout(col, updated)
        if updated != current:
            changed.append(updated)
    return changed, missing


def _plan(
    col: Collection, entries: list[Entry], replaced: list[Entry]
) -> tuple[list[Change], list[Entry]]:
    """The writes to make and the words with no note; prints hand edits."""
    changes: list[Change] = []
    absent: list[Entry] = []
    for entry in entries:
        note_id = col.db.scalar(
            "select id from notes where guid = ? and mid = ?",
            entry.guid,
            entry.note_type_id,
        )
        if note_id is None:
            absent.append(entry)
            continue
        note = col.get_note(note_id)
        desired = dict(zip(word_meanings.FIELD_NAMES, entry.values))
        current = {name: note[name] if name in note else "" for name in desired}
        differing = {
            name: value for name, value in desired.items() if current[name] != value
        }
        label = f"{entry.section}:{entry.russian}"
        if entry in replaced:
            for name, value in differing.items():
                print(f"replace {label} {name}\n  old: {current[name]}\n  new: {value}")
            values = differing
        else:
            core_removed = bool(current["Uses"]) and not current["Core Idea"]
            edited = [
                name
                for name in differing
                if current[name] or (core_removed and name == "Core Idea")
            ]
            if core_removed and "Core Idea" not in edited:
                edited.insert(0, "Core Idea")
            if edited:
                print(f"hand edit, left alone: {label}: {', '.join(edited)}")
            values = (
                {}
                if core_removed
                else {n: v for n, v in differing.items() if not current[n]}
            )
        if values:
            changes.append(Change(entry, note, values))
    return changes, absent


def _report(entries: list[Entry], changes: list[Change], absent: list[Entry]) -> None:
    decks: dict[str, list[int]] = {}
    for entry in entries:
        counts = decks.setdefault(entry.deck, [0, 0])
        counts[0] += entry not in absent
    for change in changes:
        decks[change.entry.deck][1] += 1
    for deck, (found, updates) in decks.items():
        print(f"{deck}: {found} notes, {updates} to update")
    for entry in absent:
        text = " (has meaning text, skipped)" if any(entry.values) else ""
        print(f"not in the collection: {entry.section}:{entry.russian}{text}")


def _apply(col: Collection, args: argparse.Namespace, collection_path: str) -> None:
    entries = _entries(args.source, args.tables)
    replaced = [_resolve(word, entries) for word in args.replace]
    note_types, missing = _layouts(col)
    changes, absent = _plan(col, entries, replaced)
    _report(entries, changes, absent)
    if args.dry_run:
        print(f"Full upload needed: {'yes' if missing else 'no'}")
        print("Dry run: nothing written.")
        return
    if missing and not args.allow_full_upload:
        raise Refusal(
            f"Adding fields ({'; '.join(missing)}) forces a full upload. "
            "Nothing written; pass --allow-full-upload to go ahead."
        )
    if not args.no_backup:
        backup_dir = os.path.join(os.path.dirname(collection_path), "backups")
        os.makedirs(backup_dir, exist_ok=True)
        col.create_backup(
            backup_folder=backup_dir, force=True, wait_for_completion=True
        )
    before = snapshot(col)
    for note_type in note_types:
        col.models.update_dict(note_type)
    for change in changes:
        note = col.get_note(change.note.id)
        for name, value in change.values.items():
            note[name] = value
        col.update_note(note)
    differences = compare(before, snapshot(col))
    if differences:
        raise Refusal(
            "The collection changed outside the meaning fields:\n"
            + "\n".join(differences)
        )
    print(f"note types saved: {len(note_types)}, notes updated: {len(changes)}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anki-meaning-cards",
        description="Add the meaning layout and text to the word and pair notes.",
    )
    parser.add_argument("--collection", default=None)
    parser.add_argument("--source", default=str(SOURCE_PATH), help="word list")
    parser.add_argument(
        "--tables", default=str(word_meanings.DATA_DIR), help="meaning tables folder"
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--allow-full-upload", action="store_true")
    parser.add_argument(
        "--replace",
        action="append",
        default=[],
        metavar="WORD",
        help="overwrite this word's meaning fields; WORD or Section:WORD",
    )
    parser.add_argument("--no-backup", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    collection_path = args.collection or get_anki_collection_path()
    try:
        col = Collection(collection_path)
    except (DBError, AnkiException) as exc:
        print(f"Could not open the collection (is Anki running?): {exc}")
        raise SystemExit(1)
    try:
        _apply(col, args, collection_path)
    except (
        Refusal,
        OSError,
        SourceDocumentError,
        ValueError,
        AnkiException,
    ) as exc:
        print(exc)
        raise SystemExit(1)
    finally:
        col.close()


if __name__ == "__main__":
    main()
