import re
import subprocess
import sys

import pytest

from anki_tools.grammar_deck import DATA_PATH, parse_rows
from anki_tools.grammar_endings import (
    ALPHABET_FILES,
    ENDING_TAG,
    SPOKEN_BY_AUDIO_WORD,
    SPOKEN_ENDINGS,
    alphabet_file,
    displayed_ending,
    ending_audio_word,
    ending_slot,
    ending_tokens,
)

EXPECTED_TOKENS = {
    "things: no change / people & animals: -а (same as Genitive)": ("а",),
    "things: no change / people & animals: -я (same as Genitive)": ("я",),
    "things: no change / people & animals: same as Genitive, -ов or no ending": ("ов",),
    "things: no change / people & animals: same as Genitive, -ей, -ев or -ь": (
        "ей",
        "ев",
        "ь",
    ),
    "things: no change / people & animals: -ого (same as Genitive)": ("ого",),
    "things: no change / people & animals: -его (same as Genitive)": ("его",),
    "things: no change / people & animals: -ых (same as Genitive)": ("ых",),
    "things: no change / people & animals: -их (same as Genitive)": ("их",),
    "no change": (),
    "-а": ("а",),
    "-я": ("я",),
    "-ы": ("ы",),
    "-и": ("и",),
    "-у": ("у",),
    "-ю": ("ю",),
    "-е": ("е",),
    "-е / -и (for -ь)": ("е", "и"),
    "-ю / no change (for -ь)": ("ю",),
    "-ом": ("ом",),
    "-ем / -ём (stressed)": ("ем", "ём"),
    "-ой": ("ой",),
    "-ей / -ью (for -ь)": ("ей", "ью"),
    "-ем": ("ем",),
    "-ы (-и after к, г, х, ж, ш, ч, щ)": ("ы", "и"),
    "-ов (masculine) / no ending (feminine)": ("ов",),
    "-ей (for -ь) / -ев (for -й) / -ь (for -я)": ("ей", "ев", "ь"),
    "no ending": (),
    "-ей / -ий (for -ие)": ("ей", "ий"),
    "-ам": ("ам",),
    "-ям": ("ям",),
    "= Nominative": (),
    "-ами": ("ами",),
    "-ями": ("ями",),
    "-ах": ("ах",),
    "-ях": ("ях",),
    "-ая": ("ая",),
    "-яя": ("яя",),
    "-ое": ("ое",),
    "-ее": ("ее",),
    "-ые": ("ые",),
    "-ие": ("ие",),
    "-ого": ("ого",),
    "-его": ("его",),
    "-ей": ("ей",),
    "-ых": ("ых",),
    "-их": ("их",),
    "-ому": ("ому",),
    "-ему": ("ему",),
    "-ым": ("ым",),
    "-им": ("им",),
    "-ую": ("ую",),
    "-юю": ("юю",),
    "-ыми": ("ыми",),
    "-ими": ("ими",),
    "-то": ("то",),
    "-нибудь": ("нибудь",),
    "-ка": ("ка",),
    "-ешь": ("ешь",),
    "-ет": ("ет",),
    "-ете": ("ете",),
    "-ют": ("ют",),
    "-ишь": ("ишь",),
    "-ит": ("ит",),
    "-ите": ("ите",),
    "-ят": ("ят",),
    "-л": ("л",),
    "-ла": ("ла",),
    "-ло": ("ло",),
    "-ли": ("ли",),
    "-й": ("й",),
    "-ь": ("ь",),
    "ты form + -те": ("те",),
    "-ся": ("ся",),
    "-сь": ("сь",),
    "бу́ду + infinitive": (),
    "-ю (same endings as the present tense)": ("ю",),
}

F1 = (
    "ах",
    "ев",
    "ей",
    "ет",
    "ий",
    "им",
    "ит",
    "ите",
    "их",
    "ка",
    "ли",
    "ое",
    "ой",
    "ом",
    "ся",
    "те",
    "ют",
    "юю",
    "ями",
    "яя",
    "ём",
)
M2 = (
    "ам",
    "ами",
    "ая",
    "его",
    "ее",
    "ем",
    "ему",
    "ете",
    "ешь",
    "ие",
    "ими",
    "ишь",
    "ла",
    "ло",
    "нибудь",
    "ов",
    "ого",
    "ому",
    "сь",
    "то",
    "ую",
    "ые",
    "ым",
    "ыми",
    "ых",
    "ью",
    "ям",
    "ят",
    "ях",
)
NO_TOKENS = (
    "no change",
    "no ending",
    "= Nominative",
    "бу́ду + infinitive",
)


def _targets():
    return list(dict.fromkeys(row.target for row in parse_rows(DATA_PATH)))


def test_every_distinct_target_maps_to_its_endings():
    assert {t: ending_tokens(t) for t in _targets()} == EXPECTED_TOKENS


def test_token_counts():
    rows = parse_rows(DATA_PATH)
    tokens = {t for row in rows for t in ending_tokens(row.target)}
    assert len(rows) == 135
    assert len(_targets()) == 76
    assert sum(1 for row in rows if ending_tokens(row.target)) == 118
    assert len({t for t in tokens if len(t) == 1}) == 10
    assert len({t for t in tokens if len(t) > 1}) == 50


@pytest.mark.parametrize("target", NO_TOKENS)
def test_non_ending_text_gets_no_token(target):
    assert ending_tokens(target) == ()


@pytest.mark.parametrize(
    "target, expected",
    [
        ("-е / -и (for -ь)", ("е", "и")),
        ("-ей (for -ь) / -ев (for -й) / -ь (for -я)", ("ей", "ев", "ь")),
        ("-ы (-и after к, г, х, ж, ш, ч, щ)", ("ы", "и")),
        ("ты form + -те", ("те",)),
    ],
)
def test_for_parentheticals_are_excluded(target, expected):
    assert ending_tokens(target) == expected


@pytest.mark.parametrize(
    "letter, filename",
    [("а", "Аа.mp3"), ("й", "Йй.mp3"), ("ы", "Ы.mp3"), ("ь", "Ь.mp3"), ("ъ", "Ъ.mp3")],
)
def test_alphabet_file(letter, filename):
    assert alphabet_file(letter) == filename


def test_alphabet_files_are_the_33_letters():
    assert len(ALPHABET_FILES) == 33
    assert "Йй.mp3" in ALPHABET_FILES and "Ёё.mp3" in ALPHABET_FILES


def test_every_single_letter_token_has_an_alphabet_clip():
    letters = {t for tokens in EXPECTED_TOKENS.values() for t in tokens if len(t) == 1}
    assert len(letters) == 10
    assert all(alphabet_file(t) in ALPHABET_FILES for t in letters)


def test_alphabet_file_rejects_a_non_letter():
    with pytest.raises(ValueError):
        alphabet_file("w")


def test_ending_slot_pins_the_voice_of_every_ending():
    assert len(F1) == 21 and len(M2) == 29
    assert all(ending_slot(e) == "f1" for e in F1)
    assert all(ending_slot(e) == "m2" for e in M2)


def test_ending_slot_is_stable_across_processes():
    code = (
        "from anki_tools.grammar_endings import ending_slot;"
        "print(''.join(ending_slot(e) for e in ('ого', 'его', 'ом', 'ём')))"
    )
    outputs = {
        subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, check=True
        ).stdout.strip()
        for _ in range(2)
    }
    assert outputs == {"m2m2f1f1"}


def test_ending_audio_word():
    assert ENDING_TAG == "окончание"
    assert ending_audio_word("ого") == "ого-окончание"
    assert ending_audio_word("о́го") == "ого-окончание"


def test_spoken_endings_cover_exactly_the_multi_letter_tokens():
    assert set(SPOKEN_ENDINGS) == set(F1) | set(M2)
    assert SPOKEN_ENDINGS["ого"] == "а́ва"
    assert not any("о" in s for s in SPOKEN_ENDINGS.values())
    assert SPOKEN_ENDINGS["его"] == "е́ва"
    for spoken in SPOKEN_ENDINGS.values():
        assert re.fullmatch("[а-яё́]+", spoken)
        assert ENDING_TAG not in spoken


def test_spoken_by_audio_word_is_keyed_by_audio_word():
    assert SPOKEN_BY_AUDIO_WORD == {
        ending_audio_word(e): s for e, s in SPOKEN_ENDINGS.items()
    }


@pytest.mark.parametrize(
    "ending, shown",
    [
        ("ого", "о\u0301го"),
        ("его", "е\u0301го"),
        ("ые", "ы\u0301е"),
        ("ью", "ью\u0301"),
        ("ём", "ём"),
        ("ами", "а\u0301ми"),
        ("то", "то"),
        ("ка", "ка"),
        ("ся", "ся"),
        ("сь", "сь"),
        ("нибудь", "нибудь"),
        ("а", "а"),
    ],
)
def test_displayed_ending(ending, shown):
    assert displayed_ending(ending) == shown


def test_displayed_ending_only_adds_a_stress_mark():
    for ending in SPOKEN_ENDINGS:
        assert displayed_ending(ending).replace("\u0301", "") == ending
        assert displayed_ending(ending).count("\u0301") <= 1
