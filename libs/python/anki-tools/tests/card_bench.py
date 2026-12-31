"""Every note type rendered into one scratch collection, and the data steering
the duplicate check over it.

- STRUCTURAL: what the check never compares.
- ALLOWED: note-level pairs that overlap by approved decision or because one
  segment elaborates the other. Each carries its reason.
- OPEN: real repeats not yet resolved.
"""

import os
import re
import sqlite3
from pathlib import Path

from anki.collection import Collection

from anki_tools import (
    card_audio,
    case_pill,
    distinction,
    examples_field,
    immutable_words,
    immutable_words_plan,
    meaning_block,
    mutable_words,
    mutable_words_plan,
    phrase_words,
    prompt_hint,
    variant_pairs,
    word_meanings,
)
from anki_tools import card_dedup as dedup
from anki_tools.audio_naming import strip_stress

PACKAGE = Path(__file__).resolve().parents[1]
VOCAB_DIR = PACKAGE / "anki_tools" / "data" / "russian-vocabulary"
WORD_LIST = PACKAGE / "tests" / "data" / "source-word-list.md"

STRUCTURAL = dedup.Exemptions(
    ignored_labels=frozenset(phrase_words.INFLECTION_FIELDS),
    equal_skip_kinds=frozenset({dedup.HEADWORD, dedup.LABEL, dedup.EXAMPLES}),
    equal_skip_labels=frozenset({"Stem Type"}),
    equal_skip_kind_pairs=frozenset(
        {
            (dedup.SENSE, dedup.SENSE),
            (dedup.PAREN, dedup.PAREN),
            (dedup.USE_CASE, dedup.USE_CASE),
            (dedup.SENSE, dedup.USE_ENGLISH),
        }
    ),
    stopwords=frozenset(
        "a an the to of or and for in on at by with as be is it its s".split()
    ),
)

STRUCTURAL_REASONS = {
    "headword/label/examples kinds are never compared for equality": (
        "a headword is the question, a label names a row, examples quote usage"
    ),
    "inflection cells (phrase_words.INFLECTION_FIELDS) are dropped entirely": (
        "forms legitimately coincide (Plural == Genitive Sg) "
        "and are filled concurrently"
    ),
    "Stem Type is not compared for equality": (
        "'hard' there is a grammar class, not the gloss 'hard'"
    ),
    "sense/sense and paren/paren pairs inside one gloss are not compared": (
        "two senses may share a head word or qualifier: 'take (exam) / pass (exam)'"
    ),
    "two uses may govern the same case": "the pill marks which use takes it",
    "a use may translate as one of the senses": (
        "the sense list and the use list answer different questions"
    ),
    "stop words are ignored when comparing content words": (
        "grammar words carry no information"
    ),
}

_ELABORATES = (
    "the longer segment adds content beyond the short label, "
    "so the label is not the same information"
)
_CATEGORY_LABEL = "Category is a classification label"
_RUSSIAN_LABEL = "Russian-side look-alike label, approved 2026-11-24"
_POS_LABEL = "Russian-side part-of-speech label, requested 2026-11-26"


def _contained(name, headword, short, long):
    return (name, headword, dedup.RULE_CONTAINED, (short, long))


def _category(headword, text):
    return ("Mutable Nouns", headword, dedup.RULE_EQUAL, (text, text))


ALLOWED = {
    **dict.fromkeys(
        [
            _contained(
                "Immutable Words",
                "лишь",
                "bookish",
                "similar to только but more bookish and less flexible",
            ),
            _contained(
                "Immutable Words",
                "просто",
                "plays it down",
                "plays it down it s just that",
            ),
            _contained(
                "Immutable Words",
                "здравствуйте",
                "formal",
                "formal plural greeting lit imperative be healthy",
            ),
            _contained(
                "Immutable Words",
                "правда",
                "asserts the whole clause",
                "asserts the truth of the whole clause not the manner of the verb",
            ),
            _contained(
                "Immutable Words",
                "привет",
                "informal",
                "informal only do not use with strangers or superiors",
            ),
            _contained(
                "Mutable Adjectives",
                "жаркий",
                "weather",
                "weather climate горячии hot to the touch",
            ),
            _contained(
                "Mutable Adjectives",
                "горячий",
                "to the touch",
                "hot to the touch жаркии hot weather",
            ),
            _contained(
                "Mutable Verbs",
                "приходиться",
                "impersonal",
                "irregular impersonal used only in 3sg neutral "
                "придется пришлось and the infinitive",
            ),
        ],
        _ELABORATES,
    ),
    **dict.fromkeys(
        [
            _category(headword, text)
            for headword, text in (
                ("время", "time"),
                ("пора", "time"),
                ("конфликт", "conflict"),
                ("люди", "people"),
                ("семья", "family"),
                ("тело", "body"),
                ("здоровье", "health"),
                ("раз", "time"),
            )
        ],
        _CATEGORY_LABEL,
    ),
    _contained(
        "Mutable Numerals",
        "тысяча",
        "numeral",
        "declines and is counted like a feminine noun not a true numeral "
        "a thousand of x genitive plural of x",
    ): _POS_LABEL,
    **dict.fromkeys(
        [
            _contained(
                "Mutable Pronouns",
                "его",
                "possessive",
                "possessive 3rd sg m n indeclinable",
            ),
            _contained(
                "Mutable Pronouns",
                "её",
                "possessive",
                "possessive 3rd sg f indeclinable",
            ),
            _contained(
                "Mutable Pronouns",
                "их",
                "possessive",
                "possessive 3rd pl indeclinable",
            ),
            _contained(
                "Mutable Pronouns",
                "самый",
                "superlative",
                "forms the analytic superlative with an adjective "
                "самыи большои the biggest",
            ),
        ],
        _RUSSIAN_LABEL,
    ),
}

OPEN: dict = {}


def violation_key(name, headword, violation):
    return (
        name,
        headword,
        violation.rule,
        tuple(dedup.normalize(text) for text in violation.texts),
    )


def as_the_card_script_shows(html):
    """The form hint and form English the card scripts pick, applied to raw HTML."""
    word = re.search(r'<span id="russian">(.*?)</span>', html, re.S)
    if word:
        spelling = strip_stress(word.group(1)).strip()

        def narrow(match):
            hint = distinction.hint_for(match.group(2), spelling)
            return match.group(1) + (f"({hint})" if hint else "")

        html = re.sub(
            r'(<span id="russian-distinction">)\(([^()<]*:[^()<]*)\)', narrow, html
        )
    if "<span data-form-en>" in html:
        html = re.sub(r"<span data-base-en>.*?</span>", "", html, flags=re.S)
    return html


def note_type_label(note_type_name):
    return note_type_name.removeprefix("Russian - ").removesuffix(" (Ellis Version)")


def use_row(name, english, case=""):
    pill = (
        f'<span class="case-pill case-{case_pill.case_slug(case)}">{case}</span>'
        if case
        else ""
    )
    return (
        f'<div class="use-row"><span class="use-name">{name}</span>'
        f'<span class="use-english">{english}</span>{pill}</div>'
    )


def meaning_values(core_idea, uses, watch_out=""):
    """The four fields from `(name, english, case, russian, english)` uses."""
    rows = [use_row(*use[:3]) for use in uses]
    several = len(uses) > 1
    return dict(
        zip(
            word_meanings.FIELD_NAMES,
            (
                core_idea,
                "".join(rows) if several else "",
                "".join(
                    f'<div class="use-block">{row if several else ""}'
                    f'<div class="use-ru">{use[3]}</div>'
                    f'<div class="use-en">{use[4]}</div></div>'
                    for row, use in zip(rows, uses)
                ),
                watch_out,
            ),
            strict=True,
        )
    )


VED_TRANSLATION = "you see / after all"
VED_CUE = "asserting a known fact"
VED_CORE_IDEA = "Reminds someone of a thing they already know, to back up your point"
VED_USES = (
    ("Backing up a reason", "after all", "", "Он ведь уста́л.", "He is tired."),
    (
        "Reminding, with a little reproach",
        "remember? / you know",
        "",
        "Ведь я знал.",
        "I did know.",
    ),
    ("Checking what you both assume", "right?", "", "Ты ведь тут?", "You're here?"),
)

_SOURCE_FIELDS = [
    "Russian",
    "Translation",
    "Pronunciation",
    "Part of Speech",
    "Audio",
    "Additional Info",
]
_DETAILS = (
    '<div id="additional-info">{{Additional Info}}</div>\n'
    "<script>\n"
    "function addTitle(id, title) {\n"
    "  var el = document.getElementById(id);\n"
    "  if (el && el.innerText) {\n"
    '    el.innerHTML = \'<div class="title">\' + title + "</div>" +\n'
    '      \'<div class="body">\' + el.innerHTML + "</div>";\n'
    "  }\n"
    "}\n"
    'addTitle("additional-info", "&#9432;");\n'
    "</script>"
)
_CARD1_QFMT = (
    '<div id="deck-header"></div>\n<div id="part-of-speech">{{Part of Speech}}</div>\n'
    '<div id="audio">{{Audio}}</div>\n<div id="russian">{{Russian}}</div>'
)
_CARD1_AFMT = (
    '{{FrontSide}}\n<hr id=answer>\n<div id="back">\n'
    '<div id="translation">{{Translation}}</div>\n'
    "{{Pronunciation}}\n" + _DETAILS + "\n</div>"
)
_CARD2_QFMT = '<div id="translation">{{Translation}}</div>'
_CARD2_AFMT = (
    '{{FrontSide}}\n<hr id=answer>\n<div id="back">\n'
    '<div id="part-of-speech">{{Part of Speech}}</div>\n'
    '<div id="audio">{{Audio}}</div>\n'
    '<div id="russian">{{Russian}}</div>\n' + _DETAILS + "\n</div>"
)
_CARD_CSS = (
    ".card { font-family: arial; font-size: 22px; text-align: center; "
    "color: black; background-color: white; }"
)


def _make_source(path):
    col = Collection(path)
    try:
        note_type = col.models.new("Fixture Source ")
        for name in _SOURCE_FIELDS:
            note_type["flds"].append(col.models.new_field(name))
        for name, qfmt, afmt in (
            ("Card 1", _CARD1_QFMT, _CARD1_AFMT),
            ("Card 2", _CARD2_QFMT, _CARD2_AFMT),
        ):
            template = col.models.new_template(name)
            template["qfmt"], template["afmt"] = qfmt, afmt
            note_type["tmpls"].append(template)
        note_type["css"] = _CARD_CSS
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
                (immutable_words.SOURCE_NOTETYPE_ID, natural_id),
            )
        conn.commit()
    finally:
        conn.close()


def _pair_css():
    return "\n\n".join(
        [
            _CARD_CSS,
            card_audio.AUDIO_BUTTON_CSS,
            examples_field.EXAMPLES_CSS,
            prompt_hint.PROMPT_HINT_CSS,
            case_pill.CASE_PILL_CSS,
            variant_pairs.PAIR_CSS,
        ]
    )


def _make_pair_note_type(col):
    note_type = col.models.new(variant_pairs.NOTE_TYPE_NAME)
    for name in variant_pairs.FIELD_NAMES:
        note_type["flds"].append(col.models.new_field(name))
    for name in variant_pairs.TEMPLATE_NAMES:
        template = col.models.new_template(name)
        template["qfmt"], template["afmt"] = variant_pairs.TEMPLATES[name]
        note_type["tmpls"].append(template)
    note_type["css"] = _pair_css()
    return col.models.get(col.models.add_dict(note_type).id)


def without_meaning_layout(col, note_type):
    """Save the note type as it stood before the meaning fields and blocks."""
    for field in list(note_type["flds"]):
        if field["name"] in word_meanings.FIELD_NAMES:
            col.models.remove_field(note_type, field)
    for template in note_type["tmpls"]:
        for side in ("qfmt", "afmt"):
            template[side] = meaning_block.remove_meaning_blocks(template[side])
    note_type["css"] = meaning_block.remove_meaning_css(note_type["css"])
    col.models.update_dict(note_type)
    return col.models.get(note_type["id"])


class Bench:
    """The Immutable note type, the six Mutable ones and the Variant Pairs one."""

    def __init__(self, directory):
        source_path = os.path.join(directory, "source.anki2")
        _make_source(source_path)
        source = Collection(source_path)
        self.path = os.path.join(directory, "build.anki2")
        self.col = Collection(self.path)
        try:
            self.immutable = immutable_words.clone_note_type(
                source, self.col, immutable_words.NEW_NOTE_TYPE_NAME
            )
            self.mutable = mutable_words.build_note_types(source, self.col)
        finally:
            source.close()
        self.pair = _make_pair_note_type(self.col)
        self.deck = self.col.decks.id("Dedup", create=True)

    def close(self):
        self.col.close()

    def _add(self, note_type, guid, values):
        note = self.col.new_note(note_type)
        note.guid = guid
        names = [field["name"] for field in note_type["flds"]]
        for name, value in values.items():
            if name in names:
                note[name] = value
        self.col.add_note(note, self.deck)
        return note

    def add_immutable(self, row, overrides=None):
        values = dict(zip(immutable_words_plan.FIELD_NAMES, row.fields()))
        values.update(overrides or {})
        return self._add(self.immutable, row.guid, values)

    def add_pair(self, pair, overrides=None):
        values = dict(zip(variant_pairs.FIELD_NAMES, pair.fields(), strict=True))
        values.update(overrides or {})
        return self._add(self.pair, pair.guid, values)

    def add_all_current(self):
        for row in current_immutable_rows():
            self.add_immutable(row)
        for pair in variant_pairs.load_pairs():
            self.add_pair(pair)
        mutable_words.build_deck_tree(self.col, current_mutable_rows(), self.mutable)

    def sides(self):
        out = []
        for note_id in self.col.find_notes(""):
            note = self.col.get_note(note_id)
            name = note_type_label(note.note_type()["name"])
            headword = strip_stress(re.sub(r"<[^>]*>", "", note.fields[0])).strip()
            for card in note.cards():
                output = card.render_output()
                for side, html in (
                    ("q", output.question_text),
                    ("a", output.answer_text),
                ):
                    html = as_the_card_script_shows(html)
                    out.append((name, headword, f"card{card.ord + 1}/{side}", html))
        return out


def current_immutable_rows():
    return immutable_words_plan.parse_word_list(WORD_LIST.read_text(encoding="utf-8"))


def current_mutable_rows():
    return {
        "Nouns": mutable_words_plan.parse_nouns(str(VOCAB_DIR / "nouns.tsv")),
        "Verbs": mutable_words_plan.parse_verbs(str(VOCAB_DIR / "verbs.tsv")),
        "Adjectives": mutable_words_plan.parse_adjectives(
            str(VOCAB_DIR / "adjectives.tsv")
        ),
        "Adverbs": mutable_words_plan.parse_adverbs(str(VOCAB_DIR / "adverbs.tsv")),
        "Pronouns": mutable_words_plan.parse_pronouns(str(VOCAB_DIR / "pronouns.tsv")),
        "Numerals": mutable_words_plan.parse_numerals(str(VOCAB_DIR / "numerals.tsv")),
    }
