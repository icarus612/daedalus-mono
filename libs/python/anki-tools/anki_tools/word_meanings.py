"""Meanings of single words and variant pairs, keyed by `(section, russian)`.

Read from `word-meanings.tsv` and `word-uses.tsv`, checked, and rendered to
the HTML of the four note fields. Pure: no `anki` imports.
"""

import csv
import html
import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from anki_tools import case_field, case_pill
from anki_tools.audio_naming import STRESS_MARK, strip_qualifier, strip_stress

FIELD_NAMES = ("Core Idea", "Uses", "Use Examples", "Watch Out")
MEANINGS_FILE = "word-meanings.tsv"
USES_FILE = "word-uses.tsv"
DATA_DIR = Path(__file__).parent / "data" / "russian-vocabulary"
_TEST_DATA = Path(__file__).parent.parent / "tests" / "data"
OUT_OF_SCOPE = _TEST_DATA / "meaning-out-of-scope.txt"
_WORD_LIST = _TEST_DATA / "source-word-list.md"

_SECTIONS = ("Prepositions", "Conjunctions", "Particles", "Base Adverbs")
_ENGLISH_COLUMNS = ("Core Idea", "Watch Out", "Use", "English", "Example English")
_MEANING_REQUIRED = ("Core Idea", "Approved", "Sources")
_USE_REQUIRED = ("Use", "English", "Example", "Example English", "Example Source")

_CYRILLIC = re.compile("[\u0400-\u04ff]")
_CYRILLIC_WORD = re.compile(r"[А-Яа-яЁё\u0301]+(?:-[А-Яа-яЁё\u0301]+)*")
_WORD = re.compile(r"\w+(?:-\w+)*")
_VOWELS = frozenset("аеёиоуыэюя")


class MeaningError(ValueError):
    """A row of a meaning table failed a check."""


@dataclass(frozen=True)
class Meaning:
    core_idea: str = ""
    uses: str = ""
    use_examples: str = ""
    watch_out: str = ""

    def fields(self) -> list[str]:
        """The four values, in FIELD_NAMES order."""
        return [self.core_idea, self.uses, self.use_examples, self.watch_out]


@dataclass(frozen=True)
class _Row:
    file: str
    line: int
    cells: Mapping[str, str]

    def __getitem__(self, column: str) -> str:
        return self.cells.get(column, "")

    @property
    def key(self) -> tuple[str, str]:
        return self["Section"], self["Russian"]

    def error(self, problem: str) -> MeaningError:
        return MeaningError(
            f"{self.file}: line {self.line}: {self['Russian']}: {problem}"
        )


@dataclass(frozen=True)
class _Word:
    guid: str
    spellings: tuple[str, ...]


def _read(path: Path) -> list[_Row]:
    with open(path, encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE)
        return [
            _Row(
                path.name,
                reader.line_num,
                {name: (value or "").strip() for name, value in row.items() if name},
            )
            for row in reader
        ]


def _known_words() -> dict[tuple[str, str], _Word]:
    from anki_tools import immutable_words_plan, variant_pairs

    excluded = set(OUT_OF_SCOPE.read_text(encoding="utf-8").split())
    text = _WORD_LIST.read_text(encoding="utf-8")
    words = {
        (row.pos, row.russian): _Word(row.guid, (strip_qualifier(row.russian),))
        for row in immutable_words_plan.parse_word_list(text)
        if row.pos in _SECTIONS and strip_qualifier(row.russian) not in excluded
    }
    for pair in variant_pairs.load_pairs():
        words[pair.deck_leaf, pair.headword] = _Word(
            pair.guid, (pair.russian, pair.variant)
        )
    return words


def _tokens(text: str) -> list[str]:
    return _WORD.findall(strip_stress(text).casefold())


def _has_word(example: str, spelling: str) -> bool:
    """Whether every `...`-separated part of `spelling` occurs, in order."""
    tokens = _tokens(example)
    start = 0
    for part in filter(None, map(_tokens, spelling.split("..."))):
        for index in range(start, len(tokens) - len(part) + 1):
            if tokens[index : index + len(part)] == part:
                start = index + len(part)
                break
        else:
            return False
    return True


def _unstressed_words(example: str) -> list[str]:
    return [
        word
        for word in _CYRILLIC_WORD.findall(example)
        if STRESS_MARK not in word
        and "ё" not in word.lower()
        and sum(letter in _VOWELS for letter in word.lower()) >= 2
    ]


def _check_cells(
    row: _Row,
    words: Mapping[tuple[str, str], _Word],
    required: tuple[str, ...],
) -> None:
    if row.key not in words:
        raise row.error(f"unknown key {row.key}")
    for column in required:
        if not row[column]:
            raise row.error(f"blank {column}")
    for column in _ENGLISH_COLUMNS:
        if _CYRILLIC.search(row[column]):
            raise row.error(f"Cyrillic in {column}")


def _check_use(
    row: _Row,
    word: _Word,
    government: Mapping[str, case_field.CaseGovernment],
) -> int:
    """Check one uses row on its own and return its `Order`."""
    try:
        order = int(row["Order"])
    except ValueError:
        raise row.error(f"Order is not an integer: {row['Order']!r}") from None
    case = row["Case"]
    entry = government.get(word.guid)
    if case and (entry is None or case not in entry.cases):
        raise row.error(f"case {case!r} is not governed by this word")
    if not any(_has_word(row["Example"], spelling) for spelling in word.spellings):
        raise row.error("Example lacks the word")
    if unstressed := _unstressed_words(row["Example"]):
        raise row.error(f"Example has unstressed words: {', '.join(unstressed)}")
    return order


def _check_word_uses(section: str, rows: list[_Row]) -> None:
    names = [row["Use"] for row in rows]
    several = len(set(names)) > 1
    if not several:
        if len(rows) > 2:
            raise rows[2].error("more than two examples")
        return
    for index, row in enumerate(rows):
        if row["Use"] in names[:index]:
            raise row.error(f"second example for use {row['Use']!r}")
        if section == "Prepositions" and not row["Case"]:
            raise row.error(f"use {row['Use']!r} has no case")


def _escape(text: str) -> str:
    return html.escape(text, quote=False)


def _use_row(row: _Row) -> str:
    case = row["Case"]
    pill = (
        f'<span class="case-pill case-{case_pill.case_slug(case)}">{case}</span>'
        if case
        else ""
    )
    return (
        f'<div class="use-row"><span class="use-name">{_escape(row["Use"])}</span>'
        f'<span class="use-english">{_escape(row["English"])}</span>{pill}</div>'
    )


def _use_block(row: _Row, head: str) -> str:
    return (
        f'<div class="use-block">{head}'
        f'<div class="use-ru">{_escape(row["Example"])}</div>'
        f'<div class="use-en">{_escape(row["Example English"])}</div></div>'
    )


def _render(meaning: _Row, rows: list[_Row]) -> Meaning:
    several = len({row["Use"] for row in rows}) > 1
    heads = [_use_row(row) if several else "" for row in rows]
    return Meaning(
        core_idea=_escape(meaning["Core Idea"]),
        uses="".join(heads),
        use_examples="".join(map(_use_block, rows, heads)),
        watch_out=_escape(meaning["Watch Out"]),
    )


def load_meanings(
    folder: Path | str = DATA_DIR, draft: bool = False
) -> dict[tuple[str, str], Meaning]:
    """Read and check the two tables in `folder`.

    `draft` accepts a blank `Approved`. Raises `MeaningError`.
    """
    meaning_rows = _read(Path(folder) / MEANINGS_FILE)
    use_rows = _read(Path(folder) / USES_FILE)
    if not meaning_rows and not use_rows:
        return {}
    words = _known_words()
    government = case_field.default_government()
    required = tuple(
        column for column in _MEANING_REQUIRED if not (draft and column == "Approved")
    )

    meanings: dict[tuple[str, str], _Row] = {}
    for row in meaning_rows:
        _check_cells(row, words, required)
        if row.key in meanings:
            raise row.error("duplicate key")
        meanings[row.key] = row

    uses: dict[tuple[str, str], dict[int, _Row]] = {}
    for row in use_rows:
        _check_cells(row, words, _USE_REQUIRED)
        order = _check_use(row, words[row.key], government)
        if row.key not in meanings:
            raise row.error(f"no row in {MEANINGS_FILE}")
        ordered = uses.setdefault(row.key, {})
        if order in ordered:
            raise row.error(f"duplicate Order {order}")
        ordered[order] = row

    result = {}
    for key, meaning in meanings.items():
        if key not in uses:
            raise meaning.error(f"no rows in {USES_FILE}")
        rows = [uses[key][order] for order in sorted(uses[key])]
        _check_word_uses(key[0], rows)
        result[key] = _render(meaning, rows)
    return result


@lru_cache(maxsize=1)
def default_meanings() -> dict[tuple[str, str], Meaning]:
    """`load_meanings()`, memoised -- callers must not mutate it."""
    return load_meanings()


def meaning_for(
    section: str,
    russian: str,
    meanings: Mapping[tuple[str, str], Meaning] | None = None,
) -> Meaning:
    """The entry for `(section, russian)`, or an empty `Meaning`."""
    if meanings is None:
        meanings = default_meanings()
    return meanings.get((section, russian), Meaning())
