import re
import subprocess
import sys
from pathlib import Path

import pytest

from anki_tools import (
    immutable_words_plan,
    meaning_block,
    variant_pairs,
    word_meanings,
)
from anki_tools.audio_naming import strip_stress
from anki_tools.stressed_field import shown

SOURCE = Path(__file__).parent / "data" / "source-word-list.md"


def test_the_pairs():
    pairs = variant_pairs.load_pairs()
    assert [(p.deck_leaf, p.headword) for p in pairs] == [
        ("Particles", "пусть / пускай"),
        ("Conjunctions", "пусть / пускай"),
        ("Conjunctions", "чтобы / чтоб"),
        ("Particles", "мол / дескать"),
        ("Prepositions", "в / во"),
        ("Prepositions", "с / со"),
        ("Prepositions", "к / ко"),
        ("Prepositions", "о / об"),
        ("Prepositions", "без / безо"),
        ("Prepositions", "из / изо"),
        ("Prepositions", "от / ото"),
        ("Prepositions", "под / подо"),
        ("Prepositions", "над / надо"),
        ("Prepositions", "перед / передо"),
        ("Particles", "бы / б"),
        ("Particles", "же / ж"),
        ("Particles", "ли / ль"),
        ("Conjunctions", "или / иль"),
        ("Particles", "неужели / неужто"),
        ("Base Adverbs", "наверное / наверно"),
        ("Particles", "давай / давайте"),
    ]


def test_guids_are_unique():
    guids = [p.guid for p in variant_pairs.load_pairs()]
    assert len(set(guids)) == len(guids) == 21


def test_fields_follow_field_names():
    for pair in variant_pairs.load_pairs():
        fields = dict(zip(variant_pairs.FIELD_NAMES, pair.fields(), strict=True))
        assert strip_stress(fields["Russian"]) == pair.russian
        assert strip_stress(fields["Variant"]) == pair.variant
        assert fields["Part of Speech"] in {
            "particle",
            "conjunction",
            "preposition",
            "adverb",
        }


def test_each_word_has_its_own_audio():
    by_key = {(p.deck_leaf, p.russian): p for p in variant_pairs.load_pairs()}
    fields = dict(
        zip(variant_pairs.FIELD_NAMES, by_key[("Particles", "пусть")].fields())
    )
    assert 'src="пусть_f1.mp3"' in fields["Audio"]
    assert 'src="пускай_f1.mp3"' in fields["Variant Audio"]
    fields = dict(
        zip(variant_pairs.FIELD_NAMES, by_key[("Conjunctions", "чтобы")].fields())
    )
    assert 'src="чтобы_m2.mp3"' in fields["Audio"]
    assert 'src="чтоб_m2.mp3"' in fields["Variant Audio"]


def test_pair_words_left_the_immutable_list():
    words = {
        row.russian
        for row in immutable_words_plan.parse_word_list(
            SOURCE.read_text(encoding="utf-8")
        )
    }
    for gone in (
        "пусть / пускай",
        "пускай",
        "чтобы / чтоб",
        "мол",
        "дескать",
        "в / во",
        "о / об",
        "без",
        "бы",
        "давай / давайте",
        "наверное",
    ):
        assert gone not in words


def test_english_card_lists_each_word_on_its_own_line():
    _, back = variant_pairs.TEMPLATES["English"]
    assert back.count('class="pair-line ') == 2
    assert shown("Russian") + '</span> <span class="pair-label">(default)' in back
    assert shown("Variant") + '</span> <span class="pair-label">({{Register}})' in back
    assert "pair-default-slot-player" in back


def test_templates_reference_only_real_fields():
    names = set(variant_pairs.FIELD_NAMES) | {"FrontSide", "Deck"}
    for front, back in variant_pairs.TEMPLATES.values():
        for ref in re.findall(r"\{\{[#/^]?(?:text:|hint:)?([^}]+)\}\}", front + back):
            assert ref in names, ref


def test_templates_carry_the_meaning_blocks():
    for name, (front, back) in variant_pairs.TEMPLATES.items():
        if name == "English":
            assert meaning_block.add_english_front(front) == front
            assert meaning_block.add_english_back(back, front) == back
            assert 'id="core-idea"' in front
            assert '<div id="uses">{{Uses}}</div>' in front
        else:
            assert meaning_block.add_russian_back(back) == back
            assert "<!--meaning-->" not in front
        assert back.count('<div id="uses">{{Uses}}</div>') == 1, name
        assert back.index('id="uses"') < back.index('id="additional-info"'), name
        assert 'id="use-examples"' in back and 'id="watch-out"' in back
        assert 'id="core-idea"' not in back, name
        assert back.count('class="info-core"') == 1, name
        assert re.search(
            r'<div id="additional-info"[^>]*>\s*<!--meaning-->\s*'
            + re.escape(
                '{{#Core Idea}}<div class="info-core">{{Core Idea}}</div>{{/Core Idea}}'
            ),
            back,
        ), name


def test_pair_css_ends_with_the_meaning_css():
    assert variant_pairs.PAIR_CSS.endswith(meaning_block.MEANING_CSS)
    assert variant_pairs.PAIR_CSS.count(meaning_block.MEANING_CSS) == 1


def test_pair_module_stays_pure():
    code = (
        "import sys\n"
        "from anki_tools import variant_pairs\n"
        "assert 'anki' not in sys.modules\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code],
        cwd=SOURCE.parents[2],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr


def test_play_button_comes_before_the_word():
    _, back = variant_pairs.TEMPLATES["English"]
    for slug, field in (("default", "Russian"), ("variant", "Variant")):
        assert back.index(f'id="pair-{slug}-slot"') < back.index(shown(field))


def test_russian_backs_show_only_the_other_word_under_a_heading():
    for name, other in (("Russian", "Variant"), ("Variant", "Russian")):
        back = variant_pairs.TEMPLATES[name][1]
        assert "Alternative Russian:" in back
        assert back.count('class="pair-line ') == 1
        assert f'class="pair-word">{shown(other)}</span>' in back
        assert f'class="pair-word">{shown(name)}' not in back
        assert "display: none" not in back
    assert "Alternative Russian:" not in variant_pairs.TEMPLATES["English"][1]


def test_one_consonant_words_speak_just_the_word():
    by_key = {(p.deck_leaf, p.russian): p for p in variant_pairs.load_pairs()}
    fields = dict(
        zip(variant_pairs.FIELD_NAMES, by_key[("Prepositions", "в")].fields())
    )
    assert 'src="в_f1.mp3"' in fields["Audio"]
    assert 'src="во_f1.mp3"' in fields["Variant Audio"]
    fields = dict(zip(variant_pairs.FIELD_NAMES, by_key[("Particles", "бы")].fields()))
    assert 'src="бы_m1.mp3"' in fields["Audio"]
    assert 'src="б_m1.mp3"' in fields["Variant Audio"]


def test_prepositions_carry_their_case():
    by_key = {(p.deck_leaf, p.russian): p for p in variant_pairs.load_pairs()}
    fields = dict(
        zip(variant_pairs.FIELD_NAMES, by_key[("Prepositions", "в")].fields())
    )
    assert fields["Case"] == "Accusative, Prepositional"
    assert 'class="case-text case-accusative"' in fields["Translation"]
    fields = dict(zip(variant_pairs.FIELD_NAMES, by_key[("Particles", "же")].fields()))
    assert fields["Case"] == ""


def test_case_pills_sit_where_the_immutable_cards_put_them():
    for name, (front, back) in variant_pairs.TEMPLATES.items():
        assert ("case-pills" in front) == (name == "English"), name
        assert back.count('class="case-pills"') == 1, name


def test_meaning_block_sits_between_the_words_and_the_info_section():
    english = variant_pairs.TEMPLATES["English"][1]
    assert english.rindex('class="pair-line ') < english.index('id="uses"')
    assert "{{Translation}}" in english
    for name in ("Russian", "Variant"):
        back = variant_pairs.TEMPLATES[name][1]
        assert back.index('id="uses"') < back.index("Alternative Russian:"), name
        assert back.index("Alternative Russian:") < back.index('id="additional-info"')


MEANING = word_meanings.Meaning("core", "<div>uses</div>", "<div>ex</div>", "watch")
BLANK = ["", "", "", ""]


def _pair(leaf, headword):
    by_key = {(p.deck_leaf, p.headword): p for p in variant_pairs.load_pairs()}
    return by_key[(leaf, headword)]


def test_meaning_fields_are_the_last_four():
    assert variant_pairs.FIELD_NAMES[-4:] == (
        "Core Idea",
        "Uses",
        "Use Examples",
        "Watch Out",
    )
    assert variant_pairs.FIELD_NAMES[-4:] == word_meanings.FIELD_NAMES
    assert not set(variant_pairs.FIELD_NAMES[:-4]) & set(word_meanings.FIELD_NAMES)
    for pair in variant_pairs.load_pairs():
        assert len(pair.fields()) == len(variant_pairs.FIELD_NAMES)


def test_a_pair_carries_the_meaning_of_its_deck_and_headword():
    pair = _pair("Particles", "пусть / пускай")
    meanings = {("Particles", "пусть / пускай"): MEANING}

    fields = pair.fields(meanings=meanings)

    assert fields[-4:] == MEANING.fields()
    assert fields[:-4] == pair.fields(meanings={})[:-4]
    other = _pair("Conjunctions", "пусть / пускай")
    assert other.fields(meanings=meanings)[-4:] == BLANK


@pytest.mark.parametrize(
    "key", [("Prepositions", "в"), ("Particles", "в / во"), ("Prepositions", "во")]
)
def test_a_pair_ignores_a_meaning_under_another_key(key):
    fields = _pair("Prepositions", "в / во").fields(meanings={key: MEANING})

    assert fields[-4:] == BLANK


def test_pair_default_meanings_are_looked_up_when_none_is_passed(monkeypatch):
    pair = _pair("Prepositions", "в / во")
    guid = pair.guid
    table = {("Prepositions", "в / во"): MEANING}
    monkeypatch.setattr(word_meanings, "default_meanings", lambda: table)

    assert pair.fields()[-4:] == MEANING.fields()
    assert pair.fields(meanings={})[-4:] == BLANK
    assert pair.guid == guid


def test_every_pair_carries_its_shipped_meaning_or_four_blanks():
    shipped = word_meanings.default_meanings()
    for pair in variant_pairs.load_pairs():
        expected = shipped.get((pair.deck_leaf, pair.headword))
        assert pair.fields()[-4:] == (expected.fields() if expected else BLANK)
