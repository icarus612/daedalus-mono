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
    FEMALE_SLOT,
    GUID_NAMESPACE,
    MALE_SLOT,
    NOTE_TYPE_ID,
    STRESS_DISPLAYED_ENDINGS,
    TABLE_SUBDECKS,
    SourceError,
    apply_rows,
    audio_words,
    parse_rows,
    target_html,
)
from anki_tools.grammar_endings import ending_slot, ending_spans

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
    assert checked == 31


def test_each_card_has_a_male_and_a_female_example_line():
    third = 0
    for row in parse_rows():
        html = row.fields()[3]
        lines = len(row.examples)
        third += lines == 3
        assert html.count('class="ex-line"') == lines
        assert html.count("_m2.mp3") == 2 * (lines - 1)
        assert html.count("_f1.mp3") == 2
    assert third == 4


def test_animacy_examples_show_the_noun_beside_the_adjective():
    rows = {row.front: row for row in parse_rows()}
    html = rows["Hard Masculine → Accusative ending?"].fields()[3]
    assert '<span class="ex-w">интере́сного</span>' in html
    assert '<span class="ex-noun">челове́ка</span>' in html
    assert "(person)" in html and "(thing)" in html
    target = rows["Hard Masculine → Accusative ending?"].fields()[2]
    assert target.count('class="t-line t-wrap"') == 2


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
    assert grammar_deck.QFMT.count("<script>") == 2
    assert grammar_deck.AFMT.count("<script>") == 3
    for template in (grammar_deck.QFMT, grammar_deck.AFMT):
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


def _button(src):
    return (
        '<button class="audio-play audio-play-sm" '
        'onclick="this.nextElementSibling.play()">&#9654;</button>'
        f'<audio src="{src}" preload="none"></audio>'
    )


_PLAY_FRAGMENT = re.compile(
    r'<button class="audio-play audio-play-sm" '
    r'onclick="this\.nextElementSibling\.play\(\)">&#9654;</button>'
    r'<audio src="[^"]+" preload="none"></audio>'
)


def test_target_field_keeps_its_text_around_the_buttons():
    for row in parse_rows():
        shown = _PLAY_FRAGMENT.sub("", row.fields()[2])
        lines = re.findall(r'<div class="t-line(?: t-wrap)?">(.*?)</div>', shown) or [
            shown
        ]
        assert " / ".join(lines).replace(" / (", " (") == row.target


@pytest.mark.parametrize(
    "target, lines",
    [
        ("-е / -и (for -ь)", ["-е", "-и (for -ь)"]),
        ("-ы (-и after к, г, х, ж, ш, ч, щ)", ["-ы", "(-и after к, г, х, ж, ш, ч, щ)"]),
        (
            "-ей (for -ь) / -ев (for -й) / -ь (for -я)",
            ["-ей (for -ь)", "-ев (for -й)", "-ь (for -я)"],
        ),
        ("-ого", None),
    ],
)
def test_more_than_one_ending_stacks_one_per_line(target, lines):
    shown = _PLAY_FRAGMENT.sub("", target_html(target, stress=False))
    found = re.findall(r'<div class="t-line">(.*?)</div>', shown)
    assert found == (lines or [])


def test_target_field_has_one_button_per_ending_occurrence():
    rows = parse_rows()
    counts = [row.fields()[2].count("audio-play-sm") for row in rows]
    for row, count in zip(rows, counts):
        assert count == len(ending_spans(row.target))
    assert len(rows) == 135
    assert sum(1 for c in counts if c == 0) == 17
    assert sum(1 for c in counts if c > 0) == 118
    assert sum(counts) == 128


@pytest.mark.parametrize(
    "target, expected",
    [
        ("-ого", _button("ого-окончание_m2.mp3") + "-ого"),
        ("-а", _button("Аа.mp3") + "-а"),
        ("ты form + -те", "ты form + " + _button("те-окончание_f1.mp3") + "-те"),
        (
            "-ей (for -ь) / -ев (for -й) / -ь (for -я)",
            '<div class="t-line">'
            + _button("ей-окончание_f1.mp3")
            + '-ей (for -ь)</div><div class="t-line">'
            + _button("ев-окончание_f1.mp3")
            + '-ев (for -й)</div><div class="t-line">'
            + _button("Ь.mp3")
            + "-ь (for -я)</div>",
        ),
        ("no change", "no change"),
    ],
)
def test_target_html(target, expected):
    assert target_html(target) == expected


def test_audio_words_lists_each_ending_clip_under_its_voice():
    needed = audio_words(parse_rows())
    endings = {
        slot: {w for w in words if w.endswith("-окончание")}
        for slot, words in needed.items()
    }
    assert set(needed) == {MALE_SLOT, FEMALE_SLOT}
    assert len(endings[FEMALE_SLOT]) == 21
    assert len(endings[MALE_SLOT]) == 29
    assert "ого-окончание" in endings[MALE_SLOT]
    assert "ём-окончание" in endings[FEMALE_SLOT]
    for slot, words in endings.items():
        assert all(ending_slot(w.split("-")[0]) == slot for w in words)


def test_stressed_display_is_off_by_default():
    assert STRESS_DISPLAYED_ENDINGS is False


def test_stressed_display_marks_text_but_keeps_the_clips():
    for row in parse_rows():
        plain = target_html(row.target)
        stressed = target_html(row.target, stress=True)
        assert _PLAY_FRAGMENT.findall(stressed) == _PLAY_FRAGMENT.findall(plain)
        assert strip_stress(_PLAY_FRAGMENT.sub("", stressed)) == strip_stress(
            _PLAY_FRAGMENT.sub("", plain)
        )
    assert target_html("-ого", stress=True) == (
        _button("ого-окончание_m2.mp3") + "-о\u0301го"
    )
    assert target_html("-ем / -ём (stressed)", stress=True) == (
        '<div class="t-line">'
        + _button("ем-окончание_m2.mp3")
        + '-е\u0301м</div><div class="t-line">'
        + _button("ём-окончание_f1.mp3")
        + "-ём (stressed)</div>"
    )


def test_back_autoplays_only_the_target_clips_in_order_with_a_half_second_gap():
    from anki_tools.grammar_deck import AFMT, ENDING_GAP_MS, QFMT

    assert ENDING_GAP_MS == 500
    assert "querySelector('.g-card .target')" in AFMT
    assert "setTimeout(next, 500)" in AFMT
    assert ".play()" not in QFMT
