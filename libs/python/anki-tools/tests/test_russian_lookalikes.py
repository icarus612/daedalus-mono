import unicodedata
from collections import defaultdict
from pathlib import Path

from anki_tools import immutable_words_plan, mutable_words_plan, variant_pairs
from anki_tools.distinction import (
    PRONOUN_RUSSIAN_DISTINCTIONS,
    RUSSIAN_FIELD,
    SUSPENDED_FORM_PRONOUNS,
    hint_for,
)

VOCAB = Path(mutable_words_plan.__file__).parent / "data" / "russian-vocabulary"
SOURCE = Path(__file__).parent / "data" / "source-word-list.md"
MUTABLE = {
    "Nouns": (mutable_words_plan.parse_nouns, "nouns.tsv", ("Russian",)),
    "Verbs": (
        mutable_words_plan.parse_verbs,
        "verbs.tsv",
        ("Imperfective", "Perfective"),
    ),
    "Adjectives": (
        mutable_words_plan.parse_adjectives,
        "adjectives.tsv",
        ("Russian (m)",),
    ),
    "Adverbs": (mutable_words_plan.parse_adverbs, "adverbs.tsv", ("Adverb",)),
    "Pronouns": (mutable_words_plan.parse_pronouns, "pronouns.tsv", ("Russian",)),
    "Numerals": (mutable_words_plan.parse_numerals, "numerals.tsv", ("Russian",)),
}


def _bare(text: str) -> str:
    text = unicodedata.normalize("NFD", text).replace("́", "")
    return unicodedata.normalize("NFC", text).strip().lower()


def _shown_spellings() -> dict[str, dict[str, str]]:
    """spelling -> {note key: Russian Distinction} for every word a card shows."""
    seen: dict[str, dict[str, str]] = defaultdict(dict)
    immutable_fields = immutable_words_plan.FIELD_NAMES
    for row in immutable_words_plan.parse_word_list(SOURCE.read_text("utf-8")):
        values = dict(zip(immutable_fields, row.fields(), strict=True))
        seen[_bare(values["Russian"])][row.guid] = values[RUSSIAN_FIELD]
    for pair in variant_pairs.load_pairs():
        key = f"pair:{pair.deck_leaf}:{pair.russian}"
        for word in (pair.russian, pair.variant):
            seen[_bare(word)][key] = pair.russian_distinction
    for sheet, (parse, name, prompts) in MUTABLE.items():
        names = mutable_words_plan.FIELD_NAMES[sheet]
        for row in parse(str(VOCAB / name)):
            values = dict(zip(names, row.fields(), strict=True))
            words = [values[f] for f in prompts if values[f].strip() not in ("", "—")]
            if sheet == "Pronouns" and row.russian not in SUSPENDED_FORM_PRONOUNS:
                words += [form.text for form in row.forms()]
            for word in words:
                seen[_bare(word)][row.guid] = hint_for(
                    values[RUSSIAN_FIELD], _bare(word)
                )
    return seen


def test_shared_russian_spellings_carry_distinct_labels() -> None:
    bad = []
    for word, notes in _shown_spellings().items():
        if len(notes) < 2:
            continue
        labels = list(notes.values())
        unlabelled = labels.count("")
        named = [label for label in labels if label]
        if unlabelled > 1 or len(set(named)) != len(named):
            bad.append((word, sorted(labels)))
    assert not bad, bad


def test_the_check_sees_pronoun_forms_and_pair_variants() -> None:
    seen = _shown_spellings()
    assert len(seen["во"]) == 2
    assert len(seen["самого"]) == 2
    assert sorted(seen["ним"].values()) == ["plural", "singular"]


def _pronoun_hints() -> dict[tuple[str, str], str]:
    names = mutable_words_plan.FIELD_NAMES["Pronouns"]
    hints = {}
    for row in mutable_words_plan.parse_pronouns(str(VOCAB / "pronouns.tsv")):
        value = dict(zip(names, row.fields(), strict=True))[RUSSIAN_FIELD]
        headword = row.fields()[0]
        for word in (headword, *(form.text for form in row.forms())):
            hint = hint_for(value, _bare(word))
            if hint:
                hints[row.russian, _bare(word)] = hint
    return hints


def test_pronoun_hints_sit_only_on_spellings_another_card_shows() -> None:
    seen = _shown_spellings()
    hints = _pronoun_hints()
    assert len(hints) == 23
    assert [key for key in hints if len(seen[key[1]]) < 2] == []


def test_every_stored_pronoun_hint_names_a_spelling_of_its_own_note() -> None:
    stored = {
        (headword, spelling): hint
        for headword, entry in PRONOUN_RUSSIAN_DISTINCTIONS.items()
        for spelling, hint in entry.items()
    }
    assert _pronoun_hints() == stored


RUN_SPELLINGS = (
    "больной",
    "взрослый",
    "военный",
    "заключённый",
    "зло",
    "знакомый",
    "печь",
    "пора",
    "раненый",
    "русский",
    "святой",
    "стать",
    "тепло",
    "том",
    "тысяча",
    "учёный",
)


def _unlabelled(seen: dict[str, dict[str, str]], spellings) -> list[str]:
    return [
        word for word in spellings if len(seen[word]) < 2 or "" in seen[word].values()
    ]


def test_every_same_spelling_pair_of_the_nouns_run_is_labelled_on_both_sides() -> None:
    assert _unlabelled(_shown_spellings(), RUN_SPELLINGS) == []


def test_the_labelled_both_sides_check_fails_on_an_unlabelled_pair() -> None:
    seeded = {"зло": {"a": "noun", "b": ""}, "тепло": {"a": "noun", "b": "adverb"}}
    assert _unlabelled(seeded, ["зло", "тепло"]) == ["зло"]
