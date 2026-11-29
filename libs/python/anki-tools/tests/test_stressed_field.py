import pytest

from anki_tools import mutable_words_plan as mwp
from anki_tools import variant_pairs
from anki_tools.stressed_field import (
    STRESSED_FIELDS,
    headword_pair,
    show_stressed,
    shown,
)

ACUTE = "́"


def test_headword_pair_strips_only_the_acute():
    assert headword_pair("учёный") == ("учёный", "учёный")
    assert headword_pair("ча" + ACUTE + "й") == ("чай", "ча" + ACUTE + "й")


def test_headword_pair_keeps_nfd_breve_and_diaeresis():
    nfd = "йё" + ACUTE
    assert headword_pair(nfd)[0] == "йё"


def test_shown_falls_back_to_the_plain_field():
    assert shown("Imperfective") == (
        "{{#Imperfective Stressed}}{{Imperfective Stressed}}"
        "{{/Imperfective Stressed}}{{^Imperfective Stressed}}{{Imperfective}}"
        "{{/Imperfective Stressed}}"
    )


def test_show_stressed_leaves_conditionals_and_other_fields():
    html = "{{#Russian}}<div>{{Russian}}</div>{{/Russian}}{{Russian Distinction}}"
    assert show_stressed(html, "Russian") == (
        "{{#Russian}}<div>" + shown("Russian") + "</div>{{/Russian}}"
        "{{Russian Distinction}}"
    )


def test_show_stressed_is_idempotent():
    once = show_stressed("<b>{{Adverb}}</b>", "Adverb")
    assert show_stressed(once, "Adverb") == once


@pytest.mark.parametrize("sheet", list(mwp.FIELD_NAMES))
def test_mutable_cards_show_the_stressed_headword(sheet):
    for card_index in range(
        {"Verbs": 4}.get(sheet) or mwp.TEMPLATES_PER_SHEET.get(sheet, 2)
    ):
        qfmt, afmt = mwp.build_template(sheet, card_index)
        for side in (qfmt, afmt):
            for field in STRESSED_FIELDS:
                bare = side.replace(shown(field), "")
                assert f"{{{{{field}}}}}" not in bare, (sheet, card_index, field)
        if sheet == "Verbs":
            primary = "Imperfective" if card_index < 2 else "Perfective"
            other = "Perfective" if primary == "Imperfective" else "Imperfective"
            assert qfmt.startswith(f"{{{{#{primary}}}}}")
            assert shown(primary) in qfmt + afmt
            assert shown(other) in afmt
        elif card_index < 2:
            assert shown(mwp.FIELD_NAMES[sheet][0]) in qfmt + afmt


def test_pronoun_form_cards_show_the_stressed_headword_line():
    _, afmt = mwp.build_template("Pronouns", 2)
    assert shown("Russian") in afmt


def test_variant_pair_cards_show_both_stressed_words():
    sides = "".join(q + a for q, a in variant_pairs.TEMPLATES.values())
    assert "{{Russian}}" not in sides.replace(shown("Russian"), "")
    assert "{{Variant}}" not in sides.replace(shown("Variant"), "")
