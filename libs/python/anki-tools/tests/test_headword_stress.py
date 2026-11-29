import dataclasses
from pathlib import Path

import pytest

from anki_tools import immutable_words_plan as iwp
from anki_tools import mutable_words_plan as mwp
from anki_tools import variant_pairs
from anki_tools.anki_identity import guid_for_row
from anki_tools.audio_naming import (
    STRESS_MARK,
    build_filename,
    mark_single_vowel_words,
    parse_audio_filenames,
    spoken_text_for,
    stressed_headword,
    strip_qualifier,
    strip_stress,
)
from anki_tools.flagged_audio import clean_headwords
from anki_tools.stressed_field import STRESSED_FIELDS

PACKAGE = Path(__file__).resolve().parents[1]
VOCABULARY = PACKAGE / "anki_tools" / "data" / "russian-vocabulary"
SOURCE_MD = PACKAGE / "tests" / "data" / "source-word-list.md"

MUTABLE_SHEETS = {
    "Nouns": ("nouns.tsv", mwp.parse_nouns, ("Russian",)),
    "Verbs": ("verbs.tsv", mwp.parse_verbs, ("Imperfective", "Perfective")),
    "Adjectives": ("adjectives.tsv", mwp.parse_adjectives, ("Russian (m)",)),
    "Adverbs": ("adverbs.tsv", mwp.parse_adverbs, ("Adverb",)),
    "Pronouns": ("pronouns.tsv", mwp.parse_pronouns, ("Russian",)),
    "Numerals": ("numerals.tsv", mwp.parse_numerals, ("Russian",)),
}

_HEADWORD_ATTRS = {
    "Nouns": ("russian",),
    "Verbs": ("imperfective", "perfective"),
    "Adjectives": ("russian_m",),
    "Adverbs": ("adverb",),
    "Pronouns": ("russian",),
    "Numerals": ("russian",),
}


def _mutable_rows(sheet):
    file_name, parse, _ = MUTABLE_SHEETS[sheet]
    return parse(str(VOCABULARY / file_name))


def _immutable_rows():
    return iwp.parse_word_list(SOURCE_MD.read_text(encoding="utf-8"))


def _plain_row(row):
    if isinstance(row, mwp.VerbRow):
        return dataclasses.replace(
            row, imperfective_stressed="", perfective_stressed=""
        )
    return dataclasses.replace(row, stress="")


def _stress_cells(row):
    if isinstance(row, mwp.VerbRow):
        return (row.imperfective_stressed, row.perfective_stressed)
    return (row.stress,)


def _assert_headwords_split(names, before, after, headword_fields, stored_words):
    """`after` holds the plain word in each headword field and what the field
    used to display in its stressed partner; every other field is unchanged."""
    stressed_names = {STRESSED_FIELDS[field] for field in headword_fields}
    for name, old, new in zip(names, before, after, strict=True):
        if name in stressed_names:
            continue
        assert new == old, name
    for field, stored, displayed in zip(headword_fields, *stored_words, strict=True):
        plain = after[names.index(field)]
        stressed = after[names.index(STRESSED_FIELDS[field])]
        assert STRESS_MARK not in plain, (field, plain)
        assert plain == strip_qualifier(stored), (field, plain)
        assert stressed == displayed, (field, stressed)
        assert strip_stress(stressed) == plain, (field, stressed)


def test_strip_stress_removes_only_the_acute():
    assert strip_stress("больно́й (adjective)") == "больной (adjective)"
    assert strip_stress("учёный") == "учёный"


def test_stressed_headword_keeps_the_qualifier():
    assert stressed_headword("больной (adjective)", "больно́й") == (
        "больно́й (adjective)"
    )


def test_a_homograph_shows_both_stresses():
    assert stressed_headword("замок", "за́мок / замо́к") == "за́мок / замо́к"
    assert clean_headwords(["за́мок / замо́к"]) == ["замок"]


@pytest.mark.parametrize("stressed", ["", "  ", "за́мок (castle) / замо́к (lock)"])
def test_stressed_headword_falls_back_to_plain(stressed):
    assert stressed_headword("замок", stressed) == "замок"


@pytest.mark.parametrize("sheet", list(MUTABLE_SHEETS))
def test_mutable_identity_is_byte_identical(sheet):
    _, _, headword_fields = MUTABLE_SHEETS[sheet]
    names = mwp.FIELD_NAMES[sheet]
    for row in _mutable_rows(sheet):
        plain_row = _plain_row(row)
        before, after = plain_row.fields(), row.fields()
        stored = [getattr(row, attr) for attr in _HEADWORD_ATTRS[sheet]]
        displayed = [
            mwp.headword_text(word, cell)
            for word, cell in zip(stored, _stress_cells(row), strict=True)
        ]
        _assert_headwords_split(
            names, before, after, headword_fields, (stored, displayed)
        )
        source = row.base_words[0]
        assert row.guid == plain_row.guid
        assert row.guid == (
            mwp.GUID_PINS.get((sheet, source)) or guid_for_row(source, sheet)
        )
        for field, word in zip(headword_fields, stored, strict=True):
            plain = after[names.index(field)]
            if not plain:
                continue
            stressed = clean_headwords([after[names.index(STRESSED_FIELDS[field])]])[0]
            for slot in mwp.VOICE_SLOTS:
                assert build_filename(stressed, slot) == build_filename(word, slot)
            assert spoken_text_for(stressed) == spoken_text_for(word)


def test_immutable_identity_is_byte_identical():
    names = iwp.FIELD_NAMES
    stress = iwp.default_stress()
    for row in _immutable_rows():
        before = row.fields(stress={})
        after = row.fields()
        displayed = stressed_headword(
            strip_qualifier(row.russian), stress.get((row.pos, row.russian), "")
        )
        _assert_headwords_split(
            names, before, after, ("Russian",), ([row.russian], [displayed])
        )
        audio = parse_audio_filenames(after[names.index("Audio")])
        assert audio == [
            build_filename(after[names.index("Russian")], slot) for slot in iwp.SLOTS
        ]
        assert row.guid == (
            iwp.GUID_PINS.get((row.pos, row.russian))
            or guid_for_row(row.russian, row.pos)
        )


def test_variant_pair_identity_is_byte_identical():
    names = variant_pairs.FIELD_NAMES
    for pair in variant_pairs.load_pairs():
        plain_pair = dataclasses.replace(pair, russian_stressed="", variant_stressed="")
        displayed = [
            stressed_headword(pair.russian, pair.russian_stressed),
            stressed_headword(pair.variant, pair.variant_stressed),
        ]
        _assert_headwords_split(
            names,
            plain_pair.fields(),
            pair.fields(),
            ("Russian", "Variant"),
            ([pair.russian, pair.variant], displayed),
        )


def test_mutable_stressed_fields_carry_the_stress_cell():
    for sheet in MUTABLE_SHEETS:
        _, _, headword_fields = MUTABLE_SHEETS[sheet]
        names = mwp.FIELD_NAMES[sheet]
        for row in _mutable_rows(sheet):
            fields = row.fields()
            for field in headword_fields:
                stressed = fields[names.index(STRESSED_FIELDS[field])]
                matches = [
                    part.strip()
                    for cell in _stress_cells(row)
                    for part in cell.split(" / ")
                    if strip_stress(part.strip()) == fields[names.index(field)]
                ]
                if stressed and matches:
                    assert stressed == matches[0], (sheet, stressed)


def test_verb_stress_columns_spell_their_own_aspect():
    for row in _mutable_rows("Verbs"):
        for word, stressed in (
            (row.imperfective, row.imperfective_stressed),
            (row.perfective, row.perfective_stressed),
        ):
            assert not stressed or strip_stress(stressed) == strip_qualifier(word)
            assert " / " not in stressed


def test_a_missing_immutable_stress_row_falls_back_to_plain():
    row = _immutable_rows()[0]
    plain, stressed = row.fields(stress={})[:2]
    assert plain == stressed == strip_qualifier(row.russian)


def test_immutable_stress_file_matches_the_word_list():
    rows = {(row.pos, row.russian) for row in _immutable_rows()}
    stress = iwp.load_stress()
    stale = sorted(key for key in stress if key not in rows)
    mismatched = sorted(
        key
        for key, stressed in stress.items()
        if strip_stress(stressed) != strip_qualifier(key[1])
    )
    print(f"\nimmutable stress coverage: {len(rows & set(stress))}/{len(rows)} rows")
    assert not stale
    assert not mismatched


def test_variant_pair_stress_coverage():
    pairs = variant_pairs.load_pairs()
    words = [
        (word, stressed)
        for pair in pairs
        for word, stressed in (
            (pair.russian, pair.russian_stressed),
            (pair.variant, pair.variant_stressed),
        )
    ]
    covered = [word for word, stressed in words if stressed]
    print(f"\nvariant pair stress coverage: {len(covered)}/{len(words)} words")
    assert all(strip_stress(stressed) == word for word, stressed in words if stressed)


def test_live_stressed_headwords_resolve_to_plain_audio_words():
    assert clean_headwords(["де́лать", "сде́лать", "—"]) == ["делать", "сделать"]
    assert mwp.pronoun_audio_word("са́мый", "са́мого") == "самого-самый"


def _built_stressed_values():
    stressed_names = set(STRESSED_FIELDS.values())
    for sheet in MUTABLE_SHEETS:
        names = mwp.FIELD_NAMES[sheet]
        for row in _mutable_rows(sheet):
            yield from (v for n, v in zip(names, row.fields()) if n in stressed_names)
    for row in _immutable_rows():
        yield from (
            v for n, v in zip(iwp.FIELD_NAMES, row.fields()) if n in stressed_names
        )
    for pair in variant_pairs.load_pairs():
        yield from (
            v
            for n, v in zip(variant_pairs.FIELD_NAMES, pair.fields())
            if n in stressed_names
        )


def test_every_single_vowel_word_in_a_stressed_field_is_marked():
    values = [v for v in _built_stressed_values() if v]
    assert len(values) > 3000
    unmarked = sorted({v for v in values if mark_single_vowel_words(v) != v})
    assert unmarked == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("то", "то́"),
        ("мо́жет быть", "мо́жет бы́ть"),
        ("по-но́вому", "по-но́вому"),
        ("-то", "-то"),
        ("всё", "всё"),
        ("в / во", "в / во́"),
    ],
)
def test_mark_single_vowel_words(text, expected):
    assert mark_single_vowel_words(text) == expected
