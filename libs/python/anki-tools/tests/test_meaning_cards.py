"""Contract tests for anki_tools.meaning_cards, written from contract l3 Packet D."""

import csv
import json
import os
import re
import sqlite3
from pathlib import Path

import pytest
from anki.collection import Collection

from anki_tools import (
    immutable_words,
    immutable_words_plan,
    meaning_cards,
    variant_pairs,
    word_meanings,
)

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
NEW_FIELDS = word_meanings.FIELD_NAMES

SOURCE_DOC = """# Fixture Word List

## Part 1: Russian Invariable Word Lists

### Prepositions (Test)
desc

| Rank | Russian | English |
|---|---|---|
| 1 | за | behind |

### Conjunctions (Test)
desc

| Rank | Russian | English |
|---|---|---|
| 1 | и | and |

### Particles (Test)
desc

| Rank | Russian | English |
|---|---|---|
| 1 | ведь | you see / after all |
| 2 | даже | even |
| 3 | разве | really? |

### Indeclinable Nouns (Test)
desc

| Rank | Russian | English |
|---|---|---|
| 1 | метро | metro |

### Base Adverbs (Test)
desc

| Rank | Russian | English | Info |
|---|---|---|---|
| 1 | где | where | Asking for a location |
"""

ABSENT = {("Particles", "разве"), ("Base Adverbs", "где")}
CHANGE_HEADER = ("Section", "Russian", "Old", "New")
SHIPPED_WORD_LIST = PACKAGE_ROOT / "tests" / "data" / "source-word-list.md"
PAIR_KEYS = [
    ("Prepositions", "в / во"),
    ("Particles", "пусть / пускай"),
    ("Conjunctions", "пусть / пускай"),
]
CORE_IDEAS = {
    ("Prepositions", "за"): "Beyond something",
    ("Particles", "ведь"): "Reminds of a known thing",
    ("Particles", "даже"): "Marks the unexpected",
    ("Particles", "разве"): "Doubts what was heard",
    ("Prepositions", "в / во"): "Inside something",
    ("Particles", "пусть / пускай"): "Lets something happen",
    ("Conjunctions", "пусть / пускай"): "Even though it happens",
}
USE_ROWS = [
    ("Prepositions", "за", "In return for", "Спаси'бо за по'мощь.", "Accusative"),
    ("Prepositions", "за", "Behind", "Сад за до'мом.", "Instrumental"),
    ("Particles", "ведь", "Reason", "Он ведь уста'л.", ""),
    ("Particles", "ведь", "Reminder", "Ведь я знал.", ""),
    ("Particles", "даже", "Surprise", "Он да'же не знал.", ""),
    ("Particles", "разве", "Doubt", "Ра'зве ты не знал?", ""),
    ("Prepositions", "в / во", "Place", "Я в до'ме.", "Prepositional"),
    ("Particles", "пусть / пускай", "Permission", "Пусть он спит.", ""),
    ("Conjunctions", "пусть / пускай", "Concession", "Пусть он спит.", ""),
]


def _write_table(path, rows):
    lines = ["\t".join(rows[0])]
    lines += ["\t".join(row.values()) for row in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_tables(folder):
    folder.mkdir()
    _write_table(
        folder / word_meanings.MEANINGS_FILE,
        [
            {
                "Section": section,
                "Russian": russian,
                "Core Idea": core,
                "Watch Out": "",
                "Approved": "yes",
                "Sources": "https://example.org/a | https://example.org/b",
            }
            for (section, russian), core in CORE_IDEAS.items()
        ],
    )
    orders: dict = {}
    uses = []
    for section, russian, name, example, case in USE_ROWS:
        orders[section, russian] = orders.get((section, russian), 0) + 1
        uses.append(
            {
                "Section": section,
                "Russian": russian,
                "Order": str(orders[section, russian]),
                "Use": name,
                "English": "for",
                "Case": case,
                "Example": example.replace("'", "\u0301"),
                "Example English": "An example.",
                "Example Source": "https://example.org/x",
            }
        )
    _write_table(folder / word_meanings.USES_FILE, uses)


CUE_ROW = (
    '<div class="cue-row">\n'
    '<span id="translation">{{Translation}}</span>\n'
    '<span id="prompt-hint">{{English Distinction}}</span>\n'
    "</div>\n"
)
EXTRAS = (
    '<div id="additional-info">{{Additional Info}}</div>\n'
    '<div id="examples">{{Examples}}</div>\n'
)


def _sides():
    russian = (
        '<div id="front">\n<span id="russian">{{Russian}}</span>\n</div>',
        f'{{{{FrontSide}}}}\n<div id="back">\n{CUE_ROW}{EXTRAS}</div>',
    )
    english = (
        f'<div id="front">\n<div id="deck">{{{{Deck}}}}</div>\n{CUE_ROW}</div>',
        '{{FrontSide}}\n<div id="back">\n'
        f'<span id="russian">{{{{Russian}}}}</span>\n{EXTRAS}</div>',
    )
    return russian, english


def _add_note_type(path, name, fixed_id, fields, templates):
    col = Collection(path)
    try:
        note_type = col.models.new(name)
        for field in fields:
            note_type["flds"].append(col.models.new_field(field))
        for template_name, (qfmt, afmt) in templates:
            template = col.models.new_template(template_name)
            template["qfmt"] = qfmt
            template["afmt"] = afmt
            note_type["tmpls"].append(template)
        note_type["css"] = ".card { font-family: arial; }"
        natural_id = col.models.add_dict(note_type).id
    finally:
        col.close()

    conn = sqlite3.connect(path)
    conn.create_collation(
        "unicase", lambda a, b: (a.lower() > b.lower()) - (a.lower() < b.lower())
    )
    try:
        for table, column in (
            ("notetypes", "id"),
            ("fields", "ntid"),
            ("templates", "ntid"),
        ):
            conn.execute(
                f"update {table} set {column} = ? where {column} = ?",
                (fixed_id, natural_id),
            )
        conn.commit()
    finally:
        conn.close()


def _add_note(col, note_type_id, deck, guid, values):
    note = col.new_note(col.models.get(note_type_id))
    for name, value in values.items():
        note[name] = value
    note.guid = guid
    col.add_note(note, col.decks.id(f"Scratch::{deck}"))


def _schedule(col):
    states = [
        # type, queue, due, ivl, factor, reps, lapses, flags
        (0, 0, 5, 0, 0, 0, 0, 0),
        (1, 1, 1_700_000_000, 0, 0, 1, 0, 1),
        (2, 2, 120, 30, 2500, 7, 1, 0),
        (2, -1, 90, 14, 2100, 4, 2, 2),
    ]
    for index, card_id in enumerate(col.db.list("select id from cards order by id")):
        state = states[index % len(states)]
        col.db.execute(
            "update cards set type=?, queue=?, due=?, ivl=?, factor=?, reps=?, "
            "lapses=?, flags=? where id=?",
            *state,
            card_id,
        )
        if state[5]:
            col.db.execute(
                "insert into revlog (id, cid, usn, ease, ivl, lastIvl, factor, "
                "time, type) values (?, ?, 0, 3, ?, 1, ?, 4000, 1)",
                1_600_000_000_000 + index,
                card_id,
                state[3],
                state[4],
            )


def _build_collection(path):
    russian, english = _sides()
    _add_note_type(
        path,
        immutable_words.NEW_NOTE_TYPE_NAME,
        immutable_words.NEW_NOTE_TYPE_ID,
        [f for f in immutable_words_plan.FIELD_NAMES if f not in NEW_FIELDS],
        [("Russian", russian), ("English", english)],
    )
    _add_note_type(
        path,
        variant_pairs.NOTE_TYPE_NAME,
        variant_pairs.NOTE_TYPE_ID,
        [f for f in variant_pairs.FIELD_NAMES if f not in NEW_FIELDS],
        [
            ("Russian", russian),
            ("Variant", (russian[0].replace("{{Russian}}", "{{Variant}}"), russian[1])),
            ("English", english),
        ],
    )
    pairs = {(p.deck_leaf, p.headword): p for p in variant_pairs.load_pairs()}
    col = Collection(path)
    try:
        for row in immutable_words_plan.parse_word_list(SOURCE_DOC):
            if (row.pos, row.russian) in ABSENT:
                continue
            _add_note(
                col,
                immutable_words.NEW_NOTE_TYPE_ID,
                row.pos,
                row.guid,
                {"Russian": row.russian, "Translation": row.english},
            )
        for key in PAIR_KEYS:
            values = dict(
                zip(
                    variant_pairs.FIELD_NAMES,
                    pairs[key].fields(meanings={}),
                    strict=True,
                )
            )
            _add_note(
                col,
                variant_pairs.NOTE_TYPE_ID,
                key[0],
                pairs[key].guid,
                {k: v for k, v in values.items() if k not in NEW_FIELDS},
            )
        _schedule(col)
    finally:
        col.close()


class Scratch:
    def __init__(self, root):
        self.root = root
        self.path = str(root / "collection" / "collection.anki2")
        self.source = root / "source.md"
        self.tables = root / "tables"
        Path(self.path).parent.mkdir()
        self.source.write_text(SOURCE_DOC, encoding="utf-8")
        _write_tables(self.tables)
        self.changes = root / "changes.tsv"
        self.list_changes()
        _build_collection(self.path)
        self.meanings = word_meanings.load_meanings(self.tables)
        pairs = {(p.deck_leaf, p.headword): p for p in variant_pairs.load_pairs()}
        self.guids = {
            (row.pos, row.russian): row.guid
            for row in immutable_words_plan.parse_word_list(SOURCE_DOC)
        }
        self.guids.update({key: pairs[key].guid for key in PAIR_KEYS})

    def run(self, *flags, backup=False):
        argv = [
            "--collection",
            self.path,
            "--source",
            str(self.source),
            "--tables",
            str(self.tables),
            "--changes",
            str(self.changes),
            *flags,
        ]
        if not backup:
            argv.append("--no-backup")
        try:
            meaning_cards.main(argv)
        except SystemExit as exit_:
            return 0 if exit_.code is None else exit_.code
        return 0

    def list_changes(self, *rows):
        lines = ["\t".join(CHANGE_HEADER)]
        lines += ["\t".join((*key, old, new)) for key, old, new in rows]
        self.changes.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def info(self, key):
        return self.fields(key)["Additional Info"]

    def note_id(self, key):
        col = Collection(self.path)
        try:
            return col.db.scalar("select id from notes where guid = ?", self.guids[key])
        finally:
            col.close()

    def decks(self):
        col = Collection(self.path)
        try:
            return sorted((d.id, d.name) for d in col.decks.all_names_and_ids())
        finally:
            col.close()

    def expected(self, key):
        return self.meanings.get(key, word_meanings.Meaning()).fields()

    def fields(self, key):
        col = Collection(self.path)
        try:
            note_id = col.db.scalar(
                "select id from notes where guid = ?", self.guids[key]
            )
            return dict(col.get_note(note_id).items())
        finally:
            col.close()

    def new_fields(self, key):
        fields = self.fields(key)
        return [fields[name] for name in NEW_FIELDS]

    def edit(self, key, **values):
        col = Collection(self.path)
        try:
            note_id = col.db.scalar(
                "select id from notes where guid = ?", self.guids[key]
            )
            note = col.get_note(note_id)
            for name, value in values.items():
                note[name.replace("_", " ")] = value
            col.update_note(note)
        finally:
            col.close()

    def state(self):
        col = Collection(self.path)
        try:
            return {
                "notes": col.db.all(
                    "select id, guid, mid, mod, flds from notes order by id"
                ),
                "cards": col.db.all("select * from cards order by id"),
                "revlog": col.db.all("select * from revlog order by id"),
                "scm": col.db.scalar("select scm from col"),
                "models": json.dumps(
                    [
                        col.models.get(ntid)
                        for ntid in (
                            immutable_words.NEW_NOTE_TYPE_ID,
                            variant_pairs.NOTE_TYPE_ID,
                        )
                    ],
                    sort_keys=True,
                ),
            }
        finally:
            col.close()


@pytest.fixture
def scratch(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    return Scratch(tmp_path)


@pytest.fixture
def upgraded(scratch, capsys):
    assert scratch.run("--allow-full-upload") == 0
    capsys.readouterr()
    return scratch


def _output(capsys):
    captured = capsys.readouterr()
    return captured.out + captured.err


def _field_names(path, note_type_id):
    col = Collection(path)
    try:
        return [f["name"] for f in col.models.get(note_type_id)["flds"]]
    finally:
        col.close()


def test_bin_entry_points_at_the_module():
    package = json.loads((PACKAGE_ROOT / "package.json").read_text(encoding="utf-8"))
    assert package["bin"]["anki-meaning-cards"].endswith("meaning_cards.py")


def test_full_upload_is_refused_without_the_flag(scratch, capsys):
    before = scratch.state()

    assert scratch.run() != 0

    assert "upload" in _output(capsys).lower()
    assert scratch.state() == before


def test_dry_run_writes_nothing_and_reports(scratch, capsys):
    before = scratch.state()

    assert scratch.run("--dry-run") == 0

    out = _output(capsys)
    assert scratch.state() == before
    assert "upload" in out.lower()
    for deck in ("Prepositions", "Particles", "Conjunctions"):
        assert deck in out
    for _, russian in ABSENT:
        assert russian in out


def test_dry_run_with_the_upload_flag_still_writes_nothing(scratch):
    before = scratch.state()

    assert scratch.run("--dry-run", "--allow-full-upload") == 0

    assert scratch.state() == before


def test_run_adds_the_fields_and_fills_them_by_guid(scratch, capsys):
    before = scratch.state()

    assert scratch.run("--allow-full-upload") == 0

    out = _output(capsys)
    for _, russian in ABSENT:
        assert russian in out
    for note_type_id in (
        immutable_words.NEW_NOTE_TYPE_ID,
        variant_pairs.NOTE_TYPE_ID,
    ):
        assert tuple(_field_names(scratch.path, note_type_id)[-4:]) == NEW_FIELDS
    for key in scratch.guids:
        if key not in ABSENT:
            assert scratch.new_fields(key) == scratch.expected(key), key
    after = scratch.state()
    assert [row[:3] for row in after["notes"]] == [row[:3] for row in before["notes"]]
    for old, new in zip(before["notes"], after["notes"], strict=True):
        assert new[4].split("\x1f")[:-4] == old[4].split("\x1f")
    assert after["cards"] == before["cards"]
    assert after["revlog"] == before["revlog"]


def test_run_applies_the_meaning_layout_to_both_note_types(upgraded):
    col = Collection(upgraded.path)
    try:
        for note_type_id in (
            immutable_words.NEW_NOTE_TYPE_ID,
            variant_pairs.NOTE_TYPE_ID,
        ):
            note_type = col.models.get(note_type_id)
            assert word_meanings.FIELD_NAMES[0] in "".join(
                t["qfmt"] + t["afmt"] for t in note_type["tmpls"]
            )
    finally:
        col.close()


def test_second_run_changes_nothing_and_needs_no_flag(upgraded):
    before = upgraded.state()

    assert upgraded.run() == 0

    assert upgraded.state() == before


@pytest.mark.parametrize(
    "key, field, text",
    [
        (("Particles", "даже"), "Core_Idea", "My own words"),
        (("Particles", "ведь"), "Watch_Out", "Filled where the source is empty"),
        (("Conjunctions", "и"), "Core_Idea", "A word without source text"),
        (("Prepositions", "в / во"), "Core_Idea", "My pair words"),
    ],
)
def test_a_hand_edit_is_listed_and_left_alone(upgraded, capsys, key, field, text):
    upgraded.edit(key, **{field: text})

    assert upgraded.run() == 0

    assert key[1] in _output(capsys)
    assert upgraded.fields(key)[field.replace("_", " ")] == text


@pytest.mark.parametrize("key", [("Particles", "ведь"), ("Conjunctions", "и")])
def test_uses_without_a_core_idea_is_a_listed_hand_edit(upgraded, capsys, key):
    upgraded.edit(key, Core_Idea="", Uses="hand written uses")

    assert upgraded.run() == 0

    assert key[1] in _output(capsys)
    assert upgraded.fields(key)["Uses"] == "hand written uses"


@pytest.mark.parametrize("argument", ["даже", "Particles:даже"])
def test_replace_overwrites_only_the_named_word(upgraded, capsys, argument):
    upgraded.edit(("Particles", "даже"), Core_Idea="My own words")
    upgraded.edit(("Particles", "ведь"), Core_Idea="Another hand edit")

    assert upgraded.run("--replace", argument) == 0

    out = _output(capsys)
    assert "My own words" in out
    assert CORE_IDEAS["Particles", "даже"] in out
    assert upgraded.new_fields(("Particles", "даже")) == upgraded.expected(
        ("Particles", "даже")
    )
    assert upgraded.fields(("Particles", "ведь"))["Core Idea"] == "Another hand edit"


def test_replace_is_repeatable(upgraded):
    keys = [("Particles", "даже"), ("Particles", "ведь")]
    for key in keys:
        upgraded.edit(key, Core_Idea="My own words")

    assert upgraded.run("--replace", "даже", "--replace", "ведь") == 0

    for key in keys:
        assert upgraded.new_fields(key) == upgraded.expected(key)


def test_replace_with_a_section_picks_one_of_two_pairs(upgraded):
    particle = ("Particles", "пусть / пускай")
    conjunction = ("Conjunctions", "пусть / пускай")
    for key in (particle, conjunction):
        upgraded.edit(key, Core_Idea="My own words")

    assert upgraded.run("--replace", "Particles:пусть / пускай") == 0

    assert upgraded.new_fields(particle) == upgraded.expected(particle)
    assert upgraded.fields(conjunction)["Core Idea"] == "My own words"


@pytest.mark.parametrize("argument", ["несуществует", "пусть / пускай"])
def test_unknown_or_ambiguous_replace_writes_nothing(scratch, argument):
    before = scratch.state()

    assert scratch.run("--allow-full-upload", "--replace", argument) != 0

    assert scratch.state() == before


def test_backup_is_made_before_writing(scratch):
    def backups():
        return {
            path
            for pattern in ("*.colpkg", "*.anki2", "*.bak", "*.anki2.*")
            for path in scratch.root.rglob(pattern)
        }

    before = backups()

    assert scratch.run("--allow-full-upload", backup=True) == 0

    assert backups() - before


def test_a_due_change_during_the_write_exits_non_zero(scratch, capsys):
    conn = sqlite3.connect(scratch.path)
    card_id = conn.execute("select min(id) from cards").fetchone()[0]
    conn.execute(
        "create trigger seeded_due_change after update on notes begin "
        f"update cards set due = due + 1 where id = {card_id}; end"
    )
    conn.commit()
    conn.close()

    assert scratch.run("--allow-full-upload") != 0

    out = _output(capsys)
    assert "due" in out.lower() or str(card_id) in out


def _compare_after(path, change):
    col = Collection(path)
    try:
        before = meaning_cards.snapshot(col)
        change(col)
        return meaning_cards.compare(before, meaning_cards.snapshot(col))
    finally:
        col.close()


def test_compare_of_an_untouched_collection_is_empty(scratch):
    assert _compare_after(scratch.path, lambda col: None) == []


def test_compare_ignores_added_fields_and_their_values(scratch):
    def change(col):
        note_type = col.models.get(immutable_words.NEW_NOTE_TYPE_ID)
        immutable_words.add_meaning_layout(col, note_type)
        col.models.update_dict(note_type)
        note = col.get_note(
            col.db.scalar(
                "select id from notes where mid = ?",
                immutable_words.NEW_NOTE_TYPE_ID,
            )
        )
        note["Core Idea"] = "new text"
        col.update_note(note)

    assert _compare_after(scratch.path, change) == []


@pytest.mark.parametrize(
    "sql",
    [
        f"update cards set {column} = {column} + 1 "
        "where id = (select min(id) from cards)"
        for column in (
            "nid",
            "did",
            "ord",
            "type",
            "queue",
            "due",
            "ivl",
            "factor",
            "reps",
            "lapses",
            "flags",
        )
    ]
    + [
        "update cards set data = '{\"s\":1.5}' where id = (select min(id) from cards)",
        "delete from cards where id = (select min(id) from cards)",
        "delete from revlog where id = (select min(id) from revlog)",
        "update revlog set ease = 1 where id = (select min(id) from revlog)",
        "update notes set guid = 'changed' where id = (select min(id) from notes)",
        "update notes set flds = 'changed' || flds "
        "where id = (select min(id) from notes)",
    ],
)
def test_compare_reports_a_seeded_change(scratch, sql):
    differences = _compare_after(scratch.path, lambda col: col.db.execute(sql))

    assert differences
    assert all(isinstance(item, str) and item for item in differences)


def test_the_module_is_executable():
    path = PACKAGE_ROOT / "anki_tools" / "meaning_cards.py"
    assert os.access(path, os.X_OK)


WORD = ("Particles", "даже")
OTHER = ("Particles", "ведь")
THIRD = ("Conjunctions", "и")
PAIR = ("Prepositions", "в / во")
SECTION_PAIR = ("Conjunctions", "пусть / пускай")
MISSING = ("Base Adverbs", "где")
OLD = 'old "quoted" <br> text'
NEW = '"new" text <b>kept</b> as stored'


def _counts(old, new, edited):
    return (
        f"listed notes: {old} hold the old text, {new} already the new text, "
        f"{edited} edited in Anki"
    )


def _label(key):
    return f"{key[0]}:{key[1]}"


def _older_fields(state):
    return {row[0]: row[4].split("\x1f") for row in state["notes"]}


def _assert_all_but_note_text_kept(before, after):
    assert [row[:3] for row in after["notes"]] == [row[:3] for row in before["notes"]]
    for name in ("cards", "revlog", "scm", "models"):
        assert after[name] == before[name], name


@pytest.mark.parametrize("key", [WORD, THIRD, PAIR, SECTION_PAIR])
def test_a_listed_note_holding_old_gets_new(upgraded, capsys, key):
    upgraded.edit(key, Additional_Info=OLD)
    upgraded.list_changes((key, OLD, NEW))
    before, decks = upgraded.state(), upgraded.decks()

    assert upgraded.run() == 0

    assert _counts(1, 0, 0) in _output(capsys)
    assert upgraded.info(key) == NEW
    after = upgraded.state()
    _assert_all_but_note_text_kept(before, after)
    assert upgraded.decks() == decks
    note_id = upgraded.note_id(key)
    old_fields, new_fields = _older_fields(before), _older_fields(after)
    changed = [
        (nid, a, b)
        for nid in old_fields
        for a, b in zip(old_fields[nid], new_fields[nid], strict=True)
        if a != b
    ]
    assert changed == [(note_id, OLD, NEW)]


def test_an_empty_new_clears_the_field_and_keeps_the_note(upgraded, capsys):
    upgraded.edit(PAIR, Additional_Info=OLD)
    upgraded.list_changes((PAIR, OLD, ""))
    before = upgraded.state()

    assert upgraded.run() == 0

    assert upgraded.info(PAIR) == ""
    _assert_all_but_note_text_kept(before, upgraded.state())
    capsys.readouterr()
    cleared = upgraded.state()
    assert upgraded.run() == 0
    assert _counts(0, 1, 0) in _output(capsys)
    assert upgraded.state() == cleared


def test_a_listed_note_already_holding_new_is_skipped(upgraded, capsys):
    upgraded.edit(WORD, Additional_Info=NEW)
    upgraded.list_changes((WORD, OLD, NEW))
    before = upgraded.state()

    assert upgraded.run() == 0

    assert _counts(0, 1, 0) in _output(capsys)
    assert upgraded.state() == before


@pytest.mark.parametrize("key", [WORD, PAIR])
def test_a_note_edited_in_anki_is_left_alone_and_reported(upgraded, capsys, key):
    upgraded.edit(key, Additional_Info="what I typed myself")
    upgraded.list_changes((key, OLD, NEW))
    before = upgraded.state()

    assert upgraded.run() == 0

    out = _output(capsys)
    assert (
        f"edited in Anki, left alone: {_label(key)} holds: what I typed myself" in out
    )
    assert _counts(0, 0, 1) in out
    assert upgraded.state() == before


def test_a_listed_word_missing_from_the_collection_is_reported(upgraded, capsys):
    upgraded.edit(WORD, Additional_Info=OLD)
    upgraded.list_changes((MISSING, OLD, NEW), (WORD, OLD, NEW))

    assert upgraded.run() == 0

    out = _output(capsys)
    assert f"not in the collection: {_label(MISSING)}" in out
    assert _counts(1, 0, 0) in out
    assert upgraded.info(WORD) == NEW


@pytest.mark.parametrize("flags", [("--dry-run",), ()])
def test_dry_and_real_runs_count_the_listed_notes(upgraded, capsys, flags):
    upgraded.edit(WORD, Additional_Info=OLD)
    upgraded.edit(PAIR, Additional_Info=OLD)
    upgraded.edit(OTHER, Additional_Info=NEW)
    upgraded.edit(THIRD, Additional_Info="mine")
    upgraded.list_changes(
        *((key, OLD, NEW) for key in (WORD, PAIR, OTHER, THIRD, MISSING))
    )
    before = upgraded.state()

    assert upgraded.run(*flags) == 0

    out = _output(capsys)
    assert _counts(2, 1, 1) in out
    assert f"edited in Anki, left alone: {_label(THIRD)} holds: mine" in out
    if flags:
        assert upgraded.state() == before
    else:
        assert [upgraded.info(k) for k in (WORD, PAIR, OTHER, THIRD)] == [
            NEW,
            NEW,
            NEW,
            "mine",
        ]


def test_a_second_run_after_a_change_changes_nothing(upgraded, capsys):
    upgraded.edit(WORD, Additional_Info=OLD)
    upgraded.list_changes((WORD, OLD, NEW))
    assert upgraded.run() == 0
    capsys.readouterr()
    after_first = upgraded.state()

    assert upgraded.run() == 0

    assert _counts(0, 1, 0) in _output(capsys)
    assert upgraded.state() == after_first


def test_a_header_only_file_means_no_changes(upgraded):
    upgraded.edit(WORD, Additional_Info=OLD)
    before = upgraded.state()

    assert upgraded.run() == 0

    assert upgraded.state() == before


def test_the_first_upload_run_also_writes_the_listed_change(scratch):
    scratch.edit(WORD, Additional_Info=OLD)
    scratch.list_changes((WORD, OLD, NEW))
    before = scratch.state()

    assert scratch.run() != 0
    assert scratch.state() == before

    assert scratch.run("--allow-full-upload") == 0
    assert scratch.info(WORD) == NEW
    assert scratch.new_fields(WORD) == scratch.expected(WORD)
    after = scratch.state()
    assert after["cards"] == before["cards"]
    assert after["revlog"] == before["revlog"]


def test_replace_does_not_overwrite_an_edited_additional_info(upgraded):
    upgraded.edit(WORD, Core_Idea="My own words", Additional_Info="mine")
    upgraded.list_changes((WORD, OLD, NEW))

    assert upgraded.run("--replace", "даже") == 0

    assert upgraded.info(WORD) == "mine"
    assert upgraded.new_fields(WORD) == upgraded.expected(WORD)


GOOD_ROWS = [(WORD, OLD, NEW), (OTHER, OLD, NEW), (THIRD, OLD, NEW)]


@pytest.mark.parametrize(
    "bad",
    [
        (("Particles", "несуществует"), OLD, NEW),
        (("Conjunctions", "даже"), OLD, NEW),
        (WORD, "another old", NEW),
        (PAIR, "", NEW),
        (PAIR, OLD, OLD),
    ],
    ids=["unknown", "wrong-section", "duplicate", "empty-old", "old-equals-new"],
)
def test_a_loading_error_names_the_row_and_writes_nothing(scratch, capsys, bad):
    scratch.edit(WORD, Additional_Info=OLD)
    scratch.list_changes(*GOOD_ROWS, bad)
    before = scratch.state()

    assert scratch.run("--allow-full-upload") == 1

    out = _output(capsys)
    assert re.search(r"(?i)\b(row|line)\D{0,3}[45]\b", out), out
    assert bad[0][1] in out
    assert scratch.state() == before


@pytest.mark.parametrize("named", [True, False], ids=["with-backup", "no-backup"])
def test_a_failed_comparison_restores_every_written_note(
    upgraded, capsys, monkeypatch, named
):
    upgraded.edit(WORD, Additional_Info=OLD, Core_Idea="", Uses="")
    upgraded.edit(PAIR, Additional_Info=OLD)
    upgraded.edit(THIRD, Additional_Info="mine")
    upgraded.list_changes(*((key, OLD, NEW) for key in (WORD, PAIR, THIRD)))
    before = upgraded.state()
    files_before = set(upgraded.root.rglob("*"))
    monkeypatch.setattr(
        meaning_cards, "compare", lambda *args, **kwargs: ["seeded difference"]
    )

    assert upgraded.run(backup=named) == 1

    out = _output(capsys)
    assert re.search(r"(?i)restor|put back|written back|wrote back", out), out
    assert _older_fields(upgraded.state()) == _older_fields(before)
    assert upgraded.state()["cards"] == before["cards"]
    if named:
        backups = [
            path
            for path in set(upgraded.root.rglob("*")) - files_before
            if path.is_file() and path.suffix in (".colpkg", ".anki2", ".bak")
        ]
        assert backups
        assert any(str(path.parent) in out for path in backups), out


def _compare_allowing(scratch, change, allowed_keys):
    allowed = {scratch.note_id(key): NEW for key in allowed_keys}
    col = Collection(scratch.path)
    try:
        before = meaning_cards.snapshot(col)
        change(col)
        return meaning_cards.compare(
            before, meaning_cards.snapshot(col), allowed=allowed
        )
    finally:
        col.close()


def _write(scratch, key, field, value):
    note_id = scratch.note_id(key)

    def change(col):
        note = col.get_note(note_id)
        note[field] = value
        col.update_note(note)

    return change


@pytest.mark.parametrize("key", [WORD, PAIR])
def test_compare_allows_the_listed_text_on_the_listed_note(upgraded, key):
    change = _write(upgraded, key, "Additional Info", NEW)

    assert _compare_allowing(upgraded, change, [key]) == []


@pytest.mark.parametrize(
    "key, field, value",
    [
        (WORD, "Translation", NEW),
        (WORD, "Additional Info", "a different text"),
        (OTHER, "Additional Info", NEW),
        (PAIR, "Translation", NEW),
        (PAIR, "Additional Info", "a different text"),
        (SECTION_PAIR, "Additional Info", NEW),
    ],
    ids=[
        "word-other-field",
        "word-different-text",
        "word-outside-list",
        "pair-other-field",
        "pair-different-text",
        "pair-outside-list",
    ],
)
def test_compare_rejects_an_unlisted_change(upgraded, key, field, value):
    change = _write(upgraded, key, field, value)

    assert _compare_allowing(upgraded, change, [WORD, PAIR])


def test_compare_without_allowed_rejects_an_additional_info_change(upgraded):
    change = _write(upgraded, WORD, "Additional Info", NEW)

    assert _compare_after(upgraded.path, change)


def _shipped_rows():
    with open(meaning_cards.CHANGES_PATH, encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle, delimiter="\t", quoting=csv.QUOTE_NONE))


def _built_additional_info():
    built = {}
    text = SHIPPED_WORD_LIST.read_text(encoding="utf-8")
    for row in immutable_words_plan.parse_word_list(text):
        values = dict(zip(immutable_words_plan.FIELD_NAMES, row.fields()))
        built[row.pos, row.russian] = values["Additional Info"]
    for pair in variant_pairs.load_pairs():
        values = dict(zip(variant_pairs.FIELD_NAMES, pair.fields(), strict=True))
        built[pair.deck_leaf, pair.headword] = values["Additional Info"]
    return built


def test_the_shipped_file_sits_with_the_vocabulary_data():
    assert Path(meaning_cards.CHANGES_PATH) == (
        PACKAGE_ROOT
        / "anki_tools"
        / "data"
        / "russian-vocabulary"
        / "approved-note-changes.tsv"
    )


def test_the_shipped_file_has_63_distinct_real_changes():
    header, *rows = _shipped_rows()

    assert tuple(header) == CHANGE_HEADER
    assert len(rows) == 63
    assert all(len(row) == 4 for row in rows)
    assert len({(row[0], row[1]) for row in rows}) == 63
    assert [row for row in rows if not row[2] or row[2] == row[3]] == []
    assert [row[2] for row in rows if row[1] == "для"] == ["always"]
    assert [row for row in rows if row[1] == "к / ко"]


def test_each_shipped_new_equals_the_value_built_from_the_sources():
    _, *rows = _shipped_rows()
    built = _built_additional_info()

    wrong = {
        (section, russian): (new, built.get((section, russian)))
        for section, russian, _, new in rows
        if built.get((section, russian)) != new
    }

    assert rows
    assert wrong == {}
