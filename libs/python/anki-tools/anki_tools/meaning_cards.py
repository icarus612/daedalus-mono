#!/usr/bin/env python3
"""Put the meaning fields, templates and text on the live word and pair notes.

Also writes the `Additional Info` changes listed in `--changes`.
"""

import argparse
import copy
import csv
import os
from dataclasses import dataclass
from pathlib import Path

from anki.collection import Collection, Config
from anki.errors import AnkiException, DBError
from anki.notes import Note

from anki_tools import immutable_words, variant_pairs, word_meanings
from anki_tools.audio_naming import get_anki_collection_path, strip_qualifier
from anki_tools.immutable_words_plan import SourceDocumentError, parse_word_list

SOURCE_PATH = Path(__file__).parent.parent / "tests" / "data" / "source-word-list.md"
NOTE_TYPE_IDS = (immutable_words.NEW_NOTE_TYPE_ID, variant_pairs.NOTE_TYPE_ID)
CHANGES_PATH = word_meanings.DATA_DIR / "approved-note-changes.tsv"
INFO_FIELD = "Additional Info"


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
class ListedChange:
    section: str
    russian: str
    guid: str
    old: str
    new: str

    @property
    def label(self) -> str:
        return f"{self.section}:{self.russian}"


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


def compare(
    before: Snapshot, after: Snapshot, allowed: dict[int, str] | None = None
) -> list[str]:
    """Every difference outside the four meaning fields.

    `allowed` maps a note id to the one new `Additional Info` text it may take.
    """
    allowed = allowed or {}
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
            if name not in word_meanings.FIELD_NAMES
            and new_fields.get(name) != value
            and not (
                name == INFO_FIELD
                and note_id in allowed
                and new_fields.get(name) == allowed[note_id]
            )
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


def _listed_changes(path: str) -> list[ListedChange]:
    with open(path, encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE)
        rows = [(reader.line_num, row) for row in reader]
    if not rows:
        return []
    words = word_meanings._known_words()
    listed: dict[tuple[str, str], ListedChange] = {}
    for line, row in rows:
        section, russian, old, new = (
            row.get(column) or "" for column in ("Section", "Russian", "Old", "New")
        )
        key = (section, russian)
        if key not in words:
            problem = "unknown key"
        elif key in listed:
            problem = "duplicate key"
        elif not old:
            problem = "empty Old"
        elif old == new:
            problem = "Old equals New"
        else:
            listed[key] = ListedChange(section, russian, words[key].guid, old, new)
            continue
        raise Refusal(f"{Path(path).name}: row {line}: {section}:{russian}: {problem}")
    return list(listed.values())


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


def _plan_listed(
    col: Collection, listed: list[ListedChange]
) -> tuple[dict[int, ListedChange], list[ListedChange], str]:
    """The listed writes by note id, the words with no note, and the counts line;
    prints hand edits."""
    writes: dict[int, ListedChange] = {}
    absent: list[ListedChange] = []
    applied = edited = 0
    for change in listed:
        note_id = col.db.scalar(
            "select id from notes where guid = ? and mid in (?, ?)",
            change.guid,
            *NOTE_TYPE_IDS,
        )
        if note_id is None:
            absent.append(change)
            continue
        note = col.get_note(note_id)
        if INFO_FIELD not in note:
            raise Refusal(f"{change.label}: the note has no {INFO_FIELD} field")
        current = note[INFO_FIELD]
        if current == change.old:
            writes[note_id] = change
        elif current == change.new:
            applied += 1
        else:
            edited += 1
            print(f"edited in Anki, left alone: {change.label} holds: {current}")
    counts = (
        f"listed notes: {len(writes)} hold the old text, "
        f"{applied} already the new text, {edited} edited in Anki"
    )
    return writes, absent, counts


def _report(entries: list[Entry], updated: set[str], absent: list[Entry]) -> None:
    decks: dict[str, list[int]] = {}
    for entry in entries:
        counts = decks.setdefault(entry.deck, [0, 0])
        counts[0] += entry not in absent
        counts[1] += entry.guid in updated
    for deck, (found, updates) in decks.items():
        print(f"{deck}: {found} notes, {updates} to update")
    for entry in absent:
        text = " (has meaning text, skipped)" if any(entry.values) else ""
        print(f"not in the collection: {entry.section}:{entry.russian}{text}")


def _write_back(col: Collection, originals: dict[int, list[str]]) -> None:
    """Restore field values byte for byte, with Anki's text normalising off."""
    normalize = col.get_config_bool(Config.Bool.NORMALIZE_NOTE_TEXT)
    col.set_config_bool(Config.Bool.NORMALIZE_NOTE_TEXT, False)
    try:
        for note_id, fields in originals.items():
            note = col.get_note(note_id)
            note.fields = fields
            col.update_note(note)
    finally:
        col.set_config_bool(Config.Bool.NORMALIZE_NOTE_TEXT, normalize)


def _apply(col: Collection, args: argparse.Namespace, collection_path: str) -> None:
    listed = _listed_changes(args.changes)
    entries = _entries(args.source, args.tables)
    replaced = [_resolve(word, entries) for word in args.replace]
    note_types, missing = _layouts(col)
    changes, absent = _plan(col, entries, replaced)
    listed_writes, listed_absent, listed_counts = _plan_listed(col, listed)
    writes = {change.note.id: dict(change.values) for change in changes}
    for note_id, listed_change in listed_writes.items():
        writes.setdefault(note_id, {})[INFO_FIELD] = listed_change.new
    updated = {change.entry.guid for change in changes}
    updated |= {change.guid for change in listed_writes.values()}
    _report(entries, updated, absent)
    reported = {f"{entry.section}:{entry.russian}" for entry in absent}
    for listed_change in listed_absent:
        if listed_change.label not in reported:
            print(f"not in the collection: {listed_change.label}")
    print(listed_counts)
    if args.dry_run:
        print(f"Full upload needed: {'yes' if missing else 'no'}")
        print("Dry run: nothing written.")
        return
    if missing and not args.allow_full_upload:
        raise Refusal(
            f"Adding fields ({'; '.join(missing)}) forces a full upload. "
            "Nothing written; pass --allow-full-upload to go ahead."
        )
    backup_dir = None
    if not args.no_backup:
        backup_dir = os.path.join(os.path.dirname(collection_path), "backups")
        os.makedirs(backup_dir, exist_ok=True)
        col.create_backup(
            backup_folder=backup_dir, force=True, wait_for_completion=True
        )
    before = snapshot(col)
    for note_type in note_types:
        col.models.update_dict(note_type)
    originals: dict[int, list[str]] = {}
    for note_id, values in writes.items():
        note = col.get_note(note_id)
        originals[note_id] = list(note.fields)
        for name, value in values.items():
            note[name] = value
        col.update_note(note)
    allowed = {note_id: change.new for note_id, change in listed_writes.items()}
    differences = compare(before, snapshot(col), allowed)
    if differences:
        _write_back(col, originals)
        backup = f" Backup folder: {backup_dir}" if backup_dir else ""
        raise Refusal(
            "The collection changed outside the allowed fields:\n"
            + "\n".join(differences)
            + f"\nThe old values were written back.{backup}"
        )
    print(f"note types saved: {len(note_types)}, notes updated: {len(writes)}")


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
    parser.add_argument(
        "--changes",
        default=str(CHANGES_PATH),
        help="approved Additional Info changes",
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
