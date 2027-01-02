import csv
import dataclasses
import re
import subprocess
import sys
from html import unescape
from pathlib import Path

import pytest
from card_bench import Bench, current_immutable_rows

from anki_tools import case_field, variant_pairs, word_meanings
from anki_tools.audio_naming import strip_stress
from anki_tools.word_meanings import Meaning, MeaningError

MEANINGS = "word-meanings.tsv"
USES = "word-uses.tsv"
MEANING_COLUMNS = (
    "Section",
    "Russian",
    "Core Idea",
    "Watch Out",
    "Approved",
    "Sources",
)
USE_COLUMNS = (
    "Section",
    "Russian",
    "Order",
    "Use",
    "English",
    "Case",
    "Example",
    "Example English",
    "Example Source",
)
OUT_OF_SCOPE_WORDS = (
    "ввиду вдобавок вовсю вплотную вследствие налицо напоследок насквозь наутро "
    "недаром подолгу понемногу посредством сбоку следовательно сплошь"
).split()
PACKAGE_ROOT = Path(__file__).resolve().parents[1]


def st(text):
    return text.replace("'", "\u0301")


def meaning(section, russian, **cells):
    row = {
        "Section": section,
        "Russian": russian,
        "Core Idea": "A core idea",
        "Watch Out": "",
        "Approved": "yes",
        "Sources": "https://example.org/a | https://example.org/b",
    }
    row.update(cells)
    return row


def use(section, russian, order, name, example, case="", **cells):
    row = {
        "Section": section,
        "Russian": russian,
        "Order": str(order),
        "Use": name,
        "English": "for",
        "Case": case,
        "Example": st(example),
        "Example English": "An example.",
        "Example Source": "https://example.org/x",
    }
    row.update(cells)
    return row


def write_table(path, columns, rows):
    lines = ["\t".join(columns)]
    lines += ["\t".join(row[column] for column in columns) for row in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_tables(folder, meanings, uses):
    write_table(folder / MEANINGS, MEANING_COLUMNS, meanings)
    write_table(folder / USES, USE_COLUMNS, uses)
    return folder


def good_tables():
    meanings = [
        meaning("Prepositions", "за", **{"Core Idea": "Beyond something"}),
        meaning("Particles", "ведь", **{"Watch Out": "Not a question"}),
    ]
    uses = [
        use(
            "Prepositions",
            "за",
            1,
            "In return for",
            "Спаси'бо за по'мощь.",
            "Accusative",
            **{"Example English": "Thanks for the help."},
        ),
        use(
            "Prepositions",
            "за",
            2,
            "Behind",
            "Сад за до'мом.",
            "Instrumental",
            English="behind",
            **{"Example English": "The garden is behind the house."},
        ),
        use("Particles", "ведь", 1, "Reminder", "Он ведь уста'л."),
        use("Particles", "ведь", 2, "Reminder", "Ведь я знал."),
    ]
    return meanings, uses


def assert_fails(folder, meanings, uses, file, line, russian, draft=False):
    write_tables(folder, meanings, uses)
    with pytest.raises(MeaningError) as caught:
        word_meanings.load_meanings(folder, draft=draft)
    message = str(caught.value)
    assert file in message
    assert re.search(rf"\bline {line}\b", message), message
    assert russian in message


def assert_unknown_key(folder, section, russian):
    meanings, uses = good_tables()
    meanings.append(meaning(section, russian))
    stressed = re.sub("([аеёиоуыэюя])", "\\1\u0301", russian, count=1, flags=re.I)
    example = f"{stressed[0].upper()}{stressed[1:]}."
    uses.append(use(section, russian, 1, "Use", example))
    write_tables(folder, meanings, uses)
    with pytest.raises(MeaningError) as caught:
        word_meanings.load_meanings(folder)
    message = str(caught.value)
    assert russian in message
    assert any(
        file in message and re.search(rf"\bline {line}\b", message)
        for file, line in ((MEANINGS, 4), (USES, 6))
    ), message


def load_one(folder, section, russian, uses, **cells):
    write_tables(folder, [meaning(section, russian, **cells)], uses)
    return word_meanings.load_meanings(folder)[(section, russian)]


def test_public_constants():
    assert word_meanings.FIELD_NAMES == (
        "Core Idea",
        "Uses",
        "Use Examples",
        "Watch Out",
    )
    assert word_meanings.MEANINGS_FILE == MEANINGS
    assert word_meanings.USES_FILE == USES
    package = Path(word_meanings.__file__).resolve().parent
    assert word_meanings.DATA_DIR.resolve() == package / "data" / "russian-vocabulary"
    assert word_meanings.OUT_OF_SCOPE.resolve() == (
        PACKAGE_ROOT / "tests" / "data" / "meaning-out-of-scope.txt"
    )
    assert issubclass(MeaningError, ValueError)


def test_meaning_defaults_fields_and_frozen():
    assert Meaning().fields() == ["", "", "", ""]
    value = Meaning("core", "uses", "examples", "watch")
    assert value.fields() == ["core", "uses", "examples", "watch"]
    with pytest.raises(dataclasses.FrozenInstanceError):
        value.core_idea = "other"


def test_out_of_scope_list():
    text = word_meanings.OUT_OF_SCOPE.read_text(encoding="utf-8")
    assert text.strip().split("\n") == OUT_OF_SCOPE_WORDS


@pytest.mark.parametrize(
    "name, columns", [(MEANINGS, MEANING_COLUMNS), (USES, USE_COLUMNS)]
)
def test_shipped_table_header(name, columns):
    text = (word_meanings.DATA_DIR / name).read_text(encoding="utf-8")
    assert tuple(text.splitlines()[0].split("\t")) == columns


def test_shipped_tables_load():
    assert isinstance(word_meanings.load_meanings(), dict)


def test_tables_reach_only_their_own_notes(tmp_path, monkeypatch):
    from anki_tools import source_drift

    text = (PACKAGE_ROOT / "tests" / "data" / "source-word-list.md").read_text(
        encoding="utf-8"
    )
    vocabulary = str(word_meanings.DATA_DIR)
    monkeypatch.setattr(word_meanings, "default_meanings", dict)
    before = source_drift.expected_notes(text, vocabulary)

    meanings, uses = good_tables()
    meanings.append(meaning("Prepositions", "в / во"))
    uses.append(
        use("Prepositions", "в / во", 1, "Place", "Я в до'ме.", "Prepositional")
    )
    write_tables(tmp_path, meanings, uses)
    table = word_meanings.load_meanings(tmp_path)
    monkeypatch.setattr(word_meanings, "default_meanings", lambda: table)
    after = source_drift.expected_notes(text, vocabulary)

    filled = {}
    for old, new in zip(before, after, strict=True):
        assert (old.guid, old.note_type) == (new.guid, new.note_type)
        changed = {k: v for k, v in new.fields.items() if old.fields[k] != v}
        assert set(changed) <= set(word_meanings.FIELD_NAMES)
        if changed:
            assert list(new.fields)[-4:] == list(word_meanings.FIELD_NAMES)
            filled[new.headword] = [new.fields[k] for k in word_meanings.FIELD_NAMES]
    assert filled == {key[1]: value.fields() for key, value in table.items()}


def test_default_meanings_is_cached():
    first = word_meanings.default_meanings()
    assert first is word_meanings.default_meanings()
    assert first == word_meanings.load_meanings()


def test_meaning_for_with_a_mapping():
    value = Meaning(core_idea="x")
    table = {("Particles", "ведь"): value}
    assert word_meanings.meaning_for("Particles", "ведь", table) == value
    assert word_meanings.meaning_for("Conjunctions", "ведь", table) == Meaning()
    assert word_meanings.meaning_for("Particles", "нет такого", table) == Meaning()


def test_meaning_for_without_a_mapping_uses_the_default(monkeypatch):
    value = Meaning(core_idea="from default")
    monkeypatch.setattr(
        word_meanings, "default_meanings", lambda: {("Particles", "ведь"): value}
    )
    assert word_meanings.meaning_for("Particles", "ведь") == value
    assert word_meanings.meaning_for("Particles", "даже") == Meaning()


def test_header_only_tables_load_without_the_key_universe(tmp_path):
    write_tables(tmp_path, [], [])
    code = (
        "import sys\n"
        "from anki_tools import word_meanings\n"
        "assert word_meanings.load_meanings(sys.argv[1]) == {}\n"
        "for name in ('anki', 'anki_tools.immutable_words_plan',"
        " 'anki_tools.variant_pairs'):\n"
        "    assert name not in sys.modules, name\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", code, str(tmp_path)],
        cwd=PACKAGE_ROOT,
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr


def test_good_tables(tmp_path):
    write_tables(tmp_path, *good_tables())
    loaded = word_meanings.load_meanings(str(tmp_path))
    assert set(loaded) == {("Prepositions", "за"), ("Particles", "ведь")}

    first = (
        '<div class="use-row"><span class="use-name">In return for</span>'
        '<span class="use-english">for</span>'
        '<span class="case-pill case-accusative">Accusative</span></div>'
    )
    second = (
        '<div class="use-row"><span class="use-name">Behind</span>'
        '<span class="use-english">behind</span>'
        '<span class="case-pill case-instrumental">Instrumental</span></div>'
    )
    thanks, garden = "Спаси'бо за по'мощь.", "Сад за до'мом."
    tired = "Он ведь уста'л."
    za = loaded[("Prepositions", "за")]
    assert za.core_idea == "Beyond something"
    assert za.watch_out == ""
    assert za.uses == first + second
    assert za.use_examples == (
        f'<div class="use-block">{first}'
        f'<div class="use-ru">{st(thanks)}</div>'
        '<div class="use-en">Thanks for the help.</div></div>'
        f'<div class="use-block">{second}'
        f'<div class="use-ru">{st(garden)}</div>'
        '<div class="use-en">The garden is behind the house.</div></div>'
    )

    ved = loaded[("Particles", "ведь")]
    assert ved.watch_out == "Not a question"
    assert ved.uses == ""
    assert ved.use_examples == (
        f'<div class="use-block"><div class="use-ru">{st(tired)}'
        '</div><div class="use-en">An example.</div></div>'
        '<div class="use-block"><div class="use-ru">Ведь я знал.</div>'
        '<div class="use-en">An example.</div></div>'
    )


def test_one_use_one_example(tmp_path):
    loaded = load_one(
        tmp_path,
        "Prepositions",
        "за",
        [use("Prepositions", "за", 1, "Behind", "Сад за до'мом.", "Instrumental")],
    )
    assert loaded.uses == ""
    assert loaded.use_examples.count('class="use-block"') == 1
    assert "use-row" not in loaded.use_examples


def test_one_use_preposition_needs_no_case(tmp_path):
    loaded = load_one(
        tmp_path,
        "Prepositions",
        "за",
        [
            use("Prepositions", "за", 1, "Behind", "Сад за до'мом."),
            use("Prepositions", "за", 2, "Behind", "Он за столо'м."),
        ],
    )
    assert loaded.uses == ""
    assert loaded.use_examples.count('class="use-block"') == 2


def test_use_without_a_case_has_no_pill(tmp_path):
    loaded = load_one(
        tmp_path,
        "Particles",
        "ведь",
        [
            use("Particles", "ведь", 1, "Reminder", "Ведь я знал."),
            use("Particles", "ведь", 2, "Reason", "Он ведь уста'л."),
        ],
    )
    assert loaded.uses == (
        '<div class="use-row"><span class="use-name">Reminder</span>'
        '<span class="use-english">for</span></div>'
        '<div class="use-row"><span class="use-name">Reason</span>'
        '<span class="use-english">for</span></div>'
    )
    assert "case-pill" not in loaded.use_examples


def test_rows_are_ordered_by_integer_order(tmp_path):
    loaded = load_one(
        tmp_path,
        "Particles",
        "ведь",
        [
            use("Particles", "ведь", 10, "Tenth", "Ведь я знал."),
            use("Particles", "ведь", 2, "Second", "Он ведь уста'л."),
        ],
    )
    assert loaded.uses.index("Second") < loaded.uses.index("Tenth")
    assert loaded.use_examples.index("Second") < loaded.use_examples.index("Tenth")


def test_cell_text_is_escaped_and_quotes_stay_literal(tmp_path):
    loaded = load_one(
        tmp_path,
        "Particles",
        "ведь",
        [
            use(
                "Particles",
                "ведь",
                1,
                "A <b> & c",
                'Ведь "да" & <нет>.',
                English='"so"',
                **{"Example English": "x < y > z"},
            ),
            use("Particles", "ведь", 2, "Other", "Ведь я знал.", English="a & b"),
        ],
        **{"Core Idea": '"Quoted" <i> & more', "Watch Out": "'a' > b"},
    )
    assert loaded.core_idea == '"Quoted" &lt;i&gt; &amp; more'
    assert loaded.watch_out == "'a' &gt; b"
    assert '<span class="use-name">A &lt;b&gt; &amp; c</span>' in loaded.uses
    assert '<span class="use-english">"so"</span>' in loaded.uses
    assert '<span class="use-english">a &amp; b</span>' in loaded.uses
    assert '<div class="use-ru">Ведь "да" &amp; &lt;нет&gt;.</div>' in (
        loaded.use_examples
    )
    assert '<div class="use-en">x &lt; y &gt; z</div>' in loaded.use_examples


def test_cells_are_stripped(tmp_path):
    loaded = load_one(
        tmp_path,
        "Particles",
        "ведь",
        [use(" Particles ", " ведь ", " 1 ", " Reminder ", " Ведь я знал. ")],
        **{"Core Idea": "  Padded  "},
    )
    assert loaded.core_idea == "Padded"
    assert '<div class="use-ru">Ведь я знал.</div>' in loaded.use_examples


def test_draft_accepts_a_blank_approval(tmp_path):
    meanings, uses = good_tables()
    meanings[0]["Approved"] = ""
    write_tables(tmp_path, meanings, uses)
    loaded = word_meanings.load_meanings(tmp_path, draft=True)
    assert ("Prepositions", "за") in loaded


def test_draft_still_runs_the_other_checks(tmp_path):
    meanings, uses = good_tables()
    meanings[0]["Approved"] = ""
    meanings[0]["Sources"] = ""
    assert_fails(tmp_path, meanings, uses, MEANINGS, 2, "за", draft=True)


@pytest.mark.parametrize(
    "section, russian",
    [
        ("Particles", "небывалое"),
        ("Particles", "за"),
        ("Indeclinable Nouns", "фойе"),
        ("Particles", "просто"),
        ("Base Adverbs", "в / во"),
        ("Base Adverbs", "насквозь"),
        ("Base Adverbs", "следовательно"),
    ],
)
def test_unknown_key(tmp_path, section, russian):
    assert_unknown_key(tmp_path, section, russian)


def test_unknown_key_only_in_meanings(tmp_path):
    meanings, uses = good_tables()
    meanings.append(meaning("Particles", "небывалое"))
    assert_fails(tmp_path, meanings, uses, MEANINGS, 4, "небывалое")


@pytest.mark.parametrize("russian", OUT_OF_SCOPE_WORDS)
def test_every_out_of_scope_word_is_rejected(tmp_path, russian):
    from anki_tools import immutable_words_plan

    source = PACKAGE_ROOT / "tests" / "data" / "source-word-list.md"
    rows = immutable_words_plan.parse_word_list(source.read_text(encoding="utf-8"))
    sections = [row.pos for row in rows if row.russian == russian]
    section = sections[0] if sections else "Base Adverbs"
    assert_unknown_key(tmp_path, section, russian)


def test_unknown_key_only_in_uses(tmp_path):
    meanings, uses = good_tables()
    uses.append(use("Particles", "небывалое", 1, "Use", "Ведь я знал."))
    assert_fails(tmp_path, meanings, uses, USES, 6, "небывалое")


@pytest.mark.parametrize(
    "section, russian, example",
    [
        ("Particles", "пусть / пускай", "Пусть он придёт."),
        ("Conjunctions", "пусть / пускай", "Пуска'й идёт."),
        ("Particles", "просто (particle)", "Э'то про'сто шу'тка."),
        ("Prepositions", "за", "За что?"),
        ("Prepositions", "за", "Он — «за», я знал."),
        ("Prepositions", "в / во", "Мы идём в шко'лу."),
        ("Prepositions", "в / во", "Во дворе' ти'хо."),
        ("Prepositions", "несмотря на", "Несмотря' на дождь, мы идём."),
        ("Conjunctions", "как только", "Как то'лько он придёт, позвони'."),
        ("Conjunctions", "ни... ни...", "Ни ры'ба, ни мя'со."),
        ("Prepositions", "из-за", "И'з-за дождя' мы до'ма."),
    ],
)
def test_example_holding_the_word_is_accepted(tmp_path, section, russian, example):
    loaded = load_one(
        tmp_path, section, russian, [use(section, russian, 1, "Use", example)]
    )
    assert f'<div class="use-ru">{st(example)}</div>' in loaded.use_examples


@pytest.mark.parametrize(
    "section, russian, example",
    [
        ("Prepositions", "за", "Сад у до'ма."),
        ("Prepositions", "за", "Наш заво'д тут."),
        ("Prepositions", "за", "И'з-за дождя' мы до'ма."),
        ("Prepositions", "в / во", "Он во'все не тут."),
        ("Prepositions", "несмотря на", "Несмотря' ни на что."),
        ("Conjunctions", "как только", "Как он то'лько мог?"),
        ("Conjunctions", "как только", "То'лько как?"),
        ("Conjunctions", "ни... ни...", "Ни ра'зу."),
        ("Particles", "пусть / пускай", "Он придёт."),
    ],
)
def test_example_lacking_the_word_fails(tmp_path, section, russian, example):
    assert_fails(
        tmp_path,
        [meaning(section, russian)],
        [use(section, russian, 1, "Use", example)],
        USES,
        2,
        russian,
    )


@pytest.mark.parametrize(
    "example",
    ["Спасибо за всё.", "Это за нас.", "Он из-за нас за всех."],
)
def test_unstressed_long_word_fails(tmp_path, example):
    meanings, uses = good_tables()
    uses[1]["Example"] = st(example)
    assert_fails(tmp_path, meanings, uses, USES, 3, "за")


def test_second_meaning_row_for_a_key_fails(tmp_path):
    meanings, uses = good_tables()
    meanings.append(meaning("Prepositions", "за"))
    assert_fails(tmp_path, meanings, uses, MEANINGS, 4, "за")


def test_uses_without_a_meaning_row_fail(tmp_path):
    meanings, uses = good_tables()
    del meanings[1]
    assert_fails(tmp_path, meanings, uses, USES, 4, "ведь")


def test_meaning_without_uses_rows_fails(tmp_path):
    meanings, uses = good_tables()
    assert_fails(tmp_path, meanings, uses[:2], MEANINGS, 3, "ведь")


@pytest.mark.parametrize("blank", ["", "   "])
@pytest.mark.parametrize("column", ["Core Idea", "Approved", "Sources"])
def test_blank_meaning_cell_fails(tmp_path, column, blank):
    meanings, uses = good_tables()
    meanings[1][column] = blank
    assert_fails(tmp_path, meanings, uses, MEANINGS, 3, "ведь")


@pytest.mark.parametrize(
    "column", ["Use", "English", "Example", "Example English", "Example Source"]
)
def test_blank_use_cell_fails(tmp_path, column):
    meanings, uses = good_tables()
    uses[0][column] = ""
    assert_fails(tmp_path, meanings, uses, USES, 2, "за")


@pytest.mark.parametrize("column", ["Core Idea", "Watch Out"])
def test_cyrillic_in_meaning_english_fails(tmp_path, column):
    meanings, uses = good_tables()
    meanings[1][column] = "Like же"
    assert_fails(tmp_path, meanings, uses, MEANINGS, 3, "ведь")


@pytest.mark.parametrize("column", ["Use", "English", "Example English"])
def test_cyrillic_in_use_english_fails(tmp_path, column):
    meanings, uses = good_tables()
    uses[0][column] = "Like же"
    assert_fails(tmp_path, meanings, uses, USES, 2, "за")


@pytest.mark.parametrize("case", ["Genitive", "Accusative, Instrumental", "Sideways"])
def test_case_the_word_does_not_govern_fails(tmp_path, case):
    meanings, uses = good_tables()
    uses[0]["Case"] = case
    assert_fails(tmp_path, meanings, uses, USES, 2, "за")


def test_word_without_government_accepts_no_case(tmp_path):
    meanings, uses = good_tables()
    uses[2]["Case"] = "Accusative"
    assert_fails(tmp_path, meanings, uses, USES, 4, "ведь")


def test_pair_government(tmp_path):
    rows = [use("Prepositions", "в / во", 1, "Place", "Я в до'ме.", "Prepositional")]
    load_one(tmp_path, "Prepositions", "в / во", rows)
    rows[0]["Case"] = "Genitive"
    assert_fails(
        tmp_path,
        [meaning("Prepositions", "в / во")],
        rows,
        USES,
        2,
        "в / во",
    )


def test_preposition_with_several_uses_needs_every_case(tmp_path):
    meanings, uses = good_tables()
    uses[1]["Case"] = ""
    assert_fails(tmp_path, meanings, uses, USES, 3, "за")


def test_second_example_on_a_several_use_word_fails(tmp_path):
    meanings, uses = good_tables()
    uses.append(
        use("Prepositions", "за", 3, "Behind", "Он за столо'м.", "Instrumental")
    )
    assert_fails(tmp_path, meanings, uses, USES, 6, "за")


def test_third_example_on_a_one_use_word_fails(tmp_path):
    meanings, uses = good_tables()
    uses.append(use("Particles", "ведь", 3, "Reminder", "Ведь он тут."))
    assert_fails(tmp_path, meanings, uses, USES, 6, "ведь")


@pytest.mark.parametrize("order", ["first", "1.5", ""])
def test_non_integer_order_fails(tmp_path, order):
    meanings, uses = good_tables()
    uses[0]["Order"] = order
    assert_fails(tmp_path, meanings, uses, USES, 2, "за")


def test_repeated_order_fails(tmp_path):
    meanings, uses = good_tables()
    uses[1]["Order"] = "1"
    assert_fails(tmp_path, meanings, uses, USES, 3, "за")


# (Section, Russian, Example) the user agreed to drop.
DROPPED_EXAMPLES: frozenset[tuple[str, str, str]] = frozenset()
WORDS_NEEDING_USES = (
    ("Prepositions", "в / во"),
    ("Prepositions", "за"),
    ("Prepositions", "до"),
    ("Prepositions", "несмотря на"),
    ("Conjunctions", "и"),
    ("Particles", "ведь"),
    ("Particles", "просто (particle)"),
    ("Base Adverbs", "ещё"),
    ("Particles", "же / ж"),
    ("Base Adverbs", "уже"),
    ("Prepositions", "на"),
    ("Prepositions", "по"),
    ("Prepositions", "у"),
    ("Prepositions", "при"),
    ("Prepositions", "через"),
    ("Prepositions", "после"),
    ("Prepositions", "между"),
    ("Prepositions", "против"),
    ("Prepositions", "вокруг"),
    ("Prepositions", "из-за"),
    ("Prepositions", "около"),
    ("Prepositions", "сквозь"),
    ("Prepositions", "среди"),
    ("Prepositions", "мимо"),
    ("Prepositions", "позади"),
    ("Prepositions", "поверх"),
    ("Prepositions", "для"),
    ("Prepositions", "про"),
    ("Prepositions", "напротив"),
    ("Prepositions", "впереди"),
    ("Prepositions", "с / со"),
    ("Prepositions", "к / ко"),
    ("Prepositions", "о / об"),
    ("Prepositions", "без / безо"),
    ("Prepositions", "из / изо"),
    ("Prepositions", "от / ото"),
    ("Prepositions", "под / подо"),
    ("Prepositions", "над / надо"),
    ("Prepositions", "перед / передо"),
    ("Conjunctions", "что (conjunction)"),
    ("Conjunctions", "а"),
    ("Conjunctions", "но"),
    ("Conjunctions", "как (conjunction)"),
    ("Conjunctions", "если"),
    ("Conjunctions", "когда (conjunction)"),
    ("Conjunctions", "однако"),
    ("Conjunctions", "зато"),
    ("Conjunctions", "тоже"),
    ("Conjunctions", "также"),
    ("Conjunctions", "пока (conjunction)"),
    ("Conjunctions", "чем (conjunction)"),
    ("Conjunctions", "хоть (conjunction)"),
    ("Conjunctions", "то (conjunction)"),
    ("Conjunctions", "пусть / пускай"),
    ("Conjunctions", "чтобы / чтоб"),
    ("Conjunctions", "или / иль"),
    ("Particles", "не"),
    ("Particles", "вот"),
    ("Particles", "только"),
    ("Particles", "даже"),
    ("Particles", "ни"),
    ("Particles", "ну"),
    ("Particles", "разве"),
    ("Particles", "именно"),
    ("Particles", "всё-таки"),
    ("Particles", "вон"),
    ("Particles", "уж"),
    ("Particles", "да"),
    ("Particles", "нет"),
    ("Particles", "лишь"),
    ("Particles", "всё (particle)"),
    ("Particles", "таки"),
    ("Particles", "пожалуй"),
    ("Particles", "будто"),
    ("Particles", "пожалуйста"),
    ("Particles", "ладно"),
    ("Particles", "ничего (particle)"),
    ("Particles", "это (particle)"),
    ("Particles", "так (particle)"),
    ("Particles", "аж"),
    ("Particles", "вообще-то"),
    ("Particles", "хоть (particle)"),
    ("Particles", "угодно"),
    ("Particles", "небось"),
    ("Particles", "пусть / пускай"),
    ("Particles", "мол / дескать"),
    ("Particles", "бы / б"),
    ("Particles", "ли / ль"),
    ("Particles", "неужели / неужто"),
    ("Particles", "давай / давайте"),
    ("Base Adverbs", "тут"),
    ("Base Adverbs", "назад"),
    ("Base Adverbs", "тогда"),
    ("Base Adverbs", "сейчас"),
    ("Base Adverbs", "теперь"),
    ("Base Adverbs", "потом"),
    ("Base Adverbs", "пока (adverb)"),
    ("Base Adverbs", "сразу"),
    ("Base Adverbs", "наконец"),
    ("Base Adverbs", "совсем"),
    ("Base Adverbs", "вовсе"),
    ("Base Adverbs", "как (adverb)"),
    ("Base Adverbs", "так (adverb)"),
    ("Base Adverbs", "наоборот"),
    ("Base Adverbs", "вообще"),
    ("Base Adverbs", "вроде"),
    ("Base Adverbs", "иначе"),
    ("Base Adverbs", "можно"),
    ("Base Adverbs", "надо (adverb)"),
    ("Base Adverbs", "однажды"),
    ("Base Adverbs", "правда (adverb)"),
    ("Base Adverbs", "где-то"),
    ("Base Adverbs", "даром"),
    ("Base Adverbs", "жаль"),
    ("Base Adverbs", "заодно"),
    ("Base Adverbs", "запросто"),
    ("Base Adverbs", "как-нибудь"),
    ("Base Adverbs", "как-то"),
    ("Base Adverbs", "когда-нибудь"),
    ("Base Adverbs", "когда-то"),
    ("Base Adverbs", "кое-как"),
    ("Base Adverbs", "кругом"),
    ("Base Adverbs", "кстати"),
    ("Base Adverbs", "несколько"),
    ("Base Adverbs", "никак"),
    ("Base Adverbs", "прежде (adverb)"),
    ("Base Adverbs", "рядом"),
    ("Base Adverbs", "сверху"),
    ("Base Adverbs", "столько"),
    ("Base Adverbs", "толком"),
    ("Base Adverbs", "чуть"),
    ("Base Adverbs", "значит"),
    ("Base Adverbs", "давно"),
    ("Base Adverbs", "всё равно"),
    ("Base Adverbs", "скажем"),
    ("Base Adverbs", "по-любому"),
    ("Base Adverbs", "некогда"),
    ("Base Adverbs", "наверное / наверно"),
)


def missing_examples(stored, uses, dropped=DROPPED_EXAMPLES):
    new = {}
    for row in uses:
        key = (row["Section"], row["Russian"])
        new.setdefault(key, []).append(strip_stress(row["Example"]).lower())
    missing = []
    for section, russian, examples in stored:
        if (section, russian) not in new:
            continue
        for example in filter(None, map(str.strip, examples.split("<br>"))):
            if (section, russian, example) in dropped:
                continue
            wanted = strip_stress(example).lower()
            if not any(wanted in cell for cell in new[section, russian]):
                missing.append((section, russian, example))
    return missing


def stored_examples():
    from anki_tools import immutable_words_plan, variant_pairs

    source = PACKAGE_ROOT / "tests" / "data" / "source-word-list.md"
    rows = immutable_words_plan.parse_word_list(source.read_text(encoding="utf-8"))
    stored = [(row.pos, row.russian, row.examples) for row in rows]
    stored += [
        (pair.deck_leaf, pair.headword, pair.examples)
        for pair in variant_pairs.load_pairs()
    ]
    return stored


def shipped_uses():
    path = word_meanings.DATA_DIR / USES
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE))


def test_shipped_uses_keep_every_stored_example():
    stored = stored_examples()
    assert any(examples for _, _, examples in stored)
    assert missing_examples(stored, shipped_uses()) == []


def test_missing_stored_example_is_reported():
    uses = [use("Particles", "ведь", 1, "Use", "Ведь я знал.")]
    stored = [("Particles", "ведь", "Ведь я знал<br>Он ведь тут")]
    assert missing_examples(stored, uses) == [("Particles", "ведь", "Он ведь тут")]


def test_example_of_the_same_word_in_another_section_does_not_count():
    uses = [
        use("Particles", "ведь", 1, "Use", "Ведь я знал."),
        use("Conjunctions", "ведь", 1, "Use", "Он ведь тут."),
    ]
    stored = [("Particles", "ведь", "Он ведь тут")]
    assert missing_examples(stored, uses) == [("Particles", "ведь", "Он ведь тут")]


def test_contained_stored_example_passes_with_other_stress_marks():
    uses = [
        use("Particles", "ведь", 1, "Use", "Ведь я знал."),
        use("Particles", "ведь", 2, "Use", "Да, он ведь уста'л."),
    ]
    stored = [("Particles", "ведь", st("он ве'дь устал<br>Ведь я' знал"))]
    assert missing_examples(stored, uses) == []


def test_stored_example_ignores_case_but_not_letters():
    uses = [use("Particles", "ведь", 1, "Use", "Бе'лый как снег.")]
    stored = [("Particles", "ведь", st("бе'лый как снег<br>бе'лый как снеп"))]
    assert missing_examples(stored, uses) == [
        ("Particles", "ведь", st("бе'лый как снеп"))
    ]


def test_dropped_and_unlisted_words_are_not_reported():
    uses = [use("Particles", "ведь", 1, "Use", "Ведь я знал.")]
    stored = [
        ("Particles", "ведь", "Он ведь тут"),
        ("Particles", "даже", "Даже он"),
        ("Particles", "ведь", ""),
    ]
    dropped = {("Particles", "ведь", "Он ведь тут")}
    assert missing_examples(stored, uses, dropped) == []


@pytest.mark.parametrize("section, russian", WORDS_NEEDING_USES)
def test_shipped_uses_cover_the_word(section, russian):
    keys = {(row["Section"], row["Russian"]) for row in shipped_uses()}
    assert (section, russian) in keys


def case_label_offenders(uses, guids, government):
    words = {}
    for row in uses:
        key = (row["Section"], row["Russian"])
        words.setdefault(key, []).append((row["Use"].strip(), row["Case"].strip()))
    offenders = []
    for key, rows in words.items():
        entry = government.get(guids[key])
        if entry is None or len({name for name, _ in rows}) < 2:
            continue
        labels = {case for _, case in rows if case}
        if not labels or not labels <= set(entry.cases):
            offenders.append(key)
    return offenders


def known_guids():
    return {key: word.guid for key, word in word_meanings._known_words().items()}


def test_shipped_several_use_words_keep_their_case_label():
    offenders = case_label_offenders(
        shipped_uses(), known_guids(), case_field.default_government()
    )
    assert offenders == []


@pytest.mark.parametrize(
    "section, russian",
    [
        ("Particles", "нет"),
        ("Base Adverbs", "вроде"),
        ("Base Adverbs", "можно"),
        ("Base Adverbs", "надо (adverb)"),
    ],
)
def test_removed_case_label_is_reported(section, russian):
    uses = shipped_uses()
    labelled = [
        row
        for row in uses
        if (row["Section"], row["Russian"]) == (section, russian) and row["Case"]
    ]
    assert labelled
    for row in labelled:
        row["Case"] = ""
    offenders = case_label_offenders(
        uses, known_guids(), case_field.default_government()
    )
    assert (section, russian) in offenders


PART_ONE = PACKAGE_ROOT / "tests" / "data" / "meaning-part-one.txt"
PART_ONE_SIZE = 143


def part_one_keys():
    lines = PART_ONE.read_text(encoding="utf-8").splitlines()
    return [tuple(line.split(":", 1)) for line in lines]


def shipped_rows(name):
    path = word_meanings.DATA_DIR / name
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE))


def key_differences(expected, actual):
    return sorted(set(expected) - set(actual)), sorted(set(actual) - set(expected))


def test_part_one_list_holds_143_distinct_keys():
    keys = part_one_keys()
    assert len(keys) == PART_ONE_SIZE
    assert len(set(keys)) == PART_ONE_SIZE


def test_shipped_meanings_are_exactly_part_one():
    rows = shipped_rows(MEANINGS)
    keys = [(row["Section"], row["Russian"]) for row in rows]
    assert key_differences(part_one_keys(), keys) == ([], [])
    assert len(keys) == PART_ONE_SIZE
    blank = [
        (row["Section"], row["Russian"], column)
        for row in rows
        for column in ("Core Idea", "Approved", "Sources")
        if not (row[column] or "").strip()
    ]
    assert blank == []


def test_shipped_uses_are_exactly_part_one():
    keys = [(row["Section"], row["Russian"]) for row in shipped_rows(USES)]
    assert key_differences(part_one_keys(), keys) == ([], [])


def test_dropped_and_extra_keys_are_reported():
    keys = part_one_keys()
    extra = ("Base Adverbs", "небывалое")
    seeded = keys[1:] + [extra]
    assert key_differences(keys, seeded) == ([keys[0]], [extra])


VISIBLE_TEXT_JS = """
() => {
  const header = '#deck, #deck-header, #path';
  const shown = (element) => element.checkVisibility(
    {opacityProperty: true, visibilityProperty: true});
  const found = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const parent = node.parentElement;
    if (!node.textContent.trim() || parent.closest(header)) continue;
    if (parent.closest('script, style') || !shown(parent)) continue;
    const range = document.createRange();
    range.selectNodeContents(node);
    if (Array.from(range.getClientRects()).some(r => r.width > 0 && r.height > 0)) {
      found.push(node.textContent);
    }
  }
  for (const element of document.body.querySelectorAll('*')) {
    if (element.closest(header) || !shown(element)) continue;
    for (const pseudo of ['::before', '::after']) {
      const content = getComputedStyle(element, pseudo).content;
      if (content.startsWith('"')) found.push(content.slice(1, -1));
    }
  }
  return found;
}
"""

CYRILLIC = re.compile("[\u0400-\u052f]")


@pytest.fixture(scope="module")
def webkit_page():
    sync_api = pytest.importorskip("playwright.sync_api")
    try:
        playwright = sync_api.sync_playwright().start()
    except Exception as error:
        pytest.skip(f"WebKit unavailable: playwright did not start: {error}")
    try:
        browser = playwright.webkit.launch()
    except Exception as error:
        playwright.stop()
        pytest.skip(f"WebKit cannot launch: {error}")
    yield browser.new_page(viewport={"width": 390, "height": 900})
    browser.close()
    playwright.stop()


@pytest.fixture(scope="module")
def english_fronts(tmp_path_factory):
    """{key: (html, css, core idea, note type name)} for each English front."""
    rows = {(row.pos, row.russian): row for row in current_immutable_rows()}
    pairs = {
        (pair.deck_leaf, pair.headword): pair for pair in variant_pairs.load_pairs()
    }
    bench = Bench(str(tmp_path_factory.mktemp("fronts")))
    fronts = {}
    try:
        for key in part_one_keys():
            assert key in pairs or key in rows, key
            if key in pairs:
                note = bench.add_pair(pairs[key])
            else:
                note = bench.add_immutable(rows[key])
            note_type = note.note_type()
            (card,) = [
                card
                for card in note.cards()
                if 'id="translation"' in note_type["tmpls"][card.ord]["qfmt"]
            ]
            fronts[key] = (
                card.render_output().question_text,
                note_type["css"],
                note["Core Idea"],
                note_type["name"],
            )
    finally:
        bench.close()
    return fronts


def visible_text(page, html, css):
    errors = []
    page.on("pageerror", errors.append)
    page.set_content(
        "<!doctype html><html><head>"
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<style>{css}</style></head><body class="card">{html}</body></html>'
    )
    page.wait_for_timeout(50)
    found = page.evaluate(VISIBLE_TEXT_JS)
    page.remove_listener("pageerror", errors.append)
    assert errors == []
    return found


def cyrillic_text(texts):
    return [" ".join(text.split()) for text in texts if CYRILLIC.search(text)]


def test_english_fronts_show_no_cyrillic(webkit_page, english_fronts):
    offenders = {}
    checked = []
    for key, (html, css, core_idea, _name) in english_fronts.items():
        texts = visible_text(webkit_page, html, css)
        assert core_idea.strip(), key
        shown = " ".join(" ".join(texts).split())
        assert " ".join(unescape(core_idea).split()) in shown, key
        if found := cyrillic_text(texts):
            offenders[":".join(key)] = found
        checked.append(key)
    assert len(checked) == PART_ONE_SIZE
    assert {front[3] for front in english_fronts.values()} == {
        "Russian - Immutable Words (Ellis Version)",
        "Russian - Variant Pairs (Ellis Version)",
    }
    assert offenders == {}


@pytest.mark.parametrize("key", [("Particles", "ведь"), ("Prepositions", "в / во")])
def test_injected_cyrillic_on_a_front_is_reported(webkit_page, english_fronts, key):
    html, css, core_idea, _name = english_fronts[key]
    assert core_idea in html
    clean = visible_text(webkit_page, html, css)
    seeded = html.replace(core_idea, f"{core_idea} ж", 1)
    hidden = f'{html}<div style="display: none">ж</div>'
    found = cyrillic_text(visible_text(webkit_page, seeded, css))
    assert len(found) == len(cyrillic_text(clean)) + 1
    assert any(text.endswith(" ж") for text in found)
    assert cyrillic_text(visible_text(webkit_page, hidden, css)) == cyrillic_text(clean)
