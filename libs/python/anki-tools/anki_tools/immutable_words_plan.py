"""Pure core for `anki-immutable-words`.

Turns the Russian invariable-words source document into the note rows and deck
names that make up `Languages::Russian::3. Immutable Words`, and derives the new
note type's templates from an existing one. Everything here is plain text and
data manipulation - no Anki imports, no collection access, no filesystem access.
`anki_tools/immutable_words.py` is the only caller and owns all Anki plumbing.

The run this serves is create-only: nothing here matches against, moves, or
otherwise reads existing notes. Each source row becomes exactly one new note.

Also covers the audio-playback rewrite: Anki's backend autoplays every
`[sound:...]` tag found in a field, all of them, in document order, before any
template JavaScript runs - so a field holding three `[sound:...]` tags plays
all three back to back and template JS cannot suppress or reorder that queue.
To get "one of three recordings, chosen at random, per render" the `Audio`
field instead holds a plain-text, comma/newline-separated list of bare media
filenames (never `[sound:...]` tags), and `rewrite_audio_playback` rewrites the
template side that renders that field so its own JavaScript does the picking
and playing.
"""

import csv
import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from anki_tools import card_audio, case_field, case_pill, distinction, word_meanings
from anki_tools.anki_identity import guid_for_row
from anki_tools.audio_naming import (
    SLOTS,
    audio_field_value,
    build_filename,
    stressed_headword,
    strip_qualifier,
)
from anki_tools.stressed_field import RUSSIAN_STRESSED, headword_pair

# Deck the four part-of-speech subdecks hang off. The `2. ` prefix is the user's
# choice; they renumber the sibling Russian decks themselves.
DECK_ROOT = "Languages::Russian::3. Immutable Words"

STRESS_PATH = (
    Path(__file__).parent / "data" / "russian-vocabulary" / "immutable-stress.tsv"
)

# Source-document section heading (the English part, before the Russian gloss)
# -> the subdeck leaf name. Order here is the document's order and fixes the
# `a.`/`b.`/`c.`/`d.` prefixes below. Names are plural by explicit instruction.
SUBDECK_LEAVES = {
    "Prepositions": "Prepositions",
    "Conjunctions": "Conjunctions",
    "Particles": "Particles & Interjections",
    "Indeclinable Nouns": "Indeclinable Nouns",
    "Base Adverbs": "Base Adverbs",
}

# Field order of the note type, cloned from the source note type. `Part of
# Speech` is still populated (it is useful in the browser's search) but is no
# longer rendered on either side of the card - the deck name carries it instead.
# Words that are two parts of speech at once (`как`, `когда`, `пока`, ...) are
# told apart by `Russian Distinction`; `Russian` itself holds the bare word and
# `Russian Stressed` the same word with its stress marks, which the card shows.
FIELD_NAMES = (
    "Russian",
    RUSSIAN_STRESSED,
    "Translation",
    "Pronunciation",
    "Part of Speech",
    "Audio",
    "Additional Info",
    "Examples",
    "Case",
    "Russian Distinction",
    "English Distinction",
    *word_meanings.FIELD_NAMES,
)

# The singular part-of-speech value written into the `Part of Speech` field,
# keyed by the same section heading as SUBDECK_LEAVES.
POS_FIELD_VALUE = {
    "Prepositions": "preposition",
    "Conjunctions": "conjunction",
    "Particles": "particle",
    "Indeclinable Nouns": "indeclinable noun",
    "Base Adverbs": "adverb",
}

# `| rank | russian | english |` plus optional info and examples cells; `*?`
# so a present-but-empty cell matches.
_TABLE_ROW = re.compile(
    r"^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|"
    r"(?:\s*([^|]*?)\s*\|)?(?:\s*([^|]*?)\s*\|)?\s*$",
    re.M,
)

# Info-cell values that mean "no additional info". A markdown table cell
# cannot be left visually blank without the row looking broken, so the
# document writes a dash -- and a dash must render as NOTHING on the card,
# never as a literal "-" sitting next to the info icon. Covers the em dash
# the document actually uses plus the en dash and ASCII hyphens, since all
# four are things a human editing this table will plausibly type.
_EMPTY_INFO = {"", "—", "–", "-", "--"}

# A `### Heading` section break in the source document.
_SECTION = re.compile(r"^###\s+(.+?)\s*$", re.M)

# The one element both templates use to show the part of speech. Matched
# tolerantly (any attribute order, any inner whitespace) because it is being
# removed from a hand-written template, not from generated markup.
_POS_DIV = re.compile(
    r"^[ \t]*<div[^>]*\bid=[\"']part-of-speech[\"'][^>]*>.*?</div>[ \t]*\r?\n?",
    re.M | re.S,
)

# The element both audio-rendering template sides use. Matched with the same
# tolerance as _POS_DIV: any attribute order, any inner whitespace, since it
# too comes from hand-written markup.
_AUDIO_DIV = re.compile(
    r"^[ \t]*<div[^>]*\bid=[\"']audio[\"'][^>]*>\s*\{\{Audio\}\}\s*</div>[ \t]*\r?\n?",
    re.M | re.S,
)

# Rows that combine two NON-interchangeable words into one source-document
# row split into their own separate cards. Keyed by the exact `.russian`
# text of the raw parsed row. Each entry is a list of (russian, english)
# replacement (russian, english, examples) triples -- one row in, N rows out,
# same `pos`.
#
# "словно / будто" -> ONE new row, "словно" alone. "будто" is NOT created
# here: it already exists as its own row, Particles rank 28.
#
# "тоже / также" -> TWO new rows: neither word appears anywhere else in
# the source document (verified against the real 151-row raw list).
ROW_SPLITS: dict[str, list[tuple[str, str, str]]] = {
    "словно / будто": [
        ("словно", "as if / like", ""),
    ],
    "тоже / также": [
        (
            "тоже",
            "also / too",
            "Я то́же иду́",
        ),
        (
            "также",
            "also / in addition",
            "Я та́кже купи́л хлеб",
        ),
    ],
}

# Per-row English overrides, keyed by `.russian` text. Empty: the document
# is now sole authority; a value here must never disagree with it.
TRANSLATION_OVERRIDES: dict[str, str] = {}


def _apply_row_transforms(rows: list["WordRow"]) -> list["WordRow"]:
    """Apply `ROW_SPLITS`/`TRANSLATION_OVERRIDES`, then renumber `rank`
    contiguously `1..N` within each `pos`, preserving document order.

    This keeps the existing invariant -- ranks within a section are exactly
    `1..count` with no gaps -- through the split, rather than dropping it.
    """
    expanded: list[WordRow] = []
    for row in rows:
        if row.russian in ROW_SPLITS:
            for split_russian, split_english, split_examples in ROW_SPLITS[row.russian]:
                expanded.append(
                    WordRow(
                        pos=row.pos,
                        rank=row.rank,
                        russian=split_russian,
                        english=split_english,
                        # Both halves of a split row inherit the original
                        # row's info cell -- the split separates two senses
                        # of one entry, so whatever context the document
                        # gave that entry applies to each half.
                        info=row.info,
                        examples=split_examples or row.examples,
                    )
                )
        elif row.russian in TRANSLATION_OVERRIDES:
            expanded.append(
                WordRow(
                    pos=row.pos,
                    rank=row.rank,
                    russian=row.russian,
                    english=TRANSLATION_OVERRIDES[row.russian],
                    info=row.info,
                    examples=row.examples,
                )
            )
        else:
            expanded.append(row)

    counters: dict[str, int] = {}
    renumbered: list[WordRow] = []
    for row in expanded:
        counters[row.pos] = counters.get(row.pos, 0) + 1
        renumbered.append(
            WordRow(
                pos=row.pos,
                rank=counters[row.pos],
                russian=row.russian,
                english=row.english,
                info=row.info,
                examples=row.examples,
            )
        )
    return renumbered


class SourceDocumentError(Exception):
    """The source document did not contain the expected four word-list sections."""


GUID_PINS: dict[tuple[str, str], str] = {
    ("Base Adverbs", "так (adverb)"): "p[f.<aMxja",
    ("Conjunctions", "чем (conjunction)"): "ekK$Z9-T+-",
    ("Conjunctions", "что (conjunction)"): "s-(vnZ$JU=",
    ("Particles", "всё (particle)"): "Lg%gNBJ$6m",
    ("Particles", "во (particle)"): "yl>Di.+#$H",
    ("Particles", "ничего (particle)"): "d:/Oppcf(9",
    ("Particles", "это (particle)"): "wl)uQ86OIg",
    ("Particles", "может быть"): "Jo$KcaRiTc",
    ("Base Adverbs", "надо (adverb)"): "QT*;XCgS!i",
    ("Base Adverbs", "пора (adverb)"): "QWHvqQ[-a~",
}


@dataclass(frozen=True)
class WordRow:
    pos: str  # section heading, e.g. "Prepositions" - a SUBDECK_LEAVES key
    rank: int  # the source table's rank column, kept for stable ordering
    russian: str  # the Russian text, verbatim from the document
    english: str  # the English gloss, verbatim from the document
    # The optional fourth column's text, verbatim from the document, already
    # normalized so a dash-only cell (see `_EMPTY_INFO`) arrives here as "".
    # Defaults to "" so the three-column sections -- and every caller that
    # builds a WordRow without one -- keep working unchanged.
    info: str = ""
    # The optional fifth column: standalone Russian usage examples, kept out of
    # `english` and `info`. A dash-only cell arrives here as "".
    examples: str = ""

    @property
    def deck(self) -> str:
        """Full `::` deck path this row's note belongs in."""
        return subdeck_name(self.pos)

    @property
    def guid(self) -> str:
        """This row's deterministic Anki note GUID -- see `guid_for_row`."""
        return GUID_PINS.get((self.pos, self.russian)) or guid_for_row(
            self.russian, self.pos
        )

    def fields(
        self,
        government: Mapping[str, case_field.CaseGovernment] | None = None,
        stress: Mapping[tuple[str, str], str] | None = None,
        meanings: Mapping[tuple[str, str], word_meanings.Meaning] | None = None,
    ) -> list[str]:
        """The field values, in FIELD_NAMES order.

        `Pronunciation` is left empty. `Additional Info` holds `self.info` --
        the source document's optional fourth column -- which the note type's
        templates already render on the answer side behind a grey info icon
        (`addTitle("additional-info", "&#9432;")`), exactly as the coding
        decks' note types do. `Examples` holds `self.examples`, rendered the same
        way beneath it. Empty for every row whose section has no fourth
        column, which is every section but Base Adverbs. `Audio` holds the
        four PREDICTED filenames (comma-separated, no spaces), derived from
        `self.russian` via the shared `audio_naming.build_filename` -- the same
        function `elevenlabs_tts.py` uses to name the files it actually writes,
        so the two agree byte-for-byte before any audio file exists, wrapped
        by `audio_naming.audio_field_value` in the one shape Anki's media scan
        counts and its autoplay ignores. `Case` and the per-line `Translation`
        tinting come from `government` (default: the packaged case-government
        TSV), keyed by this row's GUID.
        """
        if government is None:
            government = case_field.default_government()
        if stress is None:
            stress = default_stress()
        entry = government.get(self.guid)
        translation = (
            case_pill.tint_lines(self.english, entry.line_cases)
            if entry and entry.line_cases
            else self.english
        )
        audio_names = [build_filename(self.russian, slot) for slot in SLOTS]
        # `guid` still hashes the qualified text, so stripping here keeps GUIDs stable.
        return [
            *headword_pair(
                stressed_headword(
                    strip_qualifier(self.russian),
                    stress.get((self.pos, self.russian), ""),
                )
            ),
            translation,
            "",
            POS_FIELD_VALUE[self.pos],
            audio_field_value(audio_names),
            case_field.residual_info_for_row(self.pos, self.info),
            self.examples,
            case_field.case_value(government, self.guid),
            distinction.qualifier_of(self.russian),
            distinction.english_distinction(self.russian),
            *word_meanings.meaning_for(self.pos, self.russian, meanings).fields(),
        ]


def load_stress(path: Path | str = STRESS_PATH) -> dict[tuple[str, str], str]:
    """`(section, russian)` -> the stressed bare word, from `immutable-stress.tsv`."""
    with open(path, encoding="utf-8", newline="") as handle:
        return {
            (row["section"], row["russian"]): row[RUSSIAN_STRESSED]
            for row in csv.DictReader(handle, delimiter="\t")
        }


@lru_cache(maxsize=1)
def default_stress() -> dict[tuple[str, str], str]:
    """`load_stress()`, memoised -- callers must not mutate it."""
    return load_stress()


def subdeck_name(pos: str, root: str = DECK_ROOT) -> str:
    """Full deck path for a part of speech, e.g. `...::a. Prepositions`.

    The `<letter>. ` prefix is load-bearing, not decorative: both card templates
    build their header with `deckName.split(". ")[1]`, so a leaf without a
    `". "` in it renders as `Russian - undefined`.
    """
    if pos not in SUBDECK_LEAVES:
        raise SourceDocumentError(f"unknown part of speech: {pos!r}")
    letter = "abcdefghijklmnopqrstuvwxyz"[list(SUBDECK_LEAVES).index(pos)]
    return f"{root}::{letter}. {SUBDECK_LEAVES[pos]}"


def all_subdeck_names(root: str = DECK_ROOT) -> list[str]:
    """Every subdeck path, in document order."""
    return [subdeck_name(pos, root) for pos in SUBDECK_LEAVES]


def parse_word_list(text: str) -> list[WordRow]:
    """Parse Part 1 of the source document into rows, in document order.

    Only the four sections named in SUBDECK_LEAVES are read; Part 2 of the
    document (the text-to-speech add-on guide) has no tables and is ignored.
    """
    sections = list(_SECTION.finditer(text))
    if not sections:
        raise SourceDocumentError("no '### ' sections found in the source document")

    rows: list[WordRow] = []
    seen: set[str] = set()
    for i, match in enumerate(sections):
        # The English part of e.g. "Prepositions (Предлоги)".
        heading = match.group(1).split(" (")[0].strip()
        if heading not in SUBDECK_LEAVES:
            continue
        end = sections[i + 1].start() if i + 1 < len(sections) else len(text)
        body = text[match.end() : end]
        seen.add(heading)
        for rank, russian, english, info, examples in _TABLE_ROW.findall(body):
            # A three-column row yields "" for the optional group; a
            # dash-only cell means the same thing. Both collapse to "" here
            # so nothing downstream has to know which shape the row had.
            info = info.strip()
            examples = examples.strip()
            rows.append(
                WordRow(
                    pos=heading,
                    rank=int(rank),
                    russian=russian.strip(),
                    english=english.strip(),
                    info="" if info in _EMPTY_INFO else info,
                    examples="" if examples in _EMPTY_INFO else examples,
                )
            )

    missing = set(SUBDECK_LEAVES) - seen
    if missing:
        raise SourceDocumentError(
            f"source document is missing section(s): {sorted(missing)}"
        )
    if not rows:
        raise SourceDocumentError("source document sections contained no table rows")
    rows = _apply_row_transforms(rows)
    return rows


def strip_part_of_speech(template_html: str) -> str:
    """Remove the part-of-speech element from one side of a card template.

    Returns the template unchanged when it has no such element - Card 1's answer
    side and Card 2's question side legitimately don't. Idempotent: once removed,
    the pattern no longer matches, so a second pass is a no-op.
    """
    return _POS_DIV.sub("", template_html)


def rewrite_audio_playback(template_html: str) -> str:
    """Rewrite the `{{Audio}}`-rendering element into a JS-driven random player.

    Anki autoplays every `[sound:...]` tag in a field, in order, before any
    template JavaScript runs, so the `Audio` field can never hold `[sound:...]`
    tags if only one of several recordings should play. Instead the field holds
    a plain-text, comma/newline-separated list of bare media filenames, and this
    rewrite replaces the literal `<div id="audio">{{Audio}}</div>` block with:

    - the same `{{Audio}}` field reference, still present (so Anki still fills
      it in), but now wrapped in an element carrying the note type's own
      existing `.hidden` class (`display: none !important`) so it is never
      shown as raw text; and
    - a `<script>` block that reads that hidden text, splits it into filenames,
      degrades to doing nothing at all when the list is empty (a defensive
      fallback -- every note this lane creates now ships with `Audio`
      populated, but the script must not assume that), and otherwise picks
      a filename to play via an autoplaying `<audio>` element plus a visible
      replay `<button>`.

    The script defers its actual work one macrotask via `setTimeout(fn, 0)`:
    it runs at parse/DOM-insertion time, before any answer-side `#back`
    element that will ever exist for this render has actually been inserted,
    so a synchronous check could never see it. Once deferred,
    `document.getElementById("back")` reliably discriminates a pure
    question-side render (no `#back` exists yet) from any answer-side render
    (`#back` always exists by then).

    This discrimination matters because `afmt` always re-embeds the
    question side's rendered HTML -- script tag included -- via Anki's own
    `{{FrontSide}}` macro, so a template that places this div on the
    question side re-runs this very script a second time when the answer is
    shown. Without correction that second run would re-roll `Math.random()`
    and autoplay a different file than the one just heard. To prevent that,
    the chosen filename is stashed on `window.__immutableWordsAudioChoice`
    and, on an answer-side render, reused (without autoplaying it again)
    instead of re-rolled -- but ONLY when that stored choice is a member of
    *this* render's own file list. That membership check is the
    anti-staleness guard: without it, a template whose audio div lives only
    on the answer side (never duplicated in from a question side) would
    wrongly reuse a leftover global from a different note reviewed moments
    earlier -- `#back` is present there too, since the div is its
    descendant, even though no genuine question-side pick has happened yet
    for this note. Any render that isn't a genuine same-note duplicate --
    every question-side render, or an answer-side render with no usable
    stored choice -- makes and stores a fresh random pick instead, so a
    later review of the same card also rolls a fresh voice rather than
    repeating one forever.

    The script also renders a `<button>` on every render so the native R-key
    replay isn't simply lost, always wired to whichever `<audio>` element
    this render actually chose or reused.

    Returns the template unchanged when it has no such element - two of the
    four template sides legitimately don't render `{{Audio}}` at all. Idempotent:
    once rewritten, the literal `<div id="audio">{{Audio}}</div>` pattern no
    longer matches, so a second pass is a no-op.
    """
    if not _AUDIO_DIV.search(template_html):
        return template_html

    replacement = card_audio.audio_block(
        "Audio", "audio", "__immutableWordsAudioChoice"
    )
    # A plain string replacement (not a lambda) would have re.sub interpret the
    # JS source's own backslash escapes (\n, ▶, ...) as regex template
    # backreferences, so pass it through a callable instead.
    return _AUDIO_DIV.sub(lambda _match: replacement, template_html)


def counts_by_deck(rows: list[WordRow]) -> dict[str, int]:
    """Note count per deck path, in document order. Cards are twice this."""
    counts: dict[str, int] = {name: 0 for name in all_subdeck_names()}
    for row in rows:
        counts[row.deck] += 1
    return counts
