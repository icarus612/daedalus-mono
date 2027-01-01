"""Contract tests for anki_tools.immutable_words (Packet B, subphases 2.1-2.3;
``attach_media`` and the ``--audio-dir`` CLI flag added by lane l4).

Written blind to the implementation, from the plan and the lane l1 contract
(.artifacts/contracts/l1.md, "Packet B -- Anki plumbing") alone, plus the
lane l4 contract (.artifacts/contracts/l4.md, section 3, "New function
attach_media" and "CLI wiring in main()") for the media-attachment
additions -- never read anki_tools/immutable_words.py itself, only the
contract text describing it.

Every test that needs the source note type works against a SYNTHETIC source
collection built in this file (see `_build_synthetic_source_collection`
below), never the real `col-snapshot.anki2` snapshot of the user's actual
Anki collection. That snapshot is a 35 MB copy of the user's real 240-deck,
10,664-note collection and must never be committed, required to exist on
disk, or referenced by an absolute path for this suite to pass -- the class
of bug lane l6 already fixed for the source word-list document, fixed here
for the note-type snapshot (lane l7). The synthetic note type matches the
real source note type's *shape*: the same (trailing-space-typo'd) name,
the same six fields in order, two templates with a `part-of-speech` div
the clone must strip and an `audio` div driving `rewrite_audio_playback`,
and non-trivial CSS. Honesty note: these tests now prove the clone logic
behaves correctly against a note type of the right shape -- they no longer
prove it behaves correctly against the user's actual account data. That
was verified manually, once, against the live collection, outside this
suite.

Every collection built or opened in this file is a from-scratch temp file;
nothing here ever opens `~/.local/share/Anki2/` or any path outside
`tmp_path`. Fixture ".mp3" files used to test attach_media / --audio-dir
are tiny fabricated byte strings written into tmp_path -- never real
audio, never anything read from ~/Desktop/russian-audio/ except by the
three `skipif`-guarded real-media e2e tests further down (the one case
that genuinely cannot be expressed synthetically: proving Anki's own
media-usage scanner against real bytes is the entire point of those
three tests) -- and no network access anywhere in this file.

One further `skipif`-guarded exception:
`test_clone_note_type_every_id_and_class_has_css_rule_against_real_source`
opens a mtime-verified copy of the real collection (never mutated, never
required to exist) for the same reason the media tests do -- proving CSS
coverage against a synthetic fixture's deliberately minimal CSS would
prove nothing about the real note type this tool actually ships against.

Subphase 3.1 (builder-owned, out of this packet's scope) appends a full
build -> export -> import round-trip end-to-end test to this same file after
this packet goes green; nothing here should be removed or altered to
accommodate that later pass.
"""

import argparse
import copy
import hashlib
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest
from anki.collection import Collection

from anki_tools import (
    card_audio,
    case_pill,
    distinction,
    examples_field,
    immutable_words,
    meaning_block,
    mutable_words,
    mutable_words_plan,
    prompt_hint,
    variant_pairs,
    word_meanings,
    word_qualifier,
    word_stack,
)
from anki_tools.audio_naming import (
    audio_field_value,
    parse_audio_filenames,
    strip_qualifier,
    strip_stress,
)
from anki_tools.immutable_words import (
    NEW_NOTE_TYPE_ID,
    NEW_NOTE_TYPE_NAME,
    SOURCE_NOTETYPE_ID,
    _notetype_id_for_name,
    add_meaning_layout,
    assert_unmodified,
    attach_media,
    build_deck_tree,
    build_parser,
    clone_note_type,
    export_package,
    get_anki_collection_path,
    main,
    print_deck_table,
)
from anki_tools.immutable_words_plan import (
    DECK_ROOT,
    FIELD_NAMES,
    WordRow,
    all_subdeck_names,
    guid_for_row,
    subdeck_name,
)
from anki_tools.stressed_field import shown

# The real source note type's own name has a trailing-space typo (see
# immutable_words.py's SOURCE_NOTETYPE_ID comment, "look it up by id, never
# by name, to sidestep that entirely") -- the synthetic fixture copies that
# quirk so "renamed with no trailing space" actually proves something.
SOURCE_NOTE_TYPE_NAME = "Russian - Common Words (Ellis Version) "


def _find_russian(col, word, deck=None):
    scope = f'deck:"{deck}" ' if deck else ""
    return [
        note_id
        for note_id in col.find_notes(f'{scope}"Russian:nc:{word}"')
        if strip_stress(col.get_note(note_id)["Russian"]) == word
    ]


def _untinted(text: str) -> str:
    return re.sub(r'<span class="case-text [^"]*">(.*?)</span>', r"\1", text)


_SOURCE_FIELD_NAMES = [
    "Russian",
    "Translation",
    "Pronunciation",
    "Part of Speech",
    "Audio",
    "Additional Info",
]

_FIXTURE_CSS = """\
.card {
    font-family: arial;
    font-size: 20px;
    text-align: center;
    color: black;
    background-color: white;
}
.hidden {
    display: none !important;
}
#part-of-speech {
    font-style: italic;
    color: #666;
}
"""

# The real card templates build a deck-section header via
# `deckName.split(". ")[1]` (see immutable_words_plan.subdeck_name's
# docstring) -- reproduced here so the clone is proven to leave arbitrary
# unrelated script content alone, not just the two elements it transforms.
_DECK_HEADER_SCRIPT = """\
<script>
(function () {
  var deckName = "{{Deck}}";
  var header = deckName.split(". ")[1] || deckName;
  var el = document.getElementById("deck-header");
  if (el) { el.textContent = header; }
})();
</script>"""

_CARD1_QFMT = f"""<div id="deck-header"></div>
{_DECK_HEADER_SCRIPT}
<div id="part-of-speech">{{{{Part of Speech}}}}</div>
<div id="russian">{{{{Russian}}}}</div>"""

_CARD1_AFMT = """{{FrontSide}}

<hr id=answer>

<div id="back">
<div id="translation">{{Translation}}</div>
<div id="audio">{{Audio}}</div>
{{Pronunciation}}
<div id="additional-info">{{Additional Info}}</div>
<script>
addTitle("additional-info", "&#9432;");
</script>
</div>"""

_CARD2_QFMT = """<div id="audio">{{Audio}}</div>
<div id="translation">{{Translation}}</div>"""

_CARD2_AFMT = """{{FrontSide}}

<hr id=answer>

<div id="back">
<div id="part-of-speech">{{Part of Speech}}</div>
<div id="russian">{{Russian}}</div>
<div id="additional-info">{{Additional Info}}</div>
<script>
addTitle("additional-info", "&#9432;");
</script>
</div>"""


def _register_unicase_collation(conn):
    """Anki's schema declares a `unicase` collation on notetypes.name; the
    real backend registers a Unicode-aware one, but any case-insensitive
    comparator satisfies SQLite here since this raw connection only ever
    renumbers rows, never sorts or searches by name.
    """
    conn.create_collation(
        "unicase", lambda a, b: (a.lower() > b.lower()) - (a.lower() < b.lower())
    )


def _build_synthetic_source_collection(path):
    """Build a from-scratch Anki collection at `path` containing one note
    type of the same *shape* as the real source note type this tool clones
    from: the same (typo'd) name, the same six fields in order, two
    templates with a `part-of-speech` div (Card 1's question side and Card
    2's answer side -- the element the clone strips) and an `audio` div
    driving `rewrite_audio_playback` (the other two sides), and non-trivial
    CSS so the "CSS copied verbatim" assertion means something.

    `clone_note_type` looks the source note type up by a hardcoded numeric
    id (`SOURCE_NOTETYPE_ID`), never by name, so this also renumbers the
    freshly-created note type to that exact id via a direct SQLite write --
    safe only because this collection never holds any notes, so nothing
    else references the natural id it was born with.
    """
    col = Collection(path)
    try:
        note_type = col.models.new(SOURCE_NOTE_TYPE_NAME)
        for name in _SOURCE_FIELD_NAMES:
            note_type["flds"].append(col.models.new_field(name))

        card1 = col.models.new_template("Card 1")
        card1["qfmt"] = _CARD1_QFMT
        card1["afmt"] = _CARD1_AFMT
        note_type["tmpls"].append(card1)

        card2 = col.models.new_template("Card 2")
        card2["qfmt"] = _CARD2_QFMT
        card2["afmt"] = _CARD2_AFMT
        note_type["tmpls"].append(card2)

        note_type["css"] = _FIXTURE_CSS

        natural_id = col.models.add_dict(note_type).id
    finally:
        col.close()

    conn = sqlite3.connect(path)
    _register_unicase_collation(conn)
    try:
        conn.execute(
            "update notetypes set id = ? where id = ?",
            (SOURCE_NOTETYPE_ID, natural_id),
        )
        conn.execute(
            "update fields set ntid = ? where ntid = ?",
            (SOURCE_NOTETYPE_ID, natural_id),
        )
        conn.execute(
            "update templates set ntid = ? where ntid = ?",
            (SOURCE_NOTETYPE_ID, natural_id),
        )
        conn.commit()
    finally:
        conn.close()


# Shared marker vocabulary from Packet A's contract (rewrite_audio_playback):
# both packets' blind testers assert against this exact set so they stay
# consistent without reading each other's code.
AUDIO_MARKERS = (
    'id="audio-data"',
    "{{Audio}}",
    'class="hidden"',
    "<script",
    "Math.random",
    "autoplay",
    "<button",
)

# A deliberately small, synthetic word-list document -- just enough for
# parse_word_list to accept (all five named sections present, each with a
# header + separator + at least one data row). Not the real 231-row
# document, which subphase 3.1's e2e test owns. Base Adverbs is written
# four-column, the others three-column, so the fixture exercises both table
# shapes the parser has to accept.
_FIXTURE_SOURCE_DOC = """# Fixture Word List

## Part 1: Russian Invariable Word Lists

### Prepositions (Test)
desc

| Rank | Russian | English |
|---|---|---|
| 1 | в | in |

### Conjunctions (Test)
desc

| Rank | Russian | English |
|---|---|---|
| 1 | и | and |

### Particles (Test)
desc

| Rank | Russian | English |
|---|---|---|
| 1 | же | emphasis |

### Indeclinable Nouns (Test)
desc

| Rank | Russian | English |
|---|---|---|
| 1 | метро | metro |

### Base Adverbs (Test)
desc

| Rank | Russian | English | Info |
|---|---|---|---|
| 1 | где | where | Asking for a static location |
| 2 | там | there | — |
"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _template_sides(note_type):
    """All 4 qfmt/afmt template strings, in tmpls order."""
    sides = []
    for tmpl in note_type["tmpls"]:
        sides.append(tmpl["qfmt"])
        sides.append(tmpl["afmt"])
    return sides


def _fixture_rows():
    """7 WordRows across all 4 decks, uneven counts, including two rows
    (one Conjunctions, one Particles) sharing identical Russian text "да".
    """
    return [
        WordRow(pos="Prepositions", rank=1, russian="в", english="in"),
        WordRow(pos="Prepositions", rank=2, russian="на", english="on"),
        WordRow(pos="Prepositions", rank=3, russian="с", english="with"),
        WordRow(pos="Conjunctions", rank=1, russian="и", english="and"),
        WordRow(pos="Conjunctions", rank=2, russian="да", english="and, but"),
        WordRow(pos="Particles", rank=1, russian="да", english="yes"),
        WordRow(pos="Indeclinable Nouns", rank=1, russian="метро", english="metro"),
    ]


def _write_fixture_source(tmp_path, name="source.md"):
    path = os.path.join(str(tmp_path), name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(_FIXTURE_SOURCE_DOC)
    return path


def _write_fake_mp3(directory, name, content=b"fake mp3 data"):
    """A tiny fabricated ``.mp3`` -- never real audio, never network. Used
    to test attach_media / --audio-dir without touching
    ~/Desktop/russian-audio/ or any real recording.
    """
    path = os.path.join(str(directory), name)
    with open(path, "wb") as fh:
        fh.write(content)
    return path


def _audio_srcs(value):
    """Independent oracle for one Audio field's filenames -- its own regex
    over the <audio> elements, written here rather than importing
    audio_naming's parser, so this doesn't just restate the implementation
    under test.
    """
    return [m.group(1) for m in re.finditer(r'<audio src="([^"]+)"', value)]


def _referenced_filenames(build_col):
    """Independent oracle: every filename referenced by any note's Audio
    field.
    """
    names = set()
    for note_id in build_col.find_notes(""):
        note = build_col.get_note(note_id)
        for entry in _audio_srcs(note["Audio"]):
            entry = entry.strip()
            if entry:
                names.add(entry)
    return names


def _fixture_word_audio_filenames():
    """The predicted filenames for every word in _FIXTURE_SOURCE_DOC (one
    per section: Prepositions "в", Conjunctions "и", Particles "же",
    Indeclinable Nouns "метро"), keyed by word, four filenames each. Used
    by the --audio-dir CLI tests to build a fixture audio directory whose
    contents are known in advance.
    """
    from anki_tools.audio_naming import SLOTS, build_filename

    words = ["в", "и", "же", "метро"]
    return {word: [build_filename(word, slot) for slot in SLOTS] for word in words}


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def _synthetic_source_base(tmp_path_factory):
    """Build the synthetic source collection once per test session and hand
    back its path. Per-test isolation still comes entirely from copying
    this file in `collection_snapshot_copy` below, never from opening it
    directly -- the base file itself is never passed to `Collection(...)`.
    """
    base_dir = tmp_path_factory.mktemp("synthetic-source-base")
    base_path = os.path.join(str(base_dir), "synthetic-source.anki2")
    _build_synthetic_source_collection(base_path)
    return base_path


@pytest.fixture
def collection_snapshot_copy(tmp_path, _synthetic_source_base):
    """Copy the synthetic source collection into tmp_path BEFORE ever
    opening it. Every test needing the source note type opens this copy,
    never the shared session-scoped base file -- same isolation discipline
    the original real-snapshot design used.
    """
    copy_path = os.path.join(str(tmp_path), "snapshot-copy.anki2")
    shutil.copy2(_synthetic_source_base, copy_path)
    return copy_path


@pytest.fixture
def build_col(tmp_path):
    """A fresh synthetic build collection, closed in teardown."""
    col = Collection(os.path.join(str(tmp_path), "build.anki2"))
    try:
        yield col
    finally:
        col.close()


@pytest.fixture
def cloned(collection_snapshot_copy, build_col):
    """A real clone_note_type() result registered into build_col, plus the
    source note type's own css for byte-identical comparison. Shared by
    every test that just needs *a* cloned note type and doesn't care about
    timing the clone call itself (that's test_clone_note_type_leaves_
    source_unmodified_mtime_and_hash's job, which manages this by hand).
    """
    source_col = Collection(collection_snapshot_copy)
    try:
        source_css = source_col.models.get(SOURCE_NOTETYPE_ID)["css"]
        note_type = clone_note_type(source_col, build_col, NEW_NOTE_TYPE_NAME)
    finally:
        source_col.close()
    return note_type, source_css


# ---------------------------------------------------------------------------
# get_anki_collection_path
# ---------------------------------------------------------------------------


def test_get_anki_collection_path_posix(monkeypatch):
    monkeypatch.setattr(os, "name", "posix")
    path = get_anki_collection_path()
    assert path == os.path.expanduser("~/.local/share/Anki2/User 1/collection.anki2")


def test_get_anki_collection_path_windows(monkeypatch):
    monkeypatch.setattr(os, "name", "nt")
    path = get_anki_collection_path()
    assert path == os.path.expanduser(
        "~\\AppData\\Roaming\\Anki2\\User 1\\collection.anki2"
    )


def test_get_anki_collection_path_unsupported_os_raises_oserror(monkeypatch):
    monkeypatch.setattr(os, "name", "java")
    with pytest.raises(OSError):
        get_anki_collection_path()


# ---------------------------------------------------------------------------
# clone_note_type
# ---------------------------------------------------------------------------


def test_clone_note_type_leaves_source_unmodified_mtime_and_hash(
    collection_snapshot_copy, build_col
):
    copy_path = collection_snapshot_copy
    source_col = Collection(copy_path)

    mtime_before = os.path.getmtime(copy_path)
    hash_before = _sha256(copy_path)

    clone_note_type(source_col, build_col, NEW_NOTE_TYPE_NAME)
    source_col.close()

    mtime_after = os.path.getmtime(copy_path)
    hash_after = _sha256(copy_path)

    assert mtime_after == mtime_before
    assert hash_after == hash_before


def test_clone_note_type_renamed_with_no_trailing_space(cloned):
    note_type, _ = cloned
    assert note_type["name"] == NEW_NOTE_TYPE_NAME
    assert not note_type["name"].endswith(" ")


def test_clone_note_type_field_list_matches_field_names_in_order(cloned):
    note_type, _ = cloned
    field_names = [f["name"] for f in note_type["flds"]]
    assert field_names == list(FIELD_NAMES)
    assert field_names == [
        "Russian",
        "Russian Stressed",
        "Translation",
        "Pronunciation",
        "Part of Speech",
        "Audio",
        "Additional Info",
        "Examples",
        "Case",
        "Russian Distinction",
        "English Distinction",
        "Core Idea",
        "Uses",
        "Use Examples",
        "Watch Out",
    ]

    # One audio field, and no template may ever render an av tag -- that
    # would autoplay all four recordings back to back.
    for side in _template_sides(note_type):
        assert "[sound:" not in side


def test_clone_note_type_shows_the_stressed_headword(cloned):
    note_type, _ = cloned
    sides = list(_template_sides(note_type))
    assert any(shown("Russian") in side for side in sides)
    for side in sides:
        assert "{{Russian}}" not in side.replace(shown("Russian"), "")


def test_clone_note_type_css_extends_source_with_audio_button_css(cloned):
    note_type, source_css = cloned
    assert note_type["css"] == (
        source_css
        + "\n\n"
        + card_audio.AUDIO_BUTTON_CSS
        + "\n\n"
        + examples_field.EXAMPLES_CSS
        + "\n\n"
        + case_pill.CASE_PILL_CSS
        + "\n\n"
        + word_qualifier.QUALIFIER_CSS
        + "\n\n"
        + word_stack.WORD_STACK_CSS
        + "\n\n"
        + prompt_hint.PROMPT_HINT_CSS
        + "\n\n"
        + meaning_block.MEANING_CSS
    )


def _old_layout(col, note_type):
    """The note type as the live collection holds it, before the meaning layout."""
    old = col.models.get(note_type["id"])
    for field in list(old["flds"]):
        if field["name"] in word_meanings.FIELD_NAMES:
            col.models.remove_field(old, field)
    for template in old["tmpls"]:
        for side in ("qfmt", "afmt"):
            template[side] = meaning_block.remove_meaning_blocks(template[side])
    old["css"] = meaning_block.remove_meaning_css(old["css"])
    col.models.update_dict(old)
    return col.models.get(note_type["id"])


def _assert_meaning_layout(before, after):
    for old, new in zip(before["tmpls"], after["tmpls"], strict=True):
        if 'id="translation"' in old["qfmt"]:
            assert new["qfmt"] == meaning_block.add_english_front(old["qfmt"])
            assert new["afmt"] == meaning_block.add_english_back(
                old["afmt"], new["qfmt"]
            )
        else:
            assert new["qfmt"] == old["qfmt"]
            assert new["afmt"] == meaning_block.add_russian_back(old["afmt"])
        assert new["afmt"] != old["afmt"]
    assert after["css"] == meaning_block.add_meaning_css(before["css"])


def test_add_meaning_layout_appends_fields_and_blocks_without_saving(cloned, build_col):
    before = _old_layout(build_col, cloned[0])
    note_type = copy.deepcopy(before)

    add_meaning_layout(build_col, note_type)

    names = [field["name"] for field in note_type["flds"]]
    old_names = [field["name"] for field in before["flds"]]
    assert names == old_names + list(word_meanings.FIELD_NAMES)
    assert [field["ord"] for field in note_type["flds"]] == list(range(len(names)))
    assert [field["id"] for field in note_type["flds"][-4:]] == [None] * 4
    _assert_meaning_layout(before, note_type)
    assert build_col.models.get(before["id"]) == before


def test_add_meaning_layout_twice_changes_nothing(cloned, build_col):
    note_type = _old_layout(build_col, cloned[0])
    add_meaning_layout(build_col, note_type)
    once = copy.deepcopy(note_type)

    add_meaning_layout(build_col, note_type)

    assert note_type == once


def test_add_meaning_layout_leaves_a_cloned_note_type_as_it_is(cloned, build_col):
    note_type = copy.deepcopy(cloned[0])

    add_meaning_layout(build_col, note_type)

    assert note_type == cloned[0]


def test_add_meaning_layout_appends_only_the_missing_fields(cloned, build_col):
    note_type = _old_layout(build_col, cloned[0])
    existing = build_col.models.new_field("Uses")
    build_col.models.add_field(note_type, existing)
    count = len(note_type["flds"])

    add_meaning_layout(build_col, note_type)

    assert [field["name"] for field in note_type["flds"][count - 1 :]] == [
        "Uses",
        "Core Idea",
        "Use Examples",
        "Watch Out",
    ]


def test_add_meaning_layout_works_on_the_live_pair_note_type(build_col):
    note_type = build_col.models.new(variant_pairs.NOTE_TYPE_NAME)
    for name in variant_pairs.FIELD_NAMES[:-4]:
        note_type["flds"].append(build_col.models.new_field(name))
    for name in variant_pairs.TEMPLATE_NAMES:
        template = build_col.models.new_template(name)
        template["qfmt"], template["afmt"] = (
            meaning_block.remove_meaning_blocks(side)
            for side in variant_pairs.TEMPLATES[name]
        )
        note_type["tmpls"].append(template)
    note_type["css"] = meaning_block.remove_meaning_css(variant_pairs.PAIR_CSS)
    before = copy.deepcopy(note_type)

    add_meaning_layout(build_col, note_type)

    assert [f["name"] for f in note_type["flds"]] == list(variant_pairs.FIELD_NAMES)
    _assert_meaning_layout(before, note_type)
    for name, template in zip(
        variant_pairs.TEMPLATE_NAMES, note_type["tmpls"], strict=True
    ):
        assert (template["qfmt"], template["afmt"]) == variant_pairs.TEMPLATES[name]


def test_add_meaning_layout_raises_without_the_back_wrapper(cloned, build_col):
    note_type = _old_layout(build_col, cloned[0])
    for template in note_type["tmpls"]:
        template["afmt"] = template["afmt"].replace('id="back"', 'id="gone"')

    with pytest.raises(ValueError, match="back"):
        add_meaning_layout(build_col, note_type)


def test_clone_note_type_goes_through_add_meaning_layout(
    collection_snapshot_copy, build_col, monkeypatch
):
    seen = []

    def spy(col, note_type):
        seen.append(note_type["name"])
        add_meaning_layout(col, note_type)

    monkeypatch.setattr(immutable_words, "add_meaning_layout", spy)
    source_col = Collection(collection_snapshot_copy)
    try:
        clone_note_type(source_col, build_col, NEW_NOTE_TYPE_NAME)
    finally:
        source_col.close()

    assert seen == [NEW_NOTE_TYPE_NAME]


_AUDIO_BOOKKEEPING_SUFFIXES = ("-data", "-controls")


def _ids_and_classes(html):
    ids = set(re.findall(r'id="([^"]+)"', html))
    ids = {i for i in ids if not i.endswith(_AUDIO_BOOKKEEPING_SUFFIXES)}
    classes: set[str] = set()
    for value in re.findall(r'class="([^"]+)"', html):
        classes.update(value.split())
    for value in re.findall(r'\.className\s*=\s*"([^"]+)"', html):
        classes.update(value.split())
    for value in re.findall(r"\.classList\.add\(([^)]*)\)", html):
        classes.update(re.findall(r'"([^"]+)"', value))
    return ids | classes


def _css_selector_tokens(css):
    ids = re.findall(r"#([^\W\d][\w-]*)", css)
    classes = re.findall(r"\.([^\W\d][\w-]*)", css)
    return set(ids) | set(classes)


def test_clone_note_type_every_id_and_class_has_css_rule_against_real_source(tmp_path):
    """Real-collection proof (skipped if unavailable): the same defect class
    `test_mutable_words_plan.test_every_template_id_and_class_has_a_css_rule`
    guards against, here for the note type that ships from the REAL source
    (the synthetic `cloned` fixture's CSS is deliberately minimal and would
    prove nothing about real coverage).
    """
    real_path = get_anki_collection_path()
    if not os.path.isfile(real_path):
        pytest.skip("no real Anki collection on this machine")
    mtime_before = os.path.getmtime(real_path)
    copy_path = os.path.join(str(tmp_path), "real-source-snapshot.anki2")
    shutil.copy2(real_path, copy_path)

    build_col = Collection(os.path.join(str(tmp_path), "real-build.anki2"))
    try:
        source_col = Collection(copy_path)
        try:
            note_type = clone_note_type(source_col, build_col, NEW_NOTE_TYPE_NAME)
        finally:
            source_col.close()
    finally:
        build_col.close()

    assert os.path.getmtime(real_path) == mtime_before

    css_tokens = _css_selector_tokens(note_type["css"])
    for side in _template_sides(note_type):
        missing = _ids_and_classes(side) - css_tokens
        assert not missing, missing


def test_immutable_and_mutable_css_share_identical_base_rules(tmp_path):
    """Consistency proof against reality (skipped if unavailable): Mutable's
    final CSS must be exactly Immutable's final CSS plus `EXTRA_CSS` -- the
    only legitimate divergence is Mutable's own per-sheet detail-field
    selectors. Any other difference means the two families drifted.
    """
    real_path = get_anki_collection_path()
    if not os.path.isfile(real_path):
        pytest.skip("no real Anki collection on this machine")
    mtime_before = os.path.getmtime(real_path)
    copy_path = os.path.join(str(tmp_path), "real-source-snapshot.anki2")
    shutil.copy2(real_path, copy_path)

    immutable_build_col = Collection(os.path.join(str(tmp_path), "imm-build.anki2"))
    try:
        source_col = Collection(copy_path)
        try:
            immutable_note_type = clone_note_type(
                source_col, immutable_build_col, NEW_NOTE_TYPE_NAME
            )
        finally:
            source_col.close()
    finally:
        immutable_build_col.close()

    mutable_build_col = Collection(os.path.join(str(tmp_path), "mut-build.anki2"))
    try:
        source_col = Collection(copy_path)
        try:
            mutable_note_types = mutable_words.build_note_types(
                source_col, mutable_build_col
            )
        finally:
            source_col.close()
    finally:
        mutable_build_col.close()

    assert os.path.getmtime(real_path) == mtime_before

    expected_mutable_css = (
        meaning_block.remove_meaning_css(immutable_note_type["css"])
        + "\n\n"
        + mutable_words_plan.EXTRA_CSS
    )
    for sheet, note_type in mutable_note_types.items():
        assert _non_case_rules(note_type["css"]) == _non_case_rules(
            expected_mutable_css
        ), sheet


_CASE_SELECTOR = re.compile(r"#case|\.case-pills?\b|\.case-text")


def _non_case_rules(css):
    rules = re.findall(r"([^{}]+)\{([^{}]*)\}", css)
    return [
        (" ".join(sel.split()), " ".join(body.split()))
        for sel, body in rules
        if not _CASE_SELECTOR.search(sel)
    ]


@pytest.mark.parametrize(
    "left,right,equal",
    [
        ("a{x:1} #case{y:2}", "a{x:1}", True),
        ("a{x:1} .nightMode .case-pill{y:2}", "a{x:1} .case-text{z:3}", True),
        ("a{x:1}", "a{x:2}", False),
        ("a{x:1} .case-pills{y:2}", "a{x:1} b{y:2}", False),
    ],
)
def test_non_case_rules_comparison_ignores_only_case_rules(left, right, equal):
    assert (_non_case_rules(left) == _non_case_rules(right)) is equal


def test_clone_note_type_strips_part_of_speech_from_every_template_side(cloned):
    note_type, _ = cloned
    for side in _template_sides(note_type):
        assert "{{Part of Speech}}" not in side


def test_clone_note_type_audio_markers_present_across_templates(cloned):
    note_type, _ = cloned
    combined = "\n".join(_template_sides(note_type))
    for marker in AUDIO_MARKERS:
        assert marker in combined, f"missing audio marker: {marker!r}"


def test_clone_note_type_never_contains_sound_tag(cloned):
    note_type, _ = cloned
    combined = "\n".join(_template_sides(note_type))
    assert "[sound:" not in combined


def test_clone_note_type_preserves_russian_and_translation_fields(cloned):
    note_type, _ = cloned
    combined = "\n".join(_template_sides(note_type))
    assert "{{Russian}}" in combined
    assert "{{Translation}}" in combined


def test_clone_note_type_missing_source_notetype_raises_value_error(tmp_path):
    # A fresh, empty collection genuinely has no note type with this id --
    # it's a real timestamp-derived id from the source account, effectively
    # impossible to collide with a brand-new tmp_path collection's defaults.
    bogus_source_col = Collection(os.path.join(str(tmp_path), "bogus-source.anki2"))
    bogus_build_col = Collection(os.path.join(str(tmp_path), "bogus-build.anki2"))
    try:
        with pytest.raises(ValueError):
            clone_note_type(bogus_source_col, bogus_build_col, NEW_NOTE_TYPE_NAME)
    finally:
        bogus_source_col.close()
        bogus_build_col.close()


# ---------------------------------------------------------------------------
# assert_unmodified
# ---------------------------------------------------------------------------


def test_assert_unmodified_same_mtime_does_not_raise(tmp_path):
    target = os.path.join(str(tmp_path), "tracked.txt")
    with open(target, "w", encoding="utf-8") as fh:
        fh.write("hello")
    mtime_before = os.path.getmtime(target)

    assert_unmodified(target, mtime_before)  # must not raise


def test_assert_unmodified_changed_mtime_raises_assertion_error(tmp_path):
    target = os.path.join(str(tmp_path), "tracked.txt")
    with open(target, "w", encoding="utf-8") as fh:
        fh.write("hello")
    mtime_before = os.path.getmtime(target)

    new_time = mtime_before + 1000  # comfortably past any FS mtime resolution
    os.utime(target, (new_time, new_time))

    with pytest.raises(AssertionError):
        assert_unmodified(target, mtime_before)


# ---------------------------------------------------------------------------
# build_deck_tree
# ---------------------------------------------------------------------------


def test_build_deck_tree_counts_match_all_subdeck_names_order(cloned, build_col):
    note_type, _ = cloned
    rows = _fixture_rows()

    counts = build_deck_tree(build_col, rows, note_type)

    expected = {
        subdeck_name("Prepositions"): 3,
        subdeck_name("Conjunctions"): 2,
        subdeck_name("Particles"): 1,
        subdeck_name("Indeclinable Nouns"): 1,
        # No fixture row is an adverb -- present and zero, which is the
        # point: counts_by_deck reports every deck, not just populated ones.
        subdeck_name("Base Adverbs"): 0,
    }
    assert counts == expected
    assert list(counts.keys()) == all_subdeck_names()
    assert sum(counts.values()) == len(rows) == 7


def test_build_deck_tree_every_note_has_exactly_two_cards(cloned, build_col):
    note_type, _ = cloned
    rows = _fixture_rows()

    build_deck_tree(build_col, rows, note_type)

    assert build_col.card_count() == 2 * len(rows)
    for note_id in build_col.find_notes(""):
        assert len(build_col.get_note(note_id).cards()) == 2


def test_build_deck_tree_duplicate_russian_text_both_notes_exist_in_own_decks(
    cloned, build_col
):
    note_type, _ = cloned
    rows = _fixture_rows()

    build_deck_tree(build_col, rows, note_type)

    conjunctions_deck = subdeck_name("Conjunctions")
    particles_deck = subdeck_name("Particles")
    conjunctions_da = _find_russian(build_col, "да", conjunctions_deck)
    particles_da = _find_russian(build_col, "да", particles_deck)

    # Both notes exist, one per deck, and they are not the same note --
    # two intended notes, not a duplicate bug (a synthetic fixture; the
    # real document itself has only one "да" row now).
    assert len(conjunctions_da) == 1
    assert len(particles_da) == 1
    assert conjunctions_da[0] != particles_da[0]

    # l8.md section 2 acceptance: the two да notes must never collide onto
    # the same GUID (extended in place per the contract's instruction,
    # rather than duplicated as a separate test).
    conjunctions_da_note = build_col.get_note(conjunctions_da[0])
    particles_da_note = build_col.get_note(particles_da[0])
    assert conjunctions_da_note.guid != particles_da_note.guid


def test_build_deck_tree_audio_field_predicts_four_filenames(cloned, build_col):
    """Per the l3 contract (audio_naming.py / immutable_words_plan.py
    section 3b), the Audio field is no longer always empty: it holds the
    four predicted filenames for the note's own Russian field, derived via
    anki_tools.audio_naming's build_filename/SLOTS -- the same shared
    function the deck builder and the TTS tool both rely on to agree
    byte-for-byte before any audio file exists.
    """
    from anki_tools.audio_naming import SLOTS, build_filename

    note_type, _ = cloned
    rows = _fixture_rows()

    build_deck_tree(build_col, rows, note_type)

    note_ids = build_col.find_notes("")
    assert len(note_ids) == len(rows)
    for note_id in note_ids:
        note = build_col.get_note(note_id)
        russian = strip_stress(note["Russian"])
        expected_names = [build_filename(russian, slot) for slot in SLOTS]
        assert _audio_srcs(note["Audio"]) == expected_names
        assert note["Audio"] != ""


# ---------------------------------------------------------------------------
# Note GUIDs (lane l8 contract, section 2 "wire the GUID into note
# creation"): `.artifacts/contracts/l8.md`. Derived entirely from that
# contract's prose -- `anki_tools/immutable_words.py` itself is never read.
# ---------------------------------------------------------------------------


def test_build_deck_tree_every_note_guid_matches_its_row_guid(cloned, build_col):
    """l8.md section 2 acceptance: "After build_deck_tree, every note's
    .guid (read back via build_col.get_note(note_id).guid) equals row.guid
    for the row that produced it -- for every row, not a sample."
    """
    note_type, _ = cloned
    rows = _fixture_rows()

    build_deck_tree(build_col, rows, note_type)

    checked = 0
    for row in rows:
        deck_name = subdeck_name(row.pos)
        note_ids = _find_russian(build_col, row.russian, deck_name)
        assert len(note_ids) == 1, (
            f"expected exactly one note for pos={row.pos!r} "
            f"russian={row.russian!r}, got {len(note_ids)}"
        )
        note = build_col.get_note(note_ids[0])
        assert note.guid == row.guid
        # Independent restatement: the row's own .guid property is not the
        # only path checked here -- also verify directly against
        # guid_for_row(russian, pos), the function row.guid itself wraps.
        assert note.guid == guid_for_row(row.russian, row.pos)
        checked += 1

    assert checked == len(rows)  # every row, not a sample


def test_build_deck_tree_two_builds_from_same_rows_produce_identical_guid_set(
    collection_snapshot_copy, tmp_path
):
    """l8.md section 2 acceptance: "Calling build_deck_tree twice, in two
    separate scratch collections, from the same rows list, produces the
    identical set of GUIDs both times (order may differ; compare as
    sets)."
    """
    rows = _fixture_rows()

    first_col = Collection(os.path.join(str(tmp_path), "first-build.anki2"))
    second_col = Collection(os.path.join(str(tmp_path), "second-build.anki2"))
    try:
        source_col_1 = Collection(collection_snapshot_copy)
        try:
            note_type_1 = clone_note_type(source_col_1, first_col, NEW_NOTE_TYPE_NAME)
        finally:
            source_col_1.close()

        source_col_2 = Collection(collection_snapshot_copy)
        try:
            note_type_2 = clone_note_type(source_col_2, second_col, NEW_NOTE_TYPE_NAME)
        finally:
            source_col_2.close()

        build_deck_tree(first_col, rows, note_type_1)
        build_deck_tree(second_col, rows, note_type_2)

        first_guids = {first_col.get_note(nid).guid for nid in first_col.find_notes("")}
        second_guids = {
            second_col.get_note(nid).guid for nid in second_col.find_notes("")
        }

        assert first_guids  # sanity: not vacuously equal empty sets
        assert first_guids == second_guids
        assert len(first_guids) == len(rows)
    finally:
        first_col.close()
        second_col.close()


# ---------------------------------------------------------------------------
# attach_media (lane l4 contract, section 3 "New function attach_media")
# ---------------------------------------------------------------------------


def test_attach_media_zero_notes_returns_empty_lists_and_touches_nothing(
    build_col, tmp_path
):
    audio_dir = os.path.join(str(tmp_path), "audio")
    os.makedirs(audio_dir)

    found, missing = attach_media(build_col, audio_dir)

    assert found == []
    assert missing == []


def test_attach_media_found_missing_split_sorted_and_byte_identical_copy(
    cloned, build_col, tmp_path
):
    note_type, _ = cloned
    rows = _fixture_rows()
    build_deck_tree(build_col, rows, note_type)

    all_names = sorted(_referenced_filenames(build_col))
    assert all_names  # sanity: some filenames are actually referenced

    # Fixture bytes for roughly half of the referenced filenames; the rest
    # are deliberately absent from disk.
    half = len(all_names) // 2
    assert half > 0  # sanity: split is meaningful, not degenerate
    present_names = all_names[:half]
    absent_names = all_names[half:]

    audio_dir = os.path.join(str(tmp_path), "audio")
    os.makedirs(audio_dir)
    contents = {}
    for name in present_names:
        content = f"fake mp3 data for {name}".encode("utf-8")
        contents[name] = content
        _write_fake_mp3(audio_dir, name, content)

    found, missing = attach_media(build_col, audio_dir)

    assert found == sorted(present_names)
    assert missing == sorted(absent_names)
    assert found == present_names  # already sorted -- confirms sort, not luck
    assert missing == absent_names

    media_dir = build_col.media.dir()
    for name in found:
        media_path = os.path.join(media_dir, name)
        assert os.path.isfile(media_path)
        with open(media_path, "rb") as fh:
            assert fh.read() == contents[name]


def test_attach_media_duplicate_filename_across_two_notes_deduplicated(
    cloned, build_col, tmp_path
):
    """The da/da fixture rows (Conjunctions rank 2, Particles rank 1) share
    identical .russian text and therefore identical predicted filenames --
    attach_media must copy each shared filename once (present exactly once
    in `found`, not twice) and must not raise a duplicate-add error.
    """
    from anki_tools.audio_naming import SLOTS, build_filename

    note_type, _ = cloned
    rows = _fixture_rows()
    build_deck_tree(build_col, rows, note_type)

    da_names = [build_filename("да", slot) for slot in SLOTS]
    audio_dir = os.path.join(str(tmp_path), "audio")
    os.makedirs(audio_dir)
    for name in da_names:
        _write_fake_mp3(audio_dir, name)

    found, missing = attach_media(build_col, audio_dir)  # must not raise

    for name in da_names:
        assert found.count(name) == 1
        assert name not in missing
    assert len(found) == len(set(found))  # no duplicates anywhere in found
    assert found == da_names  # only the да filenames were provided on disk


def test_attach_media_missing_source_file_is_never_raised_as_an_error(
    cloned, build_col, tmp_path
):
    """deck-before-audio: a note whose recordings do not exist yet must
    still let attach_media complete cleanly -- missing files are reported,
    never raised.
    """
    note_type, _ = cloned
    build_deck_tree(build_col, _fixture_rows(), note_type)

    audio_dir = os.path.join(str(tmp_path), "empty-audio")
    os.makedirs(audio_dir)

    found, missing = attach_media(build_col, audio_dir)  # must not raise

    assert found == []
    assert missing == sorted(_referenced_filenames(build_col))
    assert missing != []


# ---------------------------------------------------------------------------
# export_package
# ---------------------------------------------------------------------------


def test_build_deck_tree_fills_meaning_fields_only_for_words_in_the_tables(
    cloned, build_col, monkeypatch
):
    meaning = word_meanings.Meaning("core", "<div>u</div>", "<div>e</div>", "watch")
    table = {("Particles", "да"): meaning}
    monkeypatch.setattr(word_meanings, "default_meanings", lambda: table)
    note_type, _ = cloned

    build_deck_tree(build_col, _fixture_rows(), note_type)

    by_guid = {}
    for note_id in build_col.find_notes(""):
        note = build_col.get_note(note_id)
        by_guid[note.guid] = [note[name] for name in word_meanings.FIELD_NAMES]
    for row in _fixture_rows():
        in_table = (row.pos, row.russian) in table
        assert by_guid[row.guid] == (meaning.fields() if in_table else [""] * 4)


def _build_small_tree(cloned_bundle, build_col):
    note_type, _ = cloned_bundle
    build_deck_tree(build_col, _fixture_rows()[:2], note_type)


def test_export_package_creates_nonempty_file(cloned, build_col, tmp_path):
    _build_small_tree(cloned, build_col)
    out_path = os.path.join(str(tmp_path), "out.apkg")

    export_package(build_col, DECK_ROOT, out_path, force=False)

    assert os.path.exists(out_path)
    assert os.path.getsize(out_path) > 0


def test_export_package_raises_file_exists_error_without_force(
    cloned, build_col, tmp_path
):
    _build_small_tree(cloned, build_col)
    out_path = os.path.join(str(tmp_path), "out.apkg")
    export_package(build_col, DECK_ROOT, out_path, force=False)

    with pytest.raises(FileExistsError):
        export_package(build_col, DECK_ROOT, out_path, force=False)


def test_export_package_force_true_overwrites_without_raising(
    cloned, build_col, tmp_path
):
    _build_small_tree(cloned, build_col)
    out_path = os.path.join(str(tmp_path), "out.apkg")
    export_package(build_col, DECK_ROOT, out_path, force=False)

    export_package(build_col, DECK_ROOT, out_path, force=True)  # must not raise

    assert os.path.exists(out_path)
    assert os.path.getsize(out_path) > 0


def test_export_package_unknown_root_deck_raises_value_error(build_col, tmp_path):
    out_path = os.path.join(str(tmp_path), "out.apkg")

    with pytest.raises(ValueError):
        export_package(build_col, "Nowhere::At::All", out_path, force=False)


# ---------------------------------------------------------------------------
# print_deck_table (CLI-only, contract requires no more than "doesn't crash")
# ---------------------------------------------------------------------------


def test_print_deck_table_does_not_crash(capsys):
    counts = {
        subdeck_name("Prepositions"): 3,
        subdeck_name("Conjunctions"): 2,
        subdeck_name("Particles"): 1,
        subdeck_name("Indeclinable Nouns"): 1,
    }

    print_deck_table(counts)  # must not raise

    captured = capsys.readouterr()
    assert captured.out != ""


# ---------------------------------------------------------------------------
# build_parser / CLI
# ---------------------------------------------------------------------------


def test_build_parser_returns_argument_parser():
    parser = build_parser()
    assert isinstance(parser, argparse.ArgumentParser)


def test_main_dry_run_writes_no_file_and_never_opens_a_collection(
    tmp_path, monkeypatch
):
    source_path = _write_fixture_source(tmp_path)
    fake_collection_path = os.path.join(str(tmp_path), "does-not-exist.anki2")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "immutable-words",
            "--source",
            source_path,
            "--dry-run",
            "--collection",
            fake_collection_path,
        ],
    )

    with pytest.raises(SystemExit) as exc_info:
        main()

    assert exc_info.value.code == 0
    # Dry-run must never open (and thereby create) a live collection.
    assert not os.path.exists(fake_collection_path)


def test_main_out_overwrite_refusal_end_to_end(
    tmp_path, monkeypatch, collection_snapshot_copy
):
    source_path = _write_fixture_source(tmp_path)
    out_path = os.path.join(str(tmp_path), "existing.apkg")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("pre-existing content")
    with open(out_path, "rb") as fh:
        before = fh.read()

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "immutable-words",
            "--source",
            source_path,
            "--out",
            out_path,
            "--collection",
            collection_snapshot_copy,
        ],
    )

    with pytest.raises(SystemExit) as exc_info:
        main()

    assert exc_info.value.code != 0
    with open(out_path, "rb") as fh:
        after = fh.read()
    assert after == before  # never overwritten without --force


def test_main_requires_out_unless_dry_run(tmp_path, monkeypatch):
    source_path = _write_fixture_source(tmp_path)
    fake_collection_path = os.path.join(str(tmp_path), "does-not-exist.anki2")

    # Neither --out nor --dry-run supplied.
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "immutable-words",
            "--source",
            source_path,
            "--collection",
            fake_collection_path,
        ],
    )

    with pytest.raises(SystemExit) as exc_info:
        main()

    assert exc_info.value.code != 0


# ---------------------------------------------------------------------------
# --audio-dir CLI wiring (lane l4 contract, section 3 "CLI wiring in main()")
# ---------------------------------------------------------------------------


def test_main_audio_dir_omitted_never_calls_attach_media(
    tmp_path, monkeypatch, collection_snapshot_copy, capsys
):
    """--audio-dir omitted: byte-for-byte identical to today -- no call to
    attach_media, export proceeds as before (contract l4.md section 3).
    """
    source_path = _write_fixture_source(tmp_path)
    out_path = os.path.join(str(tmp_path), "out.apkg")

    calls = []
    monkeypatch.setattr(
        "anki_tools.immutable_words.attach_media",
        lambda *a, **k: calls.append((a, k)) or ([], []),
    )

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "immutable-words",
            "--source",
            source_path,
            "--out",
            out_path,
            "--collection",
            collection_snapshot_copy,
        ],
    )

    with pytest.raises(SystemExit) as exc_info:
        main()

    assert exc_info.value.code == 0
    assert calls == []  # attach_media never invoked without --audio-dir
    assert os.path.exists(out_path)
    assert os.path.getsize(out_path) > 0

    captured = capsys.readouterr()
    assert "Attached" not in captured.out
    assert "WARNING" not in captured.out


def test_main_audio_dir_some_files_present_attaches_and_warns_on_rest(
    tmp_path, monkeypatch, collection_snapshot_copy, capsys
):
    source_path = _write_fixture_source(tmp_path)
    out_path = os.path.join(str(tmp_path), "with-audio.apkg")
    audio_dir = os.path.join(str(tmp_path), "audio")
    os.makedirs(audio_dir)

    word_filenames = _fixture_word_audio_filenames()
    present_names = word_filenames["в"] + word_filenames["и"]
    missing_names = word_filenames["же"] + word_filenames["метро"]
    for name in present_names:
        _write_fake_mp3(audio_dir, name)

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "immutable-words",
            "--source",
            source_path,
            "--out",
            out_path,
            "--collection",
            collection_snapshot_copy,
            "--audio-dir",
            audio_dir,
        ],
    )

    with pytest.raises(SystemExit) as exc_info:
        main()

    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    assert f"Attached {len(present_names)} media file(s)" in captured.out
    assert "WARNING" in captured.out
    for name in missing_names:
        assert name in captured.out
    for name in present_names:
        # Only the ones genuinely missing should appear in the warning.
        assert f"missing: {name}" not in captured.out

    assert os.path.exists(out_path)
    assert os.path.getsize(out_path) > 0


def test_main_audio_dir_no_matching_files_completes_and_warns_all(
    tmp_path, monkeypatch, collection_snapshot_copy, capsys
):
    """--audio-dir pointing at a directory with none of the referenced
    filenames: main() must still complete (never raise), report zero
    attached, and warn on every referenced filename.
    """
    source_path = _write_fixture_source(tmp_path)
    out_path = os.path.join(str(tmp_path), "out.apkg")
    audio_dir = os.path.join(str(tmp_path), "empty-audio")
    os.makedirs(audio_dir)
    _write_fake_mp3(audio_dir, "unrelated-file.mp3")  # present, never referenced

    word_filenames = _fixture_word_audio_filenames()
    all_names = [name for names in word_filenames.values() for name in names]

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "immutable-words",
            "--source",
            source_path,
            "--out",
            out_path,
            "--collection",
            collection_snapshot_copy,
            "--audio-dir",
            audio_dir,
        ],
    )

    with pytest.raises(SystemExit) as exc_info:
        main()

    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    assert "Attached 0 media file(s)" in captured.out
    assert "WARNING" in captured.out
    for name in all_names:
        assert name in captured.out
    assert os.path.exists(out_path)
    assert os.path.getsize(out_path) > 0


def test_main_audio_dir_export_measurably_larger_than_without(
    tmp_path, monkeypatch, collection_snapshot_copy
):
    source_path = _write_fixture_source(tmp_path)

    out_without = os.path.join(str(tmp_path), "without-audio.apkg")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "immutable-words",
            "--source",
            source_path,
            "--out",
            out_without,
            "--collection",
            collection_snapshot_copy,
        ],
    )
    with pytest.raises(SystemExit) as exc_info:
        main()
    assert exc_info.value.code == 0

    audio_dir = os.path.join(str(tmp_path), "audio-full")
    os.makedirs(audio_dir)
    word_filenames = _fixture_word_audio_filenames()
    all_names = [name for names in word_filenames.values() for name in names]
    for name in all_names:
        # Sizeable, distinct-enough content per file so a naive "same
        # bytes reused" bug would still measurably grow the export.
        _write_fake_mp3(audio_dir, name, content=os.urandom(2048))

    out_with = os.path.join(str(tmp_path), "with-audio.apkg")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "immutable-words",
            "--source",
            source_path,
            "--out",
            out_with,
            "--collection",
            collection_snapshot_copy,
            "--audio-dir",
            audio_dir,
        ],
    )
    with pytest.raises(SystemExit) as exc_info:
        main()
    assert exc_info.value.code == 0

    assert os.path.getsize(out_with) > os.path.getsize(out_without)


# ---------------------------------------------------------------------------
# Subphase 3.1 -- builder-authored e2e round trip (NOT part of Packet B; the
# builder writes this directly, after Packet B went green, per the lane
# contract's "3.1 is the load-bearing evidence" requirement). Full flow:
# parse the REAL source document -> clone_note_type against a copy of the
# REAL snapshot -> build_deck_tree all 152 rows -> export_package -> import
# the resulting .apkg into a brand-new collection that never existed before
# -> assert against the IMPORTED collection's own decks/notes/models, never
# against this test's own in-memory rows/build_col state.
#
# Lane 3's transform turns 151 raw rows into 152 final rows (43/35/43/42).
# ---------------------------------------------------------------------------

SOURCE_DOC_PATH = Path(__file__).resolve().parent / "data" / "source-word-list.md"


def test_e2e_real_document_round_trip_import_asserts_on_imported_result(
    tmp_path, collection_snapshot_copy
):
    """The plan's load-bearing acceptance evidence.

    Builds the real 152-row .apkg from the real source document and a copy
    of the real note-type snapshot, imports it into a fresh empty
    collection, and asserts entirely against what THAT import produced.

    Also covers lane 3's central "deck-before-audio" claim end-to-end: no
    audio bytes are ever written or read anywhere in this test -- every
    note's Audio field is a comma-separated list of PREDICTED filenames for
    files that do not exist on this machine, and the export/import round
    trip must still succeed and preserve those four names byte-for-byte,
    matching `elevenlabs_tts.build_filename`'s own predictions for the same
    (word, slot) pairs -- proving the deck builder and the TTS tool agree
    on names before either of them ever touches a real audio file.
    """
    from anki_tools.audio_naming import SLOTS, build_filename
    from anki_tools.immutable_words_plan import counts_by_deck, parse_word_list

    with open(SOURCE_DOC_PATH, encoding="utf-8") as fh:
        source_text = fh.read()
    rows = parse_word_list(source_text)
    assert len(rows) == 388
    expected_counts = counts_by_deck(rows)
    assert expected_counts == {
        subdeck_name("Prepositions"): 50,
        subdeck_name("Conjunctions"): 35,
        subdeck_name("Particles"): 55,
        subdeck_name("Indeclinable Nouns"): 32,
        subdeck_name("Base Adverbs"): 216,
    }

    snapshot_mtime_before = os.path.getmtime(collection_snapshot_copy)
    snapshot_hash_before = _sha256(collection_snapshot_copy)

    build_col = Collection(os.path.join(str(tmp_path), "build.anki2"))
    source_col = Collection(collection_snapshot_copy)
    try:
        note_type = clone_note_type(source_col, build_col, NEW_NOTE_TYPE_NAME)
    finally:
        source_col.close()

    # The clone read must never touch the source file.
    assert os.path.getmtime(collection_snapshot_copy) == snapshot_mtime_before
    assert _sha256(collection_snapshot_copy) == snapshot_hash_before

    built_counts = build_deck_tree(build_col, rows, note_type)
    assert built_counts == expected_counts

    # Every note's Audio field is already populated by build_deck_tree
    # itself now -- no manual override needed (unlike this test's
    # pre-lane-3 shape, when Audio was always empty). Spot-check a handful
    # directly against build_col before export, including the load-bearing
    # multi-form case: the filename must derive from the SOURCE text
    # "то... то...", never from a spoken form (lane 3's central hazard).
    russian_to_audio = {}
    for note_id in build_col.find_notes(""):
        note = build_col.get_note(note_id)
        russian_to_audio[strip_stress(note["Russian"])] = note["Audio"]

    for russian in ("то... то...", "словно", "будто", "да"):
        assert russian in russian_to_audio, f"missing note for {russian!r}"
        expected_names = [build_filename(russian, slot) for slot in SLOTS]
        assert _audio_srcs(russian_to_audio[russian]) == expected_names

    out_path = os.path.join(str(tmp_path), "immutable-words.apkg")
    export_package(build_col, DECK_ROOT, out_path)
    build_col.close()
    assert os.path.exists(out_path)
    assert os.path.getsize(out_path) > 0

    # A collection at a path that has never existed before -- the strongest
    # available proof this is a real import, not a re-read of build_col.
    fresh_path = os.path.join(str(tmp_path), "fresh-import-target.anki2")
    assert not os.path.exists(fresh_path)
    fresh_col = Collection(fresh_path)
    try:
        from anki.import_export_pb2 import (
            ImportAnkiPackageOptions,
            ImportAnkiPackageRequest,
        )

        fresh_col.import_anki_package(
            ImportAnkiPackageRequest(
                package_path=out_path,
                options=ImportAnkiPackageOptions(
                    merge_notetypes=True,
                    with_scheduling=False,
                    with_deck_configs=False,
                ),
            )
        )

        # Deck tree, on the IMPORTED collection.
        for name in all_subdeck_names():
            deck_id = fresh_col.decks.id(name, create=False)
            assert deck_id is not None, f"deck missing after import: {name}"
            leaf = name.rsplit("::", 1)[-1]
            assert ". " in leaf  # the load-bearing <letter>. prefix

        # Per-deck note/card counts, all measured against the imported
        # collection's own cards -- never against built_counts or rows.
        total_notes = 0
        total_cards = 0
        for name in all_subdeck_names():
            card_ids = fresh_col.find_cards(f'deck:"{name}"')
            note_ids = {fresh_col.get_card(cid).nid for cid in card_ids}
            assert len(card_ids) == expected_counts[name] * 2, name
            assert len(note_ids) == expected_counts[name], name
            total_notes += len(note_ids)
            total_cards += len(card_ids)
        assert total_notes == 388
        assert total_cards == 776

        # ONE note type across all five decks, with its two card templates
        # -- never one per part of speech. Asserted on the IMPORTED
        # collection, so it covers what the package actually installs, not
        # merely what the builder intended.
        #
        # This is a hard requirement, not an incidental property: a stable
        # single note type is what makes a rebuilt package re-importable in
        # place (see `_notetype_id_for_name`), so fragmenting it per section
        # would quietly reintroduce the duplicate-deck defect this module
        # exists to prevent.
        note_type_ids = set()
        for name in all_subdeck_names():
            for cid in fresh_col.find_cards(f'deck:"{name}"'):
                note_type_ids.add(fresh_col.get_card(cid).note().mid)
        assert len(note_type_ids) == 1, (
            f"expected every card in the tree on ONE note type, found "
            f"{len(note_type_ids)}"
        )
        only_note_type = fresh_col.models.get(note_type_ids.pop())
        assert only_note_type["name"] == NEW_NOTE_TYPE_NAME
        assert len(only_note_type["tmpls"]) == 2
        assert [f["name"] for f in only_note_type["flds"]] == list(FIELD_NAMES)

        # The three dual-class words: two notes each, same bare headword in
        # `Russian`, different subdeck, told apart by `Russian Distinction`
        # -- and both notes on that same single note type.
        for word, classes in (
            ("как", {"conjunction", "adverb"}),
            ("когда", {"conjunction", "adverb"}),
            ("пока", {"conjunction", "adverb", "particle"}),
        ):
            note_ids = _find_russian(fresh_col, word)
            assert len(note_ids) == len(classes), (
                f"{word}: expected {sorted(classes)}, found {len(note_ids)}"
            )
            assert {
                strip_stress(fresh_col.get_note(nid)["Russian"]) for nid in note_ids
            } == {word}
            assert {
                fresh_col.get_note(nid)["Russian Distinction"] for nid in note_ids
            } == classes
            assert {fresh_col.get_note(nid).mid for nid in note_ids} == {
                only_note_type["id"]
            }

        # Note type present, Part of Speech rendered nowhere.
        imported_note_type = fresh_col.models.by_name(NEW_NOTE_TYPE_NAME)
        assert imported_note_type is not None
        for side in _template_sides(imported_note_type):
            assert "{{Part of Speech}}" not in side

        # Spot-checked note, verbatim against the real document.
        last_indeclinable = [r for r in rows if r.pos == "Indeclinable Nouns"][-1]
        spot_note_ids = _find_russian(
            fresh_col, last_indeclinable.russian, subdeck_name("Indeclinable Nouns")
        )
        assert spot_note_ids
        spot_note = fresh_col.get_note(spot_note_ids[0])
        assert strip_stress(spot_note["Russian"]) == last_indeclinable.russian
        assert spot_note["Translation"] == last_indeclinable.english

        # Spot-checked against the fresh import, not `rows`/`build_col`.
        particles_deck = subdeck_name("Particles")
        budto_note_ids = _find_russian(fresh_col, "будто", particles_deck)
        assert len(budto_note_ids) == 1
        budto_note = fresh_col.get_note(budto_note_ids[0])
        assert budto_note["Translation"] == "as if / as though"
        assert budto_note["English Distinction"] == "often implies doubt"

        # Audio field: the central "deck-before-audio" claim, on the
        # IMPORTED collection -- every one of the 152 notes carries its
        # four predicted filenames, byte-for-byte identical to what
        # build_col had before export (`russian_to_audio`), and to what
        # `elevenlabs_tts.build_filename` predicts for the same (word,
        # slot) pairs. No audio file referenced here exists anywhere on
        # this machine -- the deck exports/imports cleanly on field-level
        # filename references alone.
        all_note_ids = fresh_col.find_notes(f'note:"{NEW_NOTE_TYPE_NAME}"')
        assert len(all_note_ids) == 388
        mismatches = []
        for note_id in all_note_ids:
            note = fresh_col.get_note(note_id)
            audio_value = note["Audio"]
            russian = strip_stress(note["Russian"])

            # Every field yields exactly 4 filenames -- the same elements
            # the card template's own JS reads -- proving the template will
            # see four real sources, not one blob or an empty string.
            entries = [e for e in _audio_srcs(audio_value) if e.strip()]
            if len(entries) != 4:
                mismatches.append((russian, "entry-count", entries))
                continue
            for entry in entries:
                if not entry.endswith(".mp3") or entry != entry.strip():
                    mismatches.append((russian, "malformed-entry", entry))

            if audio_value != russian_to_audio[russian]:
                mismatches.append(
                    (
                        russian,
                        "round-trip-mismatch",
                        audio_value,
                        russian_to_audio[russian],
                    )
                )

        assert not mismatches, f"Audio field problems after import: {mismatches}"
    finally:
        fresh_col.close()


# ---------------------------------------------------------------------------
# Lane l8 -- builder-authored e2e: deterministic note GUIDs, verified against
# the ACTUAL live defect (l8 dispatch): the user rebuilt the package from an
# updated source document and re-imported it, expecting the 152 notes to be
# updated in place. Instead Anki added 152 NEW notes (10,664 -> 10,817),
# duplicating the entire deck -- because every note got a fresh random GUID
# on every build, so Anki's GUID-based import matching never found an
# existing note to update.
#
# NOT blind, NOT a contract test: written by the builder against the
# DISPATCH'S acceptance criteria (never the l8 packet contract), after the
# l8 packet (guid_for_row, WordRow.guid, build_deck_tree's note.guid wiring)
# went green above. Works against the REAL 152-row source document, not a
# small synthetic fixture -- the l8 packet's own tests already prove the
# GUID logic correct in isolation; this proves the defect the user actually
# hit is gone, end to end.
# ---------------------------------------------------------------------------


def _build_real_package_with_guids(rows, collection_snapshot_copy, tmp_path, out_name):
    """Clone the (synthetic-shape) source note type, build the full deck
    tree for `rows`, export to `tmp_path/out_name`.

    Returns `(out_path, guids)`, where `guids` maps each row's own
    `(pos, russian)` identity to the GUID `build_deck_tree` actually gave
    its note -- looked up via a deck+field query against `build_col`
    itself (never by assuming `find_notes("")` iteration order lines up
    with `rows` order), so a caller can compare GUIDs across two
    independent builds without re-opening either exported `.apkg`.
    """
    build_col = Collection(os.path.join(str(tmp_path), f"build-{out_name}.anki2"))
    source_col = Collection(collection_snapshot_copy)
    try:
        note_type = clone_note_type(source_col, build_col, NEW_NOTE_TYPE_NAME)
    finally:
        source_col.close()

    build_deck_tree(build_col, rows, note_type)

    guids = {}
    for row in rows:
        note_ids = _find_russian(build_col, strip_qualifier(row.russian), row.deck)
        assert len(note_ids) == 1, (
            f"expected exactly one note for pos={row.pos!r} "
            f"russian={row.russian!r}, got {len(note_ids)}"
        )
        guids[(row.pos, row.russian)] = build_col.get_note(note_ids[0]).guid

    out_path = os.path.join(str(tmp_path), out_name)
    export_package(build_col, DECK_ROOT, out_path)
    build_col.close()
    return out_path, guids


def test_e2e_guid_determinism_real_document_full_set(
    tmp_path, collection_snapshot_copy
):
    """Dispatch verification bar, item 1: "build the package twice from the
    same source; every note's GUID is identical between builds. Assert on
    the full set, not a sample." Also covers item 3 (no collision) at real
    scale: every note's GUID is unique across the full 152-row set.
    """
    from anki_tools.immutable_words_plan import parse_word_list

    with open(SOURCE_DOC_PATH, encoding="utf-8") as fh:
        rows = parse_word_list(fh.read())
    assert len(rows) == 388

    _, guids_first = _build_real_package_with_guids(
        rows, collection_snapshot_copy, tmp_path, "determinism-a.apkg"
    )
    _, guids_second = _build_real_package_with_guids(
        rows, collection_snapshot_copy, tmp_path, "determinism-b.apkg"
    )

    # Full set, not a sample: same 152 (pos, russian) keys both times.
    assert len(guids_first) == 388
    assert set(guids_first) == set(guids_second)

    mismatches = [key for key in guids_first if guids_first[key] != guids_second[key]]
    assert mismatches == [], (
        f"{len(mismatches)} of 152 notes got a DIFFERENT guid on the "
        f"second build (should be impossible -- guid_for_row is a pure "
        f"function of (russian, pos)): {mismatches[:5]}"
    )

    # Item 3: no GUID collisions anywhere across the real, full 152-row set.
    assert len(set(guids_first.values())) == len(guids_first)


def test_e2e_rebuild_after_translation_edit_reimports_in_place_not_duplicated(
    tmp_path, collection_snapshot_copy
):
    """Dispatch verification bar, item 2 -- THE load-bearing evidence for
    this lane, reproducing then proving fixed the exact live defect:

        fresh empty collection -> import package -> assert 152 notes
        change a Translation in the source, rebuild
        import the *rebuilt* package into that *same* collection
        assert still 152 notes (not 304), and the changed Translation is
        now updated on the existing note

    The edited row is a real Prepositions row ("на"); the new Translation
    is DERIVED from whatever that row's `.english` currently holds (never a
    hardcoded full literal) by appending a marker that itself contains a
    literal `<br>` tag -- matching the style of the live source document's
    own `<br>`-tag edits (dispatch: "its preposition glosses now contain
    `<br>` tags; they must survive the round trip verbatim") -- so this test
    also proves that HTML content in a Translation edit survives the whole
    build -> export -> import -> update round trip byte-for-byte. Deriving
    the new value from the row's own current content, rather than pasting a
    literal expected string, means this test cannot be defeated by the
    source document being revised out from under it: appending a non-empty
    marker guarantees `new_translation != original_translation` by
    construction, whatever the document currently says.
    """
    from anki.import_export_pb2 import (
        ImportAnkiPackageOptions,
        ImportAnkiPackageRequest,
    )

    from anki_tools.immutable_words_plan import parse_word_list

    with open(SOURCE_DOC_PATH, encoding="utf-8") as fh:
        rows_v1 = parse_word_list(fh.read())
    assert len(rows_v1) == 388

    edited_index = next(
        i
        for i, row in enumerate(rows_v1)
        if row.pos == "Prepositions" and row.russian == "на"
    )
    original_translation = rows_v1[edited_index].english
    marker = (
        "<br>(l8 e2e rebuild-edit marker -- proves the round trip, not a real gloss)"
    )
    new_translation = original_translation + marker
    # Guaranteed by construction (a strict superstring), not by assuming the
    # source document doesn't already say this -- see this test's docstring.
    assert new_translation != original_translation
    assert "<br>" in new_translation

    rows_v2 = list(rows_v1)
    old_row = rows_v2[edited_index]
    rows_v2[edited_index] = WordRow(
        pos=old_row.pos,
        rank=old_row.rank,
        russian=old_row.russian,
        english=new_translation,
    )
    # Same identity (pos, russian) -> same GUID -- the whole point.
    assert rows_v2[edited_index].guid == old_row.guid

    out1, _ = _build_real_package_with_guids(
        rows_v1, collection_snapshot_copy, tmp_path, "rebuild-v1.apkg"
    )
    # A real rebuild is never literally instantaneous. Anki's own import
    # default (`ImportAnkiPackageOptions.update_notes` left unset here,
    # exactly as every other import in this file already does) is
    # IMPORT_ANKI_PACKAGE_UPDATE_CONDITION_IF_NEWER: a matched note's
    # fields only refresh when the incoming note is NEWER than the one
    # already present. Anki's own note timestamps are second-resolution,
    # so this sleep reproduces a genuine later rebuild rather than an
    # artificial one -- exactly what the user's live "I later rebuilt..."
    # sequence was.
    time.sleep(1.1)
    out2, _ = _build_real_package_with_guids(
        rows_v2, collection_snapshot_copy, tmp_path, "rebuild-v2.apkg"
    )

    fresh_path = os.path.join(str(tmp_path), "fresh-reimport-target.anki2")
    assert not os.path.exists(fresh_path)
    fresh_col = Collection(fresh_path)
    try:
        import_options = ImportAnkiPackageOptions(
            merge_notetypes=True,
            with_scheduling=False,
            with_deck_configs=False,
        )

        fresh_col.import_anki_package(
            ImportAnkiPackageRequest(package_path=out1, options=import_options)
        )
        assert fresh_col.note_count() == 388

        # The exact live scenario: import the REBUILT package into the
        # SAME collection.
        fresh_col.import_anki_package(
            ImportAnkiPackageRequest(package_path=out2, options=import_options)
        )

        # The defect this lane fixes: must still be 152, never 304.
        assert fresh_col.note_count() == 388, (
            f"expected 152 notes after re-importing the rebuilt package, "
            f"got {fresh_col.note_count()} -- this is exactly the live "
            f"defect (10,664 -> 10,817) reproduced at this lane's own "
            f"152-note scale"
        )

        edited_row = rows_v2[edited_index]
        note_ids = _find_russian(fresh_col, edited_row.russian, edited_row.deck)
        assert len(note_ids) == 1, (
            "the edited row must still resolve to exactly ONE note after "
            "the rebuild+reimport -- more than one means it duplicated "
            "instead of updating in place"
        )
        updated_note = fresh_col.get_note(note_ids[0])
        assert _untinted(updated_note["Translation"]) == new_translation, (
            f"the existing note's Translation was not updated by the "
            f"reimport: expected {new_translation!r}, got "
            f"{updated_note['Translation']!r}"
        )
        assert "<br>" in updated_note["Translation"]

        # Every OTHER note (unchanged rows) must be untouched and still
        # present -- the fix must not disturb notes it had no reason to.
        assert fresh_col.note_count() == len(rows_v2) == 388
    finally:
        fresh_col.close()


# ---------------------------------------------------------------------------
# Lane l4 -- builder-authored e2e: real media attachment, Anki's own
# media-usage scan, and a real fresh-collection import with real bytes.
#
# NOT blind, NOT a contract test: written by the builder against the PLAN'S
# acceptance criteria (the-ask.md / the l4 dispatch), after the l4 packet
# (the Audio field's references, attach_media, --audio-dir) went green above.
# Verifies the
# actual defect this lane fixes -- that Anki's media-usage scan (export
# bundling, import, Tools -> Check Media) sees the shipped audio as USED, not
# merely present on disk -- by calling Anki's own `col.media.check()` API,
# never by reasoning about what the scanner "should" do.
#
# Uses the real .mp3s at ~/Desktop/russian-audio/ (never regenerated, no
# ElevenLabs calls anywhere in this file) and a tmp_path COPY of the real
# snapshot collection, exactly like the rest of this file. Every collection
# opened here is either that copy or a from-scratch temp collection --
# ~/.local/share/Anki2/User 1/collection.anki2 is never opened.
# Recordings live in the media dir too, not just REAL_AUDIO_DIR; keyed by filename.
# ---------------------------------------------------------------------------

REAL_AUDIO_DIR = os.path.expanduser("~/Desktop/russian-audio")


def _real_audio_source_dirs():
    from anki_tools.audio_naming import get_anki_media_dir

    return (REAL_AUDIO_DIR, get_anki_media_dir())


def _required_real_audio_filenames():
    """One `<slug>_<slot>.mp3` per (row, slot) in the real source document --
    the same prediction `immutable_words_plan.WordRow.fields` makes.
    """
    from anki_tools.audio_naming import SLOTS, build_filename
    from anki_tools.immutable_words_plan import parse_word_list

    with open(SOURCE_DOC_PATH, encoding="utf-8") as fh:
        rows = parse_word_list(fh.read())
    return {build_filename(row.russian, slot) for row in rows for slot in SLOTS}


def _missing_real_audio_filenames(required):
    present = set()
    for source_dir in _real_audio_source_dirs():
        if os.path.isdir(source_dir):
            present |= set(os.listdir(source_dir))
    return required - present


def _attach_real_media(build_col):
    """Resolve every required filename by identity across both source dirs,
    review dir first, falling back to the Anki media dir -- never a count,
    never a scan of one directory alone. A name is genuinely missing only
    when absent from both.
    """
    found_by_dir, missing_by_dir = [], []
    for source_dir in _real_audio_source_dirs():
        f, m = attach_media(build_col, source_dir)
        found_by_dir.append(set(f))
        missing_by_dir.append(set(m))
    found = sorted(set.union(*found_by_dir))
    missing = sorted(set.intersection(*missing_by_dir))
    return found, missing


_REQUIRED_REAL_AUDIO_FILENAMES = _required_real_audio_filenames()
_MISSING_REAL_AUDIO_FILENAMES = _missing_real_audio_filenames(
    _REQUIRED_REAL_AUDIO_FILENAMES
)

_real_audio_missing_reason = (
    f"{len(_MISSING_REAL_AUDIO_FILENAMES)} of {len(_REQUIRED_REAL_AUDIO_FILENAMES)} "
    f"required real audio files are missing under {_real_audio_source_dirs()!r} "
    f"(e.g. {', '.join(sorted(_MISSING_REAL_AUDIO_FILENAMES)[:10])}) -- this "
    "test verifies the actual shipped audio, not a fixture, so it skips "
    "rather than false-failing until every required file exists"
)


def _real_audio_dir_ready():
    return not _MISSING_REAL_AUDIO_FILENAMES


@pytest.mark.skipif(not _real_audio_dir_ready(), reason=_real_audio_missing_reason)
def test_e2e_real_media_is_marked_used_not_merely_present(
    tmp_path, collection_snapshot_copy
):
    """The lane's central claim, proven with Anki's own scanner.

    Builds the real 231-note deck, attaches the real media via
    `attach_media`, and calls `build_col.media.check()` -- the exact API
    Tools -> Check Media uses -- BEFORE ever exporting. Asserts zero unused
    and zero missing.

    Includes a POSITIVE CONTROL (verify-dont-assume: a bare "0 unused" is
    not evidence on its own -- prove the check could have failed): with
    every `Audio` field rewritten to a bare comma-joined filename list --
    exactly the pre-collapse shape, the same names, the same files on the
    same disk -- the SAME `check()` call reports every one of them unused.
    That is what makes an `<audio>` element load-bearing rather than
    decorative, demonstrated instead of argued.
    """
    from anki_tools.immutable_words_plan import parse_word_list

    with open(SOURCE_DOC_PATH, encoding="utf-8") as fh:
        rows = parse_word_list(fh.read())
    assert len(rows) == 388

    build_col = Collection(os.path.join(str(tmp_path), "build.anki2"))
    source_col = Collection(collection_snapshot_copy)
    try:
        note_type = clone_note_type(source_col, build_col, NEW_NOTE_TYPE_NAME)
    finally:
        source_col.close()

    build_deck_tree(build_col, rows, note_type)

    found, missing = _attach_real_media(build_col)
    assert missing == [], f"real audio files not found on disk: {missing}"
    assert set(found) == _REQUIRED_REAL_AUDIO_FILENAMES

    check = build_col.media.check()
    assert list(check.missing) == []
    assert list(check.unused) == [], (
        "Check Media would report these as unused -- i.e. deletable -- "
        f"despite being real, referenced audio: {list(check.unused)[:10]}"
    )

    # Positive control: downgrade every Audio field to a bare filename list
    # and prove the SAME scan now flags the SAME files.
    for note_id in build_col.find_notes(""):
        note = build_col.get_note(note_id)
        note["Audio"] = ",".join(parse_audio_filenames(note["Audio"]))
        build_col.update_note(note)

    control_check = build_col.media.check()
    assert len(control_check.unused) == len(_REQUIRED_REAL_AUDIO_FILENAMES), (
        "control failed: a bare filename list should reproduce the original "
        "defect (every real file reported unused) -- if it doesn't, "
        "this test's '0 unused' result above is not proof of anything"
    )

    build_col.close()


@pytest.mark.skipif(not _real_audio_dir_ready(), reason=_real_audio_missing_reason)
def test_e2e_real_media_export_is_full_size_not_empty_manifest(
    tmp_path, collection_snapshot_copy
):
    """The exported `.apkg` actually carries every required file's bytes.

    Asserts real size (~8+ MB, not the ~76 KB / 9-byte-manifest shape of the
    original defect) AND inspects the zip directly (never trusting size
    alone) for one media entry per distinct required file, distinct from the
    package's own `meta`/`media`/`collection.anki2*` bookkeeping entries.
    """
    import zipfile

    from anki_tools.immutable_words_plan import parse_word_list

    with open(SOURCE_DOC_PATH, encoding="utf-8") as fh:
        rows = parse_word_list(fh.read())

    build_col = Collection(os.path.join(str(tmp_path), "build.anki2"))
    source_col = Collection(collection_snapshot_copy)
    try:
        note_type = clone_note_type(source_col, build_col, NEW_NOTE_TYPE_NAME)
    finally:
        source_col.close()

    build_deck_tree(build_col, rows, note_type)
    found, missing = _attach_real_media(build_col)
    assert missing == []

    out_path = os.path.join(str(tmp_path), "immutable-words-with-media.apkg")
    export_package(build_col, DECK_ROOT, out_path)
    build_col.close()

    size = os.path.getsize(out_path)
    assert size > 8 * 1024 * 1024, (
        f"expected a real media payload (~8+ MB), got {size} bytes -- this "
        "is the exact 76 KB/empty-manifest shape of the original defect"
    )

    with zipfile.ZipFile(out_path) as zf:
        names = set(zf.namelist())
    bookkeeping = {"meta", "media", "collection.anki2", "collection.anki21b"}
    media_entries = names - bookkeeping
    assert len(media_entries) == len(_REQUIRED_REAL_AUDIO_FILENAMES), (
        f"expected {len(_REQUIRED_REAL_AUDIO_FILENAMES)} media entries in the "
        f"package, got {len(media_entries)}"
    )


@pytest.mark.skipif(not _real_audio_dir_ready(), reason=_real_audio_missing_reason)
def test_e2e_real_media_fresh_import_delivers_every_file_zero_missing(
    tmp_path, collection_snapshot_copy
):
    """The strongest evidence available: import the real package into a
    collection that never existed before, and assert entirely against what
    THAT import produced -- 350 notes, 700 cards, and every media file actually
    present in the new collection's OWN media directory, and every filename
    in every note's `Audio` field resolving on disk (zero
    referenced-but-missing). Also re-runs `media.check()` on the imported
    collection itself, and confirms no template renders an av tag while
    `{{Audio}}` still renders on at least one.
    """
    from anki.import_export_pb2 import (
        ImportAnkiPackageOptions,
        ImportAnkiPackageRequest,
    )

    from anki_tools.audio_naming import parse_audio_filenames
    from anki_tools.immutable_words_plan import parse_word_list

    with open(SOURCE_DOC_PATH, encoding="utf-8") as fh:
        rows = parse_word_list(fh.read())

    build_col = Collection(os.path.join(str(tmp_path), "build.anki2"))
    source_col = Collection(collection_snapshot_copy)
    try:
        note_type = clone_note_type(source_col, build_col, NEW_NOTE_TYPE_NAME)
    finally:
        source_col.close()

    build_deck_tree(build_col, rows, note_type)
    found, missing = _attach_real_media(build_col)
    assert missing == []
    assert set(found) == _REQUIRED_REAL_AUDIO_FILENAMES

    out_path = os.path.join(str(tmp_path), "immutable-words.apkg")
    export_package(build_col, DECK_ROOT, out_path)
    build_col.close()

    fresh_path = os.path.join(str(tmp_path), "fresh-import-target.anki2")
    assert not os.path.exists(fresh_path)
    fresh_col = Collection(fresh_path)
    try:
        fresh_col.import_anki_package(
            ImportAnkiPackageRequest(
                package_path=out_path,
                options=ImportAnkiPackageOptions(
                    merge_notetypes=True,
                    with_scheduling=False,
                    with_deck_configs=False,
                ),
            )
        )

        total_notes = 0
        total_cards = 0
        for name in all_subdeck_names():
            card_ids = fresh_col.find_cards(f'deck:"{name}"')
            note_ids = {fresh_col.get_card(cid).nid for cid in card_ids}
            total_notes += len(note_ids)
            total_cards += len(card_ids)
        assert total_notes == 388
        assert total_cards == 776

        media_files_on_disk = set(os.listdir(fresh_col.media.dir()))
        assert len(media_files_on_disk) == len(_REQUIRED_REAL_AUDIO_FILENAMES)

        all_note_ids = fresh_col.find_notes(f'note:"{NEW_NOTE_TYPE_NAME}"')
        assert len(all_note_ids) == 388
        missing_refs = []
        for note_id in all_note_ids:
            note = fresh_col.get_note(note_id)
            names = parse_audio_filenames(note["Audio"])
            assert len(names) == 4, (note["Russian"], names)
            for name in names:
                if name not in media_files_on_disk:
                    missing_refs.append((note["Russian"], name))
        assert missing_refs == [], (
            f"referenced-but-missing after import: {missing_refs[:10]} "
            f"(+{max(0, len(missing_refs) - 10)} more)"
        )

        fresh_check = fresh_col.media.check()
        assert list(fresh_check.missing) == []
        assert list(fresh_check.unused) == []

        imported_note_type = fresh_col.models.by_name(NEW_NOTE_TYPE_NAME)
        sides = _template_sides(imported_note_type)
        assert not any("[sound:" in side for side in sides), (
            "a template emits an av tag -- this would autoplay all "
            "four recordings back to back, the exact bug the Audio/"
            "random-JS split exists to avoid"
        )
        assert any("{{Audio}}" in side for side in sides)
    finally:
        fresh_col.close()


def test_no_template_side_emits_an_av_tag(cloned):
    """Narrow, fast, fixture-only regression guard for the same invariant
    the real-import e2e test above proves at full scale: fails immediately
    if anyone later "helpfully" puts a [sound:...] tag in a template or in
    the Audio field's own shape.
    """
    note_type, _ = cloned
    sides = _template_sides(note_type)
    assert not any("[sound:" in side for side in sides)
    assert any("{{Audio}}" in side for side in sides)


def test_random_pick_js_and_empty_audio_render_cleanly(cloned, build_col):
    """`rewrite_audio_playback`'s JS still drives the `Audio` field, and a
    note with an empty `Audio` field still renders without error on every
    card side -- the defensive fallback documented in
    `rewrite_audio_playback` must still hold.
    """
    note_type, _ = cloned
    deck_id = build_col.decks.id("Lane l4 render check", create=True)

    with_audio = build_col.new_note(note_type)
    with_audio["Russian"] = "около"
    with_audio["Translation"] = "near"
    with_audio["Audio"] = audio_field_value(
        f"около_{slot}.mp3" for slot in ("f1", "f2", "m1", "m2")
    )
    build_col.add_note(with_audio, deck_id)

    empty_audio = build_col.new_note(note_type)
    empty_audio["Russian"] = "тест"
    empty_audio["Translation"] = "test"
    # Audio left at its default empty string.
    build_col.add_note(empty_audio, deck_id)

    saw_audio_data_span = False
    for note in (with_audio, empty_audio):
        for card in note.cards():
            output = card.render_output()  # must not raise
            question = output.question_text
            assert "[sound:" not in question
            if 'id="audio-data"' in question:
                saw_audio_data_span = True
                assert "Math.random" in question
                assert "<script" in question

    # At least one of the two notes' rendered sides actually exercised the
    # audio div (some sides legitimately don't render Audio at all -- see
    # rewrite_audio_playback's docstring).
    assert saw_audio_data_span


# ===========================================================================
# Lane l9 packet -- stable note-type identity
#
# Contract: .artifacts/contracts/l9.md, "Acceptance for
# `_notetype_id_for_name`" and "Acceptance for `clone_note_type`" sections.
# Written blind to anki_tools/immutable_words.py from that contract text
# alone -- never read the implementation, per this tester's own identity.
# New tests only; nothing above this section is touched.
# ===========================================================================


# ---------------------------------------------------------------------------
# _notetype_id_for_name / NEW_NOTE_TYPE_ID
# ---------------------------------------------------------------------------


def test_notetype_id_for_name_hand_computed_literal():
    # Hand-computed regression literal straight from the contract, the same
    # way l8.md gave `_base91(1) == "b"`.
    assert (
        _notetype_id_for_name("Russian - Immutable Words (Ellis Version)")
        == 3897610691970966744
    )


# Package root (one level above this `tests/` directory), inserted onto the
# subprocess's `sys.path` explicitly below -- mirrors test_immutable_words_
# plan.py's own `_PACKAGE_ROOT` / `_guid_for_row_in_subprocess` pattern
# (a freshly spawned subprocess gets no `conftest.py`-provided import path
# for free, so it needs the same fix repeated here).
_PACKAGE_ROOT = Path(__file__).resolve().parents[1]


def _notetype_id_for_name_in_subprocess(name, pythonhashseed):
    """Call `_notetype_id_for_name(name)` in a brand-new Python process with
    a given `PYTHONHASHSEED`, returning its printed result as an int.

    Mirrors test_immutable_words_plan.py's `_guid_for_row_in_subprocess`
    exactly (l9.md: "the same subprocess-based test shape lane 8 used for
    `guid_for_row`"): a sha256-derived value must not vary across fresh
    interpreters or PYTHONHASHSEED, exactly the property a `hash()`-based
    implementation would fail.
    """
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = pythonhashseed
    code = (
        "import sys\n"
        f"sys.path.insert(0, {str(_PACKAGE_ROOT)!r})\n"
        "from anki_tools.immutable_words import _notetype_id_for_name\n"
        f"print(_notetype_id_for_name({name!r}))\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return int(completed.stdout.strip())


def test_notetype_id_for_name_deterministic_across_fresh_subprocesses():
    first = _notetype_id_for_name_in_subprocess(NEW_NOTE_TYPE_NAME, "0")
    second = _notetype_id_for_name_in_subprocess(NEW_NOTE_TYPE_NAME, "0")
    assert first == second


def test_notetype_id_for_name_not_sensitive_to_pythonhashseed():
    seed_0 = _notetype_id_for_name_in_subprocess(NEW_NOTE_TYPE_NAME, "0")
    seed_1 = _notetype_id_for_name_in_subprocess(NEW_NOTE_TYPE_NAME, "1")
    assert seed_0 == seed_1


@pytest.mark.parametrize(
    "name",
    [
        "",
        "a",
        "Russian - Immutable Words (Ellis Version)",
        "Russian - Immutable Words (Ellis Version)+",
        "совершенно другое имя",
        "x" * 500,
    ],
)
def test_notetype_id_for_name_always_within_62_bit_unsigned_range(name):
    result = _notetype_id_for_name(name)
    assert 0 <= result < 2**62


def test_new_note_type_id_matches_helper_output_for_new_note_type_name():
    assert NEW_NOTE_TYPE_ID == _notetype_id_for_name(NEW_NOTE_TYPE_NAME)


# ---------------------------------------------------------------------------
# clone_note_type -- pinned id / appended field ids / mod persistence
# ---------------------------------------------------------------------------


def test_clone_note_type_two_fresh_builds_pin_identical_id_and_fields(
    _synthetic_source_base, tmp_path
):
    """Two independent `clone_note_type` calls, each against its own
    from-scratch `build_col` cloned from its own `tmp_path` copy of the
    source snapshot (mirroring two separate real builds), must:

    - both return a note type whose `id` is exactly `NEW_NOTE_TYPE_ID`
      (l9.md acceptance bullet 1);
    - produce byte-identical `flds` lists, with the appended fields
      carrying `id: None` both times and the six cloned fields' ids
      unchanged from the source's own actual persisted values (bullet 2);
    - produce `tmpls` id lists equal to the SOURCE note type's own actual
      ids -- read directly from the snapshot, never hardcoded (bullet 3);
    - leave both source snapshot copies byte- and mtime-unchanged (l9.md's
      "Everything 2.1's original acceptance already required is still
      true", the "source collection's mtime is unchanged" clause).

    This test also doubles as the observable proof that persistence no
    longer routes through `build_col.models.add_dict` (bullet 5 / the
    contract's explicit note that `add_dict` must not appear in the diff):
    `add_dict`/`add_notetype_legacy` PANICS when handed a non-zero id (per
    the contract's documented probe), so this call succeeding at all --
    twice, both times landing on the exact pinned `NEW_NOTE_TYPE_ID` --
    would be impossible if the implementation still persisted through
    `add_dict`. There is no way to assert the absence of a call directly,
    so this success is the intended stand-in.
    """
    copy_a = os.path.join(str(tmp_path), "l9-snapshot-a.anki2")
    copy_b = os.path.join(str(tmp_path), "l9-snapshot-b.anki2")
    shutil.copy2(_synthetic_source_base, copy_a)
    shutil.copy2(_synthetic_source_base, copy_b)

    mtime_a_before = os.path.getmtime(copy_a)
    mtime_b_before = os.path.getmtime(copy_b)
    hash_a_before = _sha256(copy_a)
    hash_b_before = _sha256(copy_b)

    # Read the source note type's own actual field/template ids directly --
    # never assumed/hardcoded, per the contract's explicit instruction.
    source_read = Collection(copy_a)
    try:
        source_note_type = source_read.models.get(SOURCE_NOTETYPE_ID)
        source_field_ids = [f["id"] for f in source_note_type["flds"]]
        source_tmpl_ids = [t["id"] for t in source_note_type["tmpls"]]
    finally:
        source_read.close()

    build_col_a = Collection(os.path.join(str(tmp_path), "l9-build-a.anki2"))
    build_col_b = Collection(os.path.join(str(tmp_path), "l9-build-b.anki2"))
    try:
        source_col_a = Collection(copy_a)
        try:
            note_type_a = clone_note_type(source_col_a, build_col_a, NEW_NOTE_TYPE_NAME)
        finally:
            source_col_a.close()

        source_col_b = Collection(copy_b)
        try:
            note_type_b = clone_note_type(source_col_b, build_col_b, NEW_NOTE_TYPE_NAME)
        finally:
            source_col_b.close()

        # -- id pinning --
        assert note_type_a["id"] == NEW_NOTE_TYPE_ID
        assert note_type_b["id"] == NEW_NOTE_TYPE_ID

        # -- flds: byte-identical between the two builds --
        assert note_type_a["flds"] == note_type_b["flds"]

        for note_type in (note_type_a, note_type_b):
            assert len(note_type["flds"]) == 15
            meaning_flds = note_type["flds"][11:]
            assert [f["name"] for f in meaning_flds] == list(word_meanings.FIELD_NAMES)
            assert [f["id"] for f in meaning_flds] == [None] * 4
            stressed_fld = note_type["flds"][1]
            assert stressed_fld["name"] == "Russian Stressed"
            assert stressed_fld["id"] is None
            examples_fld = note_type["flds"][7]
            assert examples_fld["name"] == "Examples"
            assert examples_fld["id"] is None
            case_fld = note_type["flds"][8]
            assert case_fld["name"] == "Case"
            assert case_fld["id"] is None
            russian_distinction_fld = note_type["flds"][9]
            assert russian_distinction_fld["name"] == "Russian Distinction"
            assert russian_distinction_fld["id"] is None
            english_distinction_fld = note_type["flds"][10]
            assert english_distinction_fld["name"] == "English Distinction"
            assert english_distinction_fld["id"] is None

            cloned_fields = note_type["flds"][:1] + note_type["flds"][2:7]
            assert [f["id"] for f in cloned_fields] == source_field_ids

            # -- tmpls: match the source's own actual ids, both builds --
            assert [t["id"] for t in note_type["tmpls"]] == source_tmpl_ids
    finally:
        build_col_a.close()
        build_col_b.close()

    # -- source snapshots untouched by either clone --
    assert os.path.getmtime(copy_a) == mtime_a_before
    assert os.path.getmtime(copy_b) == mtime_b_before
    assert _sha256(copy_a) == hash_a_before
    assert _sha256(copy_b) == hash_b_before


def test_clone_note_type_mod_close_to_now_and_strictly_increases_on_rebuild(
    _synthetic_source_base, tmp_path
):
    """`mod` on the returned dict is a real, current Unix timestamp, and a
    second `clone_note_type` call made a real elapsed second later produces
    a strictly greater `mod` than the first (l9.md acceptance bullet 4;
    `time.sleep(1.1)` matches lane l8's own e2e test's justification for the
    same sleep).
    """
    copy_a = os.path.join(str(tmp_path), "l9-mod-snapshot-a.anki2")
    copy_b = os.path.join(str(tmp_path), "l9-mod-snapshot-b.anki2")
    shutil.copy2(_synthetic_source_base, copy_a)
    shutil.copy2(_synthetic_source_base, copy_b)

    build_col_a = Collection(os.path.join(str(tmp_path), "l9-mod-build-a.anki2"))
    build_col_b = Collection(os.path.join(str(tmp_path), "l9-mod-build-b.anki2"))
    try:
        source_col_a = Collection(copy_a)
        try:
            before_call = time.time()
            note_type_a = clone_note_type(source_col_a, build_col_a, NEW_NOTE_TYPE_NAME)
        finally:
            source_col_a.close()

        assert abs(note_type_a["mod"] - before_call) < 10

        time.sleep(1.1)

        source_col_b = Collection(copy_b)
        try:
            note_type_b = clone_note_type(source_col_b, build_col_b, NEW_NOTE_TYPE_NAME)
        finally:
            source_col_b.close()

        assert note_type_b["mod"] > note_type_a["mod"]
    finally:
        build_col_a.close()
        build_col_b.close()


def test_clone_note_type_deck_header_script_survives_alongside_id_change(cloned):
    """Regression guard specific to this packet: the id/mod persistence
    rewrite must not disturb arbitrary unrelated template content -- the
    `#deck-header` script block copied verbatim from the source's Card 1
    question side (l9.md: "Keep every existing statement in the docstring
    accurate ... this changes what happens to the returned dict's id/mod,
    not the note type's shape"). CSS-extension, Part-of-Speech-stripped,
    and Russian/Translation/audio-marker survival are already covered by
    the existing `cloned`-fixture tests above; this adds the one piece of
    2.1's original acceptance set they don't already exercise.
    """
    note_type, _ = cloned
    sides = _template_sides(note_type)
    assert any(_DECK_HEADER_SCRIPT in side for side in sides)


# ===========================================================================
# Lane l9 e2e tail (builder-owned, not a packet contract test)
#
# NOT blind, NOT written from a contract: written directly against the
# PLAN'S real acceptance bar -- the live scenario reported minutes before
# this lane started (see .artifacts/contracts/l9.md's defect analysis) --
# after the l9 packet (deterministic notetype id, appended field ids
# pinned to None, mod bumped on every build) went green above.
#
# Deliberately uses `ImportAnkiPackageOptions()` -- Anki's DEFAULT, i.e.
# `merge_notetypes` left unset/False -- everywhere, never
# `merge_notetypes=True` (which lane l8's own rebuild e2e test used). That
# flag reroutes a note-type-id mismatch through rslib's
# `resolve_notetype_conflicts`, which auto-merges conflicting note types by
# GUID and would silently mask exactly the defect this lane fixes. The
# live bug the user hit was under the DEFAULT, so the regression test for
# it must reproduce that default, not a more forgiving option set.
# ===========================================================================


def _edit_source_template_marker(collection_path):
    """Simulate a future template fix (lane l5-shaped, or R-4's documented
    "user edits the source note type's styling before a rebuild") landing
    in the source collection, by prepending a distinctive inert-element
    marker to Card 1's front-side template and persisting it. Returns the
    marker so callers can assert on it verbatim. Mutating `collection_path`
    here is deliberate -- it is always a disposable per-test `tmp_path`
    copy (`collection_snapshot_copy`), never the real snapshot -- and is
    exactly the mechanism this test needs: a subsequent `clone_note_type`
    call reads the source note type fresh and must pick up this edit with
    a newer `mod`.
    """
    marker = '<span data-l9-e2e="template-update"></span>'
    col = Collection(collection_path)
    try:
        source_note_type = col.models.get(SOURCE_NOTETYPE_ID)
        source_note_type["tmpls"][0]["qfmt"] = (
            marker + source_note_type["tmpls"][0]["qfmt"]
        )
        col.models.update_dict(source_note_type)
    finally:
        col.close()
    return marker


def test_e2e_live_rebuild_translation_and_template_edit_update_in_place_default_opts(
    tmp_path, collection_snapshot_copy
):
    """The exact live scenario this lane exists to fix, reproduced end to
    end: build the real package, import it fresh, then edit BOTH a
    Translation and the source note type's template, rebuild, and
    re-import into the SAME collection using Anki's DEFAULT import
    options. Before this lane's fix, this reproduced the live defect
    exactly: a `<name>+`-suffixed duplicate note type with 0 notes, and
    152 notes frozen on the old note type with neither their content nor
    their template ever updated (see .artifacts/contracts/l9.md's root
    cause analysis, read directly from rslib's importer).

    Every expected value is derived from the parsed source document or
    from the row/translation being edited -- never pasted as a literal
    from source-word-list.md, which is revised often (the exact mistake a
    prior round of this run's own work made and had to fix).
    """
    from anki.import_export_pb2 import (
        ImportAnkiPackageOptions,
        ImportAnkiPackageRequest,
    )

    from anki_tools.immutable_words_plan import parse_word_list

    with open(SOURCE_DOC_PATH, encoding="utf-8") as fh:
        rows_v1 = parse_word_list(fh.read())
    assert len(rows_v1) == 388

    out1, _ = _build_real_package_with_guids(
        rows_v1, collection_snapshot_copy, tmp_path, "l9-e2e-v1.apkg"
    )

    fresh_path = os.path.join(str(tmp_path), "l9-e2e-fresh.anki2")
    assert not os.path.exists(fresh_path)
    fresh_col = Collection(fresh_path)
    try:
        default_options = ImportAnkiPackageOptions()

        def _immutable_words_notetype_names():
            return [
                n.name
                for n in fresh_col.models.all_names_and_ids()
                if NEW_NOTE_TYPE_NAME in n.name
            ]

        fresh_col.import_anki_package(
            ImportAnkiPackageRequest(package_path=out1, options=default_options)
        )
        assert fresh_col.note_count() == 388

        names_after_import1 = _immutable_words_notetype_names()
        assert names_after_import1 == [NEW_NOTE_TYPE_NAME], (
            f"expected exactly one note type named {NEW_NOTE_TYPE_NAME!r} "
            f"after the first import, got {names_after_import1!r}"
        )
        notetype_after_import1 = fresh_col.models.by_name(NEW_NOTE_TYPE_NAME)
        assert notetype_after_import1["id"] == NEW_NOTE_TYPE_ID

        # A real rebuild is never instantaneous; Anki's own "IfNewer"
        # update condition (the default) needs the incoming note type's
        # mod to be strictly newer than what's already imported -- same
        # justification lane l8's own rebuild e2e test gives for this
        # identical sleep.
        time.sleep(1.1)

        template_marker = _edit_source_template_marker(collection_snapshot_copy)

        edited_index = 0
        old_row = rows_v1[edited_index]
        translation_marker = "<br>(l9 e2e translation-update marker)"
        new_translation = old_row.english + translation_marker
        assert new_translation != old_row.english
        rows_v2 = list(rows_v1)
        rows_v2[edited_index] = WordRow(
            pos=old_row.pos,
            rank=old_row.rank,
            russian=old_row.russian,
            english=new_translation,
        )
        # Same identity (pos, russian) -> same GUID -- the whole point.
        assert rows_v2[edited_index].guid == old_row.guid

        out2, _ = _build_real_package_with_guids(
            rows_v2, collection_snapshot_copy, tmp_path, "l9-e2e-v2.apkg"
        )

        # The exact live scenario: import the REBUILT package into the
        # SAME collection, still with the DEFAULT (non-merge) options.
        fresh_col.import_anki_package(
            ImportAnkiPackageRequest(package_path=out2, options=default_options)
        )

        # Close and reopen: `import_anki_package` mutates the collection at
        # the backend level, and this test already populated `fresh_col`'s
        # own python-side notetype cache (via the `notetype_after_import1`
        # lookup above) before that mutation -- reopening is what a real
        # user restarting Anki would see anyway, and it is what makes the
        # assertions below reflect genuinely persisted state rather than a
        # stale in-process cache.
        fresh_col.close()
        fresh_col = Collection(fresh_path)

        # The defect this lane fixes: still 152, never 304, and still
        # exactly ONE note type -- no `+`-suffixed duplicate.
        assert fresh_col.note_count() == 388, (
            f"expected 152 notes after re-importing the rebuilt package "
            f"under DEFAULT import options, got {fresh_col.note_count()} "
            f"-- a jump to 304 means notes duplicated instead of updating"
        )
        names_after_import2 = _immutable_words_notetype_names()
        assert names_after_import2 == [NEW_NOTE_TYPE_NAME], (
            f"expected still exactly one note type named "
            f"{NEW_NOTE_TYPE_NAME!r} with no '+'-suffixed duplicate after "
            f"the rebuild+reimport, got {names_after_import2!r} -- this is "
            f"precisely the live defect (a stray "
            f"'{NEW_NOTE_TYPE_NAME}+' with 0 notes, 152 stuck on the old "
            f"note type) this lane exists to fix"
        )

        notetype_after_import2 = fresh_col.models.by_name(NEW_NOTE_TYPE_NAME)
        assert notetype_after_import2["id"] == NEW_NOTE_TYPE_ID
        assert notetype_after_import2["id"] == notetype_after_import1["id"]

        # Template updated in place on the EXISTING note type.
        updated_sides = _template_sides(notetype_after_import2)
        assert any(template_marker in side for side in updated_sides), (
            "the template change did not propagate onto the existing "
            "note type -- this is the second half of the live defect: "
            "even where notes match by GUID, a note-type identity "
            "mismatch silently drops template updates too"
        )

        # Content updated on the EXISTING note, not a new one.
        edited_row = rows_v2[edited_index]
        note_ids = _find_russian(fresh_col, edited_row.russian, edited_row.deck)
        assert len(note_ids) == 1, (
            "the edited row must still resolve to exactly ONE note after "
            "the rebuild+reimport -- more than one means it duplicated "
            "instead of updating in place"
        )
        updated_note = fresh_col.get_note(note_ids[0])
        assert _untinted(updated_note["Translation"]) == new_translation
        assert "<br>" in updated_note["Translation"]

        # Every other note (unchanged rows) must be untouched and present.
        assert fresh_col.note_count() == len(rows_v2) == 388
    finally:
        fresh_col.close()


def test_e2e_two_builds_no_source_change_notetype_id_and_fields_byte_identical(
    tmp_path, collection_snapshot_copy
):
    """Verification bar item 4: build twice with no source change -> the
    exported note type id and full field list are byte-identical.
    Exercised here at the real, full-152-row-document build level (not
    just `clone_note_type` in isolation, which the packet contract already
    covers) for end-to-end confidence that nothing in `build_deck_tree` or
    `export_package` perturbs the note type afterward.
    """
    from anki_tools.immutable_words_plan import parse_word_list

    with open(SOURCE_DOC_PATH, encoding="utf-8") as fh:
        rows = parse_word_list(fh.read())

    def build_and_get_notetype(out_name):
        build_col = Collection(os.path.join(str(tmp_path), f"build-{out_name}.anki2"))
        source_col = Collection(collection_snapshot_copy)
        try:
            note_type = clone_note_type(source_col, build_col, NEW_NOTE_TYPE_NAME)
        finally:
            source_col.close()
        build_deck_tree(build_col, rows, note_type)
        build_col.close()
        return note_type

    note_type_1 = build_and_get_notetype("l9-idem-1")
    note_type_2 = build_and_get_notetype("l9-idem-2")

    assert note_type_1["id"] == note_type_2["id"] == NEW_NOTE_TYPE_ID
    assert note_type_1["flds"] == note_type_2["flds"]


# Builder-authored e2e: proves round-trip fidelity against the document
# itself, the sole translation authority -- no fixture outside the repo.


def test_e2e_every_imported_translation_exactly_matches_source_document(
    tmp_path, collection_snapshot_copy
):
    """Every imported note's `Translation` matches what `parse_word_list`
    says that same row's document text is, byte-for-byte, all 152, plus
    the да-dedup and с/со HTML checks.
    """
    from anki.import_export_pb2 import (
        ImportAnkiPackageOptions,
        ImportAnkiPackageRequest,
    )

    from anki_tools.immutable_words_plan import parse_word_list

    with open(SOURCE_DOC_PATH, encoding="utf-8") as fh:
        rows = parse_word_list(fh.read())
    assert len(rows) == 388

    expected_by_key = {
        f"{strip_qualifier(row.russian)}||"
        f"{subdeck_name(row.pos).rsplit('::', 1)[-1]}": row.english
        for row in rows
    }
    assert len(expected_by_key) == 388  # no (russian, deck) key collided

    build_col = Collection(os.path.join(str(tmp_path), "build.anki2"))
    source_col = Collection(collection_snapshot_copy)
    try:
        note_type = clone_note_type(source_col, build_col, NEW_NOTE_TYPE_NAME)
    finally:
        source_col.close()
    build_deck_tree(build_col, rows, note_type)

    out_path = os.path.join(str(tmp_path), "l1-e2e-doc-match.apkg")
    export_package(build_col, DECK_ROOT, out_path)
    build_col.close()

    fresh_path = os.path.join(str(tmp_path), "l1-e2e-fresh.anki2")
    assert not os.path.exists(fresh_path)
    fresh_col = Collection(fresh_path)
    try:
        fresh_col.import_anki_package(
            ImportAnkiPackageRequest(
                package_path=out_path,
                options=ImportAnkiPackageOptions(
                    merge_notetypes=True,
                    with_scheduling=False,
                    with_deck_configs=False,
                ),
            )
        )

        all_note_ids = fresh_col.find_notes(f'note:"{NEW_NOTE_TYPE_NAME}"')
        assert len(all_note_ids) == 388

        seen_keys = set()
        mismatches = []
        for note_id in all_note_ids:
            note = fresh_col.get_note(note_id)
            card_ids = fresh_col.find_cards(f"nid:{note_id}")
            deck_leaf = fresh_col.decks.name(
                fresh_col.get_card(card_ids[0]).did
            ).rsplit("::", 1)[-1]
            key = f"{strip_stress(note['Russian'])}||{deck_leaf}"
            seen_keys.add(key)
            expected = expected_by_key.get(key)
            if expected is None:
                mismatches.append((key, "no-document-row", note["Translation"]))
            elif _untinted(note["Translation"]) != expected:
                mismatches.append((key, expected, note["Translation"]))

        assert not mismatches, (
            f"{len(mismatches)} imported note(s) disagree with the source "
            f"document: {mismatches[:10]}"
        )
        # Full set, not a sample.
        assert seen_keys == set(expected_by_key.keys())

        total_notes = 0
        total_cards = 0
        for name in all_subdeck_names():
            card_ids = fresh_col.find_cards(f'deck:"{name}"')
            note_ids = {fresh_col.get_card(cid).nid for cid in card_ids}
            total_notes += len(note_ids)
            total_cards += len(card_ids)
        assert total_notes == 388
        assert total_cards == 776

        conjunctions_da = _find_russian(fresh_col, "да", subdeck_name("Conjunctions"))
        particles_da = _find_russian(fresh_col, "да", subdeck_name("Particles"))
        assert conjunctions_da == []
        assert len(particles_da) == 1

        so_note_ids = _find_russian(fresh_col, "из-за", subdeck_name("Prepositions"))
        assert len(so_note_ids) == 1
        so_note = fresh_col.get_note(so_note_ids[0])
        assert _untinted(so_note["Translation"]).endswith(
            "<br>from behind (what/where)"
        )
    finally:
        fresh_col.close()


def test_clone_note_type_adds_examples_block_after_additional_info(cloned):
    note_type, _ = cloned
    afmt_sides = [tmpl["afmt"] for tmpl in note_type["tmpls"]]
    with_info = [side for side in afmt_sides if 'id="additional-info"' in side]
    assert with_info
    for side in with_info:
        assert side.index('id="additional-info"') < side.index('id="examples"')
        assert side.count("{{Examples}}") == 1
        assert side.count('addTitle("examples", "Examples");') == 1
    for side in _template_sides(note_type):
        if 'id="additional-info"' not in side:
            assert "{{Examples}}" not in side


def test_examples_field_renders_nothing_when_empty_and_text_when_set(cloned, build_col):
    note_type, _ = cloned
    deck_id = build_col.decks.id("Examples render check", create=True)

    plain = build_col.new_note(note_type)
    plain["Russian"] = "кино"
    plain["Translation"] = "cinema"
    plain["Additional Info"] = "Neuter"
    build_col.add_note(plain, deck_id)

    with_examples = build_col.new_note(note_type)
    with_examples["Russian"] = "кофе"
    with_examples["Translation"] = "coffee"
    with_examples["Additional Info"] = "Masculine"
    with_examples["Examples"] = "чёрный кофе"
    build_col.add_note(with_examples, deck_id)

    def answers(note):
        return [
            card.render_output().answer_text.replace(
                "<!--meaning--><!--/meaning-->", ""
            )
            for card in note.cards()
        ]

    assert any('<div id="examples"></div>' in html for html in answers(plain))
    assert not any("чёрный кофе" in html for html in answers(plain))
    assert any(
        '<div id="examples">чёрный кофе</div>' in html
        for html in answers(with_examples)
    )


def test_examples_field_add_block_is_idempotent_and_skips_sides_without_info():
    side = (
        '<div id="additional-info">{{Additional Info}}</div>\n'
        '\taddTitle("additional-info", "&#9432;");'
    )
    once = examples_field.add_examples_block(side)
    assert examples_field.add_examples_block(once) == once
    assert examples_field.add_examples_block("{{Russian}}") == "{{Russian}}"


# ===========================================================================
# Subphases 2.1-2.3: the distinction cues actually render
# ===========================================================================

IMMUTABLE_FAMILY = "Immutable"

DISTINCTION_TEMPLATE_ORDS = [(IMMUTABLE_FAMILY, 0), (IMMUTABLE_FAMILY, 1)] + [
    (sheet, card_index)
    for sheet in mutable_words_plan.FIELD_NAMES
    for card_index in (range(4) if sheet == "Verbs" else range(2))
]

_PARENTHESISED_FIELD = re.compile(r"\(\{\{([^{}#^/]+)\}\}\)")
_HINT_DIV_TEXT = re.compile(
    r'<span id="(' + "|".join(prompt_hint.HINT_IDS) + r')">([^<]*)</span>'
)
_WRAPPED_HINT = re.compile(r"\{\{#([^{}]+)\}\}\(\{\{\1\}\}\)\{\{/\1\}\}")

# (pos, russian, english, info) -> the cue strings each one must produce,
# keyed by the (headword, Russian Distinction) pair the note actually carries.
# Case is no longer a cue; expected cues come from English Distinction data.
_CUE_ROWS = [
    ("Prepositions", "насчёт", "about", "Genitive"),
    ("Prepositions", "вопреки", "despite", "Dative"),
    ("Conjunctions", "как (conjunction)", "as", ""),
    ("Prepositions", "в", "in", ""),
]


def _expected_cues(russian):
    english = distinction.english_distinction(russian)
    qualifier = distinction.qualifier_of(russian)
    return {f"({cue})" for cue in (english, qualifier) if cue}


_EXPECTED_CUES = {
    (strip_qualifier(russian), distinction.qualifier_of(russian)): _expected_cues(
        russian
    )
    for _, russian, _, _ in _CUE_ROWS
}


@pytest.fixture(scope="session")
def distinction_templates(_synthetic_source_base, tmp_path_factory):
    """(qfmt, afmt) per template ord for every note type that carries both
    distinction fields: the Immutable clone plus all six Mutable sheets.
    """
    work = tmp_path_factory.mktemp("distinction-templates")
    copy_path = os.path.join(str(work), "source.anki2")
    shutil.copy2(_synthetic_source_base, copy_path)
    build = Collection(os.path.join(str(work), "distinction-build.anki2"))
    try:
        source_col = Collection(copy_path)
        try:
            note_type = clone_note_type(source_col, build, NEW_NOTE_TYPE_NAME)
        finally:
            source_col.close()
        templates = {
            IMMUTABLE_FAMILY: {
                index: (tmpl["qfmt"], tmpl["afmt"])
                for index, tmpl in enumerate(note_type["tmpls"])
            }
        }
    finally:
        build.close()

    for family, card_index in DISTINCTION_TEMPLATE_ORDS:
        if family == IMMUTABLE_FAMILY:
            continue
        templates.setdefault(family, {})[card_index] = (
            mutable_words_plan.build_template(family, card_index)
        )
    return templates


def _rendered_sides(qfmt, afmt):
    """Question text, then the answer as Anki assembles it: every afmt in
    both families opens with `{{FrontSide}}`, which re-embeds the question
    verbatim, so a cue on the prompt is on the answer too.
    """
    assert afmt.startswith("{{FrontSide}}")
    return qfmt, qfmt + "\n" + afmt


_PILL_MARK = f'class="{case_pill.PILL_WRAPPER_CLASS}"'
_CASE_ROW_MARKERS = ('id="prompt-case"', 'id="case"', 'addTitle("case"')


def _case_row_markers(html):
    found = [marker for marker in _CASE_ROW_MARKERS if marker in html]
    found += [
        f"({name})"
        for name in case_pill.CASE_ORDER
        if f"({name})" in html or f"({name.lower()})" in html
    ]
    return found


@pytest.mark.parametrize("family,card_index", DISTINCTION_TEMPLATE_ORDS)
def test_every_distinction_notetype_cues_the_side_that_needs_it(
    family, card_index, distinction_templates
):
    """The headword clause is asserted on the answer, the one side both
    families show the headword on: a Mutable forward card's QUESTION shows
    the headword with no Russian cue, which lives in `mutable_words_plan`,
    outside this lane's file scope.
    """
    qfmt, afmt = distinction_templates[family][card_index]
    question, answer = _rendered_sides(qfmt, afmt)

    assert 'id="translation"' in answer, (family, card_index)
    assert distinction.ENGLISH_FIELD in answer, (family, card_index)
    assert 'id="russian"' in answer, (family, card_index)
    assert distinction.RUSSIAN_FIELD in answer, (family, card_index)

    if 'id="translation"' in question:
        assert distinction.ENGLISH_FIELD in question, (family, card_index)

    for side in (question, answer):
        for field_name in _PARENTHESISED_FIELD.findall(side):
            assert f"{{{{#{field_name}}}}}" in side, (family, card_index, field_name)

    if family == IMMUTABLE_FAMILY:
        assert _case_row_markers(question + answer) == [], card_index
        assert question.count(_PILL_MARK) == card_index, card_index
        assert answer.count(_PILL_MARK) == 1 + card_index, card_index


@pytest.mark.parametrize(
    "html,expected",
    [
        ("<div>ok</div>", []),
        ('<div id="prompt-case">(Genitive)</div>', ['id="prompt-case"', "(Genitive)"]),
        ('<div id="case"></div>', ['id="case"']),
        ('addTitle("case", "Case");', ['addTitle("case"']),
    ],
)
def test_case_row_marker_detector_catches_the_old_shapes(html, expected):
    assert _case_row_markers(html) == expected


def test_immutable_prompt_shows_the_english_cue_and_the_pills_not_a_case_cue(cloned):
    note_type, _ = cloned
    prompt_sides = [
        side for side in _template_sides(note_type) if 'id="translation"' in side
    ]
    assert len(prompt_sides) == 3
    for side in prompt_sides:
        english = side.index(prompt_hint.hint_div(distinction.ENGLISH_FIELD))
        assert english < side.index(case_pill.pill_block())
        assert side.count(_PILL_MARK) == 1
    for side in _template_sides(note_type):
        assert _case_row_markers(side) == []


def test_immutable_card_spec_places_pills_on_the_right_sides(cloned):
    note_type, _ = cloned
    card1, card2 = note_type["tmpls"]
    english = prompt_hint.hint_div(distinction.ENGLISH_FIELD)
    russian = prompt_hint.hint_div(
        distinction.RUSSIAN_FIELD, prompt_hint.RUSSIAN_HINT_ID
    )

    assert 'id="russian"' in card1["qfmt"]
    assert russian in card1["qfmt"]
    assert _PILL_MARK not in card1["qfmt"]
    back1 = card1["afmt"]
    assert back1.count(_PILL_MARK) == 1
    assert english in back1
    translation_at = back1.index("{{Translation}}")
    assert back1.index(english) > translation_at
    assert back1.index(english) < back1.index(_PILL_MARK)
    ordered = [translation_at, back1.index(_PILL_MARK)]
    for marker in ('id="additional-info"', 'id="examples"'):
        if marker in back1:
            ordered.append(back1.index(marker))
    assert ordered == sorted(ordered)

    assert "{{Translation}}" in card2["qfmt"]
    assert english in card2["qfmt"]
    assert card2["qfmt"].count(_PILL_MARK) == 1
    back2 = card2["afmt"]
    assert back2.count(_PILL_MARK) == 1
    assert back2.count("{{Translation}}") == 1
    ordered = [
        back2.index('id="russian"'),
        back2.index("{{Translation}}"),
        back2.index(english),
        back2.index(_PILL_MARK),
        back2.index('id="additional-info"'),
    ]
    assert ordered == sorted(ordered)


_CASES_TWO = "Accusative, Prepositional"
_RENDER_PILL_COUNTS = [
    (_CASES_TWO, "", {(0, "q"): 0, (0, "a"): 1, (1, "q"): 1, (1, "a"): 1}),
    (_CASES_TWO, "core", {(0, "q"): 0, (0, "a"): 1, (1, "q"): 1, (1, "a"): 2}),
    ("", "core", {(0, "q"): 0, (0, "a"): 0, (1, "q"): 0, (1, "a"): 0}),
]


@pytest.mark.parametrize("case_value,core_idea,expected", _RENDER_PILL_COUNTS)
def test_rendered_cards_carry_the_pills_where_the_spec_says(
    cloned, build_col, case_value, core_idea, expected
):
    note_type, _ = cloned
    note = build_col.new_note(note_type)
    note["Russian"] = "в"
    note["Translation"] = "in"
    note["Case"] = case_value
    note["Core Idea"] = core_idea
    build_col.add_note(note, build_col.decks.id("Pill render check", create=True))

    seen = {}
    for card in note.cards():
        output = card.render_output()
        seen[(card.ord, "q")] = output.question_text
        seen[(card.ord, "a")] = output.answer_text

    assert {k: v.count(_PILL_MARK) for k, v in seen.items()} == expected
    if case_value:
        assert f'data-case="{case_value}"' in seen[(1, "q")]
    else:
        assert "data-case" not in "".join(seen.values())


def test_immutable_headword_side_shows_the_russian_cue(cloned):
    note_type, _ = cloned
    headword_sides = [
        side for side in _template_sides(note_type) if 'id="russian"' in side
    ]
    assert len(headword_sides) == 2
    for side in headword_sides:
        assert (
            prompt_hint.hint_div(distinction.RUSSIAN_FIELD, prompt_hint.RUSSIAN_HINT_ID)
            in side
        )


def _rendered_hint_texts(build_col):
    """Every hint div's rendered text, per (headword, Russian Distinction),
    across both cards and both sides.

    The pair is the key because `Russian` now holds the bare headword, so the
    two senses of a dual-class word would otherwise overwrite each other.
    """
    texts = {}
    for note_id in build_col.find_notes(""):
        note = build_col.get_note(note_id)
        found = texts.setdefault(
            (strip_stress(note["Russian"]), note["Russian Distinction"]), set()
        )
        for card in note.cards():
            output = card.render_output()
            for rendered in (output.question_text, output.answer_text):
                found.update(text for _, text in _HINT_DIV_TEXT.findall(rendered))
    return texts


def test_empty_cue_renders_nothing_and_the_check_fails_without_the_wrapper(
    cloned, build_col
):
    """Positive control for the `{{#Field}}` wrappers: an unpopulated cue
    renders no stray parentheses, and the same assertion DOES fail once the
    wrappers are stripped, so it cannot pass vacuously.
    """
    note_type, _ = cloned
    rows = [
        WordRow(pos=pos, rank=rank, russian=russian, english=english, info=info)
        for rank, (pos, russian, english, info) in enumerate(_CUE_ROWS, start=1)
    ]
    build_deck_tree(build_col, rows, note_type)

    texts = _rendered_hint_texts(build_col)
    assert set(texts) == {
        (strip_qualifier(russian), distinction.qualifier_of(russian))
        for _, russian, _, _ in _CUE_ROWS
    }
    for key, expected in _EXPECTED_CUES.items():
        assert "()" not in texts[key], key
        assert expected <= texts[key], (key, texts[key])
        assert texts[key] <= expected | {""}, (key, texts[key])

    stripped = build_col.models.get(note_type["id"])
    for template in stripped["tmpls"]:
        for side in ("qfmt", "afmt"):
            template[side] = _WRAPPED_HINT.sub(r"({{\1}})", template[side])
    build_col.models.update_dict(stripped)

    assert "()" in _rendered_hint_texts(build_col)[("в", "")]


def test_real_source_clone_carries_every_distinction_cue(tmp_path):
    """Real-collection proof (skipped if unavailable) that the cues land at
    all: the synthetic fixture can only show the transform works against a
    note type of the right shape, never that the user's own source note type
    carries the `#translation` / `#russian` anchors the transform keys off.
    A missing anchor makes `add_prompt_hint` a silent no-op, which is the
    shape of the defect subphase 2.1 fixed.
    """
    real_path = get_anki_collection_path()
    if not os.path.isfile(real_path):
        pytest.skip("no real Anki collection on this machine")
    mtime_before = os.path.getmtime(real_path)
    copy_path = os.path.join(str(tmp_path), "real-source-snapshot.anki2")
    shutil.copy2(real_path, copy_path)

    build_col = Collection(os.path.join(str(tmp_path), "real-cue-build.anki2"))
    try:
        source_col = Collection(copy_path)
        try:
            note_type = clone_note_type(source_col, build_col, NEW_NOTE_TYPE_NAME)
        finally:
            source_col.close()
    finally:
        build_col.close()

    assert os.path.getmtime(real_path) == mtime_before

    english_hint = prompt_hint.hint_div(distinction.ENGLISH_FIELD)
    russian_hint = prompt_hint.hint_div(
        distinction.RUSSIAN_FIELD, prompt_hint.RUSSIAN_HINT_ID
    )

    prompt_sides = 0
    headword_sides = 0
    for side in _template_sides(note_type):
        if 'id="translation"' in side:
            prompt_sides += 1
            assert english_hint in side
        if 'id="russian"' in side:
            headword_sides += 1
            assert russian_hint in side
    assert prompt_sides == 3
    assert headword_sides == 2

    card1, card2 = note_type["tmpls"]
    assert _PILL_MARK not in card1["qfmt"]
    assert card1["afmt"].count(_PILL_MARK) == 1
    assert card2["qfmt"].count(_PILL_MARK) == 1
    assert card2["afmt"].count(_PILL_MARK) == 1
    for side in _template_sides(note_type):
        assert _case_row_markers(side) == []
