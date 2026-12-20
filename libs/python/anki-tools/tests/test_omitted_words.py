import csv
from pathlib import Path

import pytest

from anki_tools import immutable_words_plan, mutable_words_plan

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
VOCAB = PACKAGE_ROOT / "anki_tools" / "data" / "russian-vocabulary"
OMITTED = VOCAB / "omitted-words.tsv"
SOURCE_LIST = PACKAGE_ROOT / "tests" / "data" / "source-word-list.md"


def _omitted(deck: str) -> set[str]:
    with open(OMITTED, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    return {row["word"] for row in rows if row["deck"] == deck}


def test_omitted_words_file_shape():
    with open(OMITTED, encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        rows = list(reader)
    assert reader.fieldnames == ["word", "deck", "reason", "date"]
    assert {row["deck"] for row in rows} == {"Derived Adverbs", "Indeclinable Nouns"}
    assert all(row["reason"] and row["date"] for row in rows)
    assert len({(row["word"], row["deck"]) for row in rows}) == len(rows)


def test_omitted_adverbs_absent_from_adverbs_tsv():
    omitted = _omitted("Derived Adverbs")
    assert omitted
    headwords = {
        row.adverb
        for row in mutable_words_plan.parse_adverbs(str(VOCAB / "adverbs.tsv"))
    }
    assert omitted & headwords == set()


@pytest.mark.parametrize("source", ["word list", "stress table"])
def test_omitted_nouns_absent_from_immutable_sources(source):
    omitted = _omitted("Indeclinable Nouns")
    assert omitted
    if source == "word list":
        rows = immutable_words_plan.parse_word_list(
            SOURCE_LIST.read_text(encoding="utf-8")
        )
        headwords = {row.russian for row in rows if row.pos == "Indeclinable Nouns"}
    else:
        stress = immutable_words_plan.load_stress()
        headwords = {
            word for section, word in stress if section == "Indeclinable Nouns"
        }
    assert headwords
    assert omitted & headwords == set()
