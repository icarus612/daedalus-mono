import csv
import dataclasses
import re

import pytest
from anki.collection import Collection

from anki_tools.anki_identity import guid_for_row
from anki_tools.audio_naming import strip_stress
from anki_tools.grammar_deck import (
    DATA_PATH,
    DECK_ROOT,
    GUID_NAMESPACE,
    NOTE_TYPE_ID,
    TABLE_SUBDECKS,
    SourceError,
    apply_rows,
    parse_rows,
)

VOCAB = DATA_PATH.parent.parent / "russian-vocabulary"

EXPECTED_COUNTS = {
    "Singular Noun Endings": 36,
    "Plural Noun Endings": 24,
    "Adjective Endings": 48,
    "Particles": 3,
    "Verb Endings": 24,
}
CASES = (
    "Nominative",
    "Genitive",
    "Dative",
    "Accusative",
    "Instrumental",
    "Prepositional",
)


@pytest.fixture
def col(tmp_path):
    collection = Collection(str(tmp_path / "c.anki2"))
    yield collection
    collection.close()


def test_source_covers_every_table_cell():
    rows = parse_rows()
    counts: dict[str, int] = {}
    for row in rows:
        counts[row.table] = counts.get(row.table, 0) + 1
    assert counts == EXPECTED_COUNTS
    for row in rows:
        assert row.type == "Grammar Rule"
        if row.table not in ("Particles", "Verb Endings"):
            assert any(case in row.front for case in CASES)


def test_corrected_neutral_instrumental_endings():
    by_front = {(row.table, row.front): row.target for row in parse_rows()}
    table = "Singular Noun Endings"
    assert by_front[(table, "Neutral Hard (-о) → Instrumental ending?")] == "-ом"
    assert by_front[(table, "Neutral Soft (-е) → Instrumental ending?")] == "-ем"


LEGACY_PREFIXES = {
    "Singular Noun Endings": "Singular Nouns: ",
    "Plural Noun Endings": "Plural Nouns: ",
    "Adjective Endings": "Adjectives: ",
}


def test_fronts_drop_the_category_and_keep_their_guids():
    for row in parse_rows():
        prefix = LEGACY_PREFIXES.get(row.table, "")
        assert not row.front.startswith(("Singular", "Plural Nouns", "Adjectives"))
        legacy = strip_stress(prefix + row.front)
        assert row.guid == guid_for_row(legacy, GUID_NAMESPACE)


def test_no_pronoun_grammar_deck():
    assert "Personal Pronouns" not in TABLE_SUBDECKS
    assert list(TABLE_SUBDECKS.values()) == [
        "a. Singular Noun Endings",
        "b. Plural Noun Endings",
        "c. Adjective Endings",
        "d. Particles",
        "e. Verb Endings",
    ]


def test_example_words_are_russian():
    for row in parse_rows():
        for example in row.examples:
            assert not re.search("[A-Za-z]", example.base + example.form), row.front


def _plain(word):
    return word.replace("\u0301", "")


def _vocab(name):
    path = VOCAB / name
    return list(csv.DictReader(path.open(encoding="utf-8"), delimiter="\t"))


def test_example_bases_come_from_the_mutable_deck():
    words = {_plain(r["Russian"]) for r in _vocab("nouns.tsv")}
    words |= {_plain(r["Russian (m)"]) for r in _vocab("adjectives.tsv")}
    words |= {_plain(r["Russian"]) for r in _vocab("pronouns.tsv")}
    words |= {r["Imperfective"] for r in _vocab("verbs.tsv")}
    words |= {r["Perfective"] for r in _vocab("verbs.tsv")}
    for row in parse_rows():
        if row.table == "Particles" or row.front.startswith("Reflexive"):
            continue
        for example in row.examples:
            assert _plain(example.base) in words, (row.front, example.base)


def test_particle_examples_attach_the_target_to_the_base():
    verbs = {r["Imperfective"] for r in _vocab("verbs.tsv")}
    verbs |= {r["Perfective"] for r in _vocab("verbs.tsv")}
    particles = [row for row in parse_rows() if row.table == "Particles"]
    assert [row.target for row in particles] == ["-то", "-нибудь", "-ка"]
    for row in particles:
        for example in row.examples:
            assert example.form == example.base + row.target
            if row.target == "-ка":
                assert example.note.replace("\u0301", "") in verbs


def test_reflexive_examples_attach_the_target_to_the_base():
    reflexive = [row for row in parse_rows() if row.front.startswith("Reflexive")]
    assert [row.target for row in reflexive] == ["-ся", "-сь"]
    for row in reflexive:
        for example in row.examples:
            assert example.form == example.base + row.target.lstrip("-")


def test_noun_example_forms_match_the_deck_columns():
    nouns = {_plain(r["Russian"]): r for r in _vocab("nouns.tsv")}
    columns = {
        ("Singular", "Genitive"): "Genitive Sg",
        ("Plural", "Nominative"): "Plural",
        ("Plural", "Genitive"): "Genitive Pl",
    }
    checked = 0
    for row in parse_rows():
        number = row.table.split(" ", 1)[0]
        case = re.search(r"→ (\w+)", row.front).group(1)
        column = columns.get((number, case))
        if column is None:
            continue
        for example in row.examples:
            assert _plain(example.form) == _plain(nouns[example.base][column])
            checked += 1
    assert checked == 28


def test_each_card_has_a_male_and_a_female_example_line():
    for row in parse_rows():
        html = row.fields()[3]
        assert html.count('class="ex-line"') == 2
        assert html.count("_m2.mp3") == 2 and html.count("_f1.mp3") == 2


def test_rejects_duplicate_front(tmp_path):
    lines = DATA_PATH.read_text(encoding="utf-8").splitlines()
    path = tmp_path / "dup.tsv"
    path.write_text("\n".join([lines[0], lines[1], lines[1]]) + "\n", encoding="utf-8")
    with pytest.raises(SourceError):
        parse_rows(path)


def test_apply_builds_decks_and_is_idempotent(col):
    rows = parse_rows()
    first = apply_rows(col, rows)
    assert (first.added, first.updated, first.unchanged) == (135, 0, 0)
    for table, subdeck in TABLE_SUBDECKS.items():
        deck_id = col.decks.id_for_name(f"{DECK_ROOT}::{subdeck}")
        assert len(col.decks.cids(deck_id)) == EXPECTED_COUNTS[table]
    assert col.models.get(NOTE_TYPE_ID) is not None
    assert all(card.type == 0 for card in map(col.get_card, col.find_cards("")))

    second = apply_rows(col, rows)
    assert (second.added, second.updated, second.unchanged) == (0, 0, 135)
    assert col.note_count() == 135


def test_apply_updates_changed_field_without_new_note(col):
    rows = parse_rows()
    apply_rows(col, rows)
    changed = [dataclasses.replace(rows[0], notes="edited")]
    result = apply_rows(col, changed + rows[1:])
    assert (result.added, result.updated) == (0, 1)
    assert col.note_count() == 135


def test_examples_form_one_aligned_grid_and_cards_are_coloured():
    from anki_tools import grammar_deck

    assert "display: grid" in grammar_deck.CSS
    assert ".ex-line { display: contents; }" in grammar_deck.CSS
    assert ".case-pill.case-genitive" in grammar_deck.CSS
    for template in (grammar_deck.QFMT, grammar_deck.AFMT):
        assert template.count("<script>") == 2
        assert template.startswith('<div id="path"></div>')
        assert '<div id="deck">Russian - Grammar</div>' in template
        assert '<div id="subtitle">{{Deck}}</div>' in template
        assert '"Singular Noun Endings": "Singular Nouns"' in template
        assert "replace(/^[a-z]\\. /, '')" in template
        assert "root.dataset.coloured" in template
        assert "RegExp('\\\\b('" in template


def test_every_gender_has_its_own_colour():
    from anki_tools import grammar_deck

    colours = list(grammar_deck._GENDER_COLOURS.values())
    assert len(set(colours)) == len(colours)
