"""Rendered-card duplicate check across all eight note types, every template.

Every note of the real sources is rendered (question and answer side of every
card) and each side must hold every piece of information once. The exemptions
live in `card_bench`, none hidden in the helper. Guard tests fail when an entry
stops reproducing so the lists cannot rot.
"""

import dataclasses
import hashlib
import re

import pytest
from card_bench import (
    ALLOWED,
    OPEN,
    STRUCTURAL,
    STRUCTURAL_REASONS,
    VED_CORE_IDEA,
    VED_CUE,
    VED_TRANSLATION,
    VED_USES,
    Bench,
    current_immutable_rows,
    current_mutable_rows,
    meaning_values,
    use_row,
    violation_key,
    without_meaning_layout,
)
from test_word_meanings import meaning, use, write_tables

from anki_tools import card_dedup as dedup
from anki_tools import (
    distinction,
    mutable_words,
    variant_pairs,
    word_meanings,
)
from anki_tools.audio_naming import strip_qualifier


@pytest.fixture(scope="module")
def all_current_keys(tmp_path_factory):
    bench = Bench(str(tmp_path_factory.mktemp("dedup-all")))
    try:
        bench.add_all_current()
        sides = bench.sides()
    finally:
        bench.close()
    keys = {}
    for name, headword, where, html in sides:
        for violation in dedup.violations(html, STRUCTURAL):
            keys.setdefault(violation_key(name, headword, violation), []).append(where)
    return len(sides), keys


def test_every_note_type_and_template_is_rendered(all_current_keys):
    rendered, _ = all_current_keys
    pairs = variant_pairs.load_pairs()
    assert len(pairs) == 21 and len(variant_pairs.TEMPLATE_NAMES) == 3
    expected = len(pairs) * 3 * 2
    expected += len(current_immutable_rows()) * 2 * 2
    templates = mutable_words.TEMPLATE_COUNTS_BY_SHEET
    for sheet, rows in current_mutable_rows().items():
        if sheet == "Pronouns":
            expected += len(rows) * 2 * 2
            expected += sum(len(r.forms()) * 2 for r in rows) * 2
            continue
        expected += len(rows) * templates[sheet] * 2
        if sheet == "Verbs":
            expected -= sum(1 for r in rows if not r.perfective.strip()) * 2 * 2
            expected -= sum(1 for r in rows if not r.imperfective.strip()) * 2 * 2
    assert rendered == expected


def test_no_rendered_side_repeats_information(all_current_keys):
    _, keys = all_current_keys
    unexplained = sorted(set(keys) - set(ALLOWED) - set(OPEN))
    assert unexplained == []


def test_open_findings_still_reproduce_so_the_list_cannot_rot(all_current_keys):
    _, keys = all_current_keys
    assert sorted(set(OPEN) - set(keys)) == []


def test_allowed_pairs_still_reproduce_so_the_list_cannot_rot(all_current_keys):
    _, keys = all_current_keys
    assert sorted(set(ALLOWED) - set(keys)) == []


def test_allowed_and_open_are_disjoint_and_every_entry_has_a_reason():
    assert set(ALLOWED).isdisjoint(OPEN)
    assert all(reason for reason in {**ALLOWED, **OPEN}.values())
    assert all(STRUCTURAL_REASONS.values())


def test_inflection_cells_play_no_part_in_the_verdict():
    html = (
        '<div id="translation">house</div>'
        '<div class="detail-label">Plural</div><div class="detail-value">дома</div>'
        '<div class="detail-label">Genitive Sg</div>'
        '<div class="detail-value">дома</div>'
    )
    assert dedup.violations(html, STRUCTURAL) == []
    assert dedup.violations(
        html, dataclasses.replace(STRUCTURAL, ignored_labels=frozenset())
    )


SEEDED_CASES = {
    "ещё": {
        "row": "ещё",
        "overrides": {
            "English Distinction": "ongoing, or asking for more",
            "Additional Info": "Marks an ongoing status or asks for more",
        },
        "rules": {dedup.RULE_UNION},
    },
    "до": {
        "row": "до",
        "overrides": {"English Distinction": "Genitive", "Additional Info": "Genitive"},
        "rules": {dedup.RULE_CASE, dedup.RULE_CONTAINED},
    },
    "всё": {
        "row": "всё (particle)",
        "overrides": {
            "Translation": "still / all / constantly (keeps on)",
            "English Distinction": "keeps on",
        },
        "rules": {dedup.RULE_EQUAL, dedup.RULE_CONTAINED},
    },
}


def _rows_by_russian():
    return {row.russian: row for row in current_immutable_rows()}


def _violations_of(bench, headword):
    return [
        violation
        for _, noted, _, html in bench.sides()
        if noted == headword
        for violation in dedup.violations(html, STRUCTURAL)
    ]


def _violation_rules(bench, headword):
    return {violation.rule for violation in _violations_of(bench, headword)}


@pytest.mark.parametrize("case", sorted(SEEDED_CASES))
def test_the_screenshot_cases_pass_as_shipped(case, tmp_path):
    spec = SEEDED_CASES[case]
    bench = Bench(str(tmp_path))
    try:
        bench.add_immutable(_rows_by_russian()[spec["row"]])
        assert _violation_rules(bench, strip_qualifier(spec["row"])) == set()
    finally:
        bench.close()


@pytest.mark.parametrize("case", sorted(SEEDED_CASES))
def test_the_screenshot_cases_fail_when_their_old_duplicate_is_restored(case, tmp_path):
    spec = SEEDED_CASES[case]
    seeded = {**dict.fromkeys(word_meanings.FIELD_NAMES, ""), **spec["overrides"]}
    bench = Bench(str(tmp_path))
    try:
        bench.add_immutable(_rows_by_russian()[spec["row"]], seeded)
        rules = _violation_rules(bench, strip_qualifier(spec["row"]))
    finally:
        bench.close()
    assert spec["rules"] <= rules


def test_a_seeded_second_case_name_is_caught_on_a_case_pill_card(tmp_path):
    bench = Bench(str(tmp_path))
    try:
        row = _rows_by_russian()["до"]
        bench.add_immutable(row, {"Additional Info": "takes the Genitive"})
        rules = _violation_rules(bench, "до")
    finally:
        bench.close()
    assert dedup.RULE_CASE in rules


def test_the_distinction_table_is_untouched_by_the_seeded_runs():
    assert distinction.english_distinction("до") != "Genitive"


def test_a_seeded_repeat_on_a_pair_note_is_reported(tmp_path):
    pair = next(p for p in variant_pairs.load_pairs() if p.headword == "в / во")
    seeded = {
        "Translation": "seeded marker",
        "Additional Info": "seeded marker",
        **dict.fromkeys(word_meanings.FIELD_NAMES, ""),
    }
    bench = Bench(str(tmp_path))
    try:
        bench.add_pair(pair, seeded)
        sides = bench.sides()
    finally:
        bench.close()
    hits = [
        violation_key(name, headword, violation)
        for name, headword, _, html in sides
        for violation in dedup.violations(html, STRUCTURAL)
    ]
    assert any(
        key[0] == "Variant Pairs" and key[1] == "в" and "seeded marker" in key[3]
        for key in hits
    )


def _ved_overrides(uses=VED_USES, note=""):
    return {
        "Translation": VED_TRANSLATION,
        "English Distinction": VED_CUE,
        "Additional Info": note,
        "Examples": "",
        **meaning_values(VED_CORE_IDEA, uses),
    }


def _ved_row():
    return next(
        row
        for row in current_immutable_rows()
        if (row.pos, row.russian) == ("Particles", "ведь")
    )


def _ved_violations(directory, uses, note=""):
    bench = Bench(str(directory))
    try:
        bench.add_immutable(_ved_row(), _ved_overrides(uses, note))
        html = [side for *_, side in bench.sides()]
        found = _violations_of(bench, "ведь")
    finally:
        bench.close()
    assert any("use-row" in side for side in html)
    return found


def _renamed(index, name):
    uses = list(VED_USES)
    uses[index] = (name, *uses[index][1:])
    return tuple(uses)


def test_the_ved_sample_passes(tmp_path):
    assert _ved_violations(tmp_path, VED_USES) == []


def test_a_use_name_equal_to_the_old_note_is_reported(tmp_path):
    found = _ved_violations(tmp_path, VED_USES, note=VED_USES[0][0])
    assert dedup.RULE_EQUAL in {violation.rule for violation in found}


def test_a_use_name_equal_to_another_use_name_is_reported(tmp_path):
    found = _ved_violations(tmp_path, _renamed(2, VED_USES[0][0]))
    assert dedup.RULE_EQUAL in {violation.rule for violation in found}


def _rules(html, exemptions=STRUCTURAL):
    return [violation.rule for violation in dedup.violations(html, exemptions)]


def test_use_markup_gets_its_own_kinds_and_is_never_joined():
    html = use_row("Backing up", "since", "Accusative") + (
        '<div class="use-ru">russian line</div><div class="use-en">english line</div>'
        '<div class="watch-label">Watch out</div>'
    )
    found = [(segment.kind, segment.text) for segment in dedup.segments(html)]
    assert (dedup.USE_NAME, "Backing up") in found
    assert (dedup.USE_ENGLISH, "since") in found
    assert (dedup.USE_CASE, "Accusative") in found
    assert (dedup.EXAMPLES, "russian line") in found
    assert (dedup.EXAMPLES, "english line") in found
    assert {kind for kind, text in found if text == "Watch out"} <= {dedup.LABEL}
    assert (
        _rules(
            '<div class="watch-label">Watch out</div>'
            '<div id="translation">watch out</div>'
        )
        == []
    )
    assert not [text for _, text in found if "Backing up" in text and "since" in text]
    assert (dedup.USE_NAME, dedup.USE_ENGLISH, dedup.USE_CASE) == (
        "use-name",
        "use-english",
        "use-case",
    )


def _front(body):
    return f'<div id="front">{body}</div>'


def _back(body):
    return f'<div id="back">{body}</div>'


def _uses(*rows):
    return f'<div id="uses">{"".join(rows)}</div>'


def _examples(*rows):
    blocks = "".join(f'<div class="use-block">{row}</div>' for row in rows)
    return f'<div id="use-examples">{blocks}</div>'


_CORE = '<div id="core-idea">a thing already known</div>'
_ROW = use_row("asking", "so", "Accusative")
_FRONT_COPIES = {
    "translation": '<div id="translation">yes</div>',
    "prompt-hint": '<div id="prompt-hint">(asking)</div>',
    "pills": (
        '<div class="case-pills" data-case="Accusative">'
        '<span class="case-pill">Accusative</span></div>'
    ),
    "uses": _uses(_ROW),
}
_REPEATED_BY = {
    "translation": "yes",
    "prompt-hint": "asking",
    "pills": "takes accusative",
    "uses": "asking",
}


def _note(text):
    return f'<div id="additional-info">{text}</div>'


@pytest.mark.parametrize("element", sorted(_FRONT_COPIES))
def test_the_front_copy_beside_a_core_idea_is_not_read_on_an_answer_side(element):
    copy = _FRONT_COPIES[element]
    back = _back(_note(_REPEATED_BY[element]))
    assert _rules(_front(copy + _CORE) + back) == []
    assert _rules(_front(copy) + back) != []


def test_the_front_copies_are_read_on_a_question_side():
    html = _FRONT_COPIES["translation"] + _CORE + _note("yes")
    assert dedup.RULE_EQUAL in _rules(_front(html))


def test_the_uses_list_of_the_back_is_read():
    html = _front(_CORE + _uses(_ROW)) + _back(
        _uses(_ROW) + '<div id="additional-info">asking</div>'
    )
    assert dedup.RULE_EQUAL in _rules(html)


@pytest.mark.parametrize("holder", [_front, _back], ids=["front", "back"])
@pytest.mark.parametrize(
    "hidden",
    [
        '<div id="translation">so</div>',
        '<div id="prompt-hint">(asking)</div>',
        _FRONT_COPIES["pills"] * 2,
    ],
    ids=["translation", "prompt-hint", "pills"],
)
def test_a_container_with_a_uses_list_hides_its_old_rows(holder, hidden):
    row = use_row("asking", "so")
    assert _rules(holder(hidden + _uses(row))) == []
    assert _rules(holder(hidden + row)) != []


def test_a_uses_list_hides_nothing_in_the_other_container():
    html = _front(_uses(use_row("asking", "so"))) + _back(
        '<div id="translation">so</div>'
    )
    assert dedup.RULE_EQUAL in _rules(html)


@pytest.mark.parametrize("holder", [_front, _back], ids=["front", "back"])
def test_the_russian_cue_row_is_read_beside_a_uses_list(holder):
    html = '<span id="russian-distinction">(asking)</span>' + _uses(
        use_row("asking", "so")
    )
    assert dedup.RULE_EQUAL in _rules(holder(html))


@pytest.mark.parametrize("holder", [_front, _back], ids=["front", "back"])
def test_a_use_english_in_the_examples_is_not_read(holder):
    html = '<div id="prompt-hint">(asking)</div>' + _examples(
        use_row("Backing up", "asking")
    )
    assert _rules(holder(html)) == []


@pytest.mark.parametrize("holder", [_front, _back], ids=["front", "back"])
def test_a_use_english_in_the_uses_list_is_read(holder):
    html = _uses(use_row("Backing up", "asking"), use_row("Agreeing", "asking"))
    assert dedup.RULE_EQUAL in _rules(holder(html))


def test_the_name_of_a_use_in_the_examples_is_read():
    html = '<div id="prompt-hint">(asking)</div>' + _examples(use_row("asking", "so"))
    assert dedup.RULE_EQUAL in _rules(_back(html))


_TOWARD = use_row("Toward", "to", "Accusative")
_RETURN = use_row("In return", "for", "Accusative")


@pytest.mark.parametrize(
    "rows", [(_TOWARD, _RETURN), (use_row("Toward", "to"), use_row("Behind", "at"))]
)
def test_a_use_may_show_in_the_list_and_in_its_own_example_block(rows):
    assert _rules(_back(_uses(*rows) + _examples(*rows))) == []


def test_a_second_example_row_of_one_use_is_reported():
    html = _uses(_TOWARD, _RETURN) + _examples(_TOWARD, _TOWARD)
    assert dedup.RULE_EQUAL in _rules(_back(html))


def test_an_example_row_with_another_case_is_reported():
    html = _uses(_TOWARD) + _examples(use_row("Toward", "to", "Instrumental"))
    assert dedup.RULE_EQUAL in _rules(_back(html))


def test_example_rows_repeat_without_a_shown_uses_list():
    assert dedup.RULE_EQUAL in _rules(_back(_examples(_TOWARD, _TOWARD)))


def test_a_use_name_repeated_in_prose_is_reported_beside_its_example_block():
    html = (
        _uses(_TOWARD) + '<div id="additional-info">Toward</div>' + _examples(_TOWARD)
    )
    assert _rules(_back(html)).count(dedup.RULE_EQUAL) == 1


_MARKER = "seeded marker phrase"
_FRONT_CORE = _front(f'<div id="core-idea">{_MARKER}</div>')
_BACK = '<div id="back">{}</div>'
_INFO_CORE = f'<div class="info-core">{_MARKER}</div>'


def _info(body):
    return f'<div id="additional-info">{body}</div>'


def test_the_core_idea_element_is_read_on_a_question_side():
    html = _front(
        f'<div id="core-idea">{_MARKER}</div><div id="translation">{_MARKER}</div>'
    )
    assert _rules(html) == [dedup.RULE_EQUAL]


def test_the_core_idea_element_is_not_read_on_an_answer_side():
    html = _FRONT_CORE + _BACK.format(f'<div id="translation">{_MARKER}</div>')
    assert _rules(html) == []


def test_the_hidden_front_copy_does_not_count_beside_the_info_core():
    assert _rules(_FRONT_CORE + _BACK.format(_info(_INFO_CORE))) == []


@pytest.mark.parametrize("front", ["", _FRONT_CORE], ids=["russian", "english"])
@pytest.mark.parametrize(
    "back",
    [
        _info(_INFO_CORE + _MARKER),
        f'<div id="translation">{_MARKER}</div>' + _info(_INFO_CORE),
    ],
    ids=["note", "translation"],
)
def test_a_repeat_of_the_info_core_is_reported_once(front, back):
    rules = _rules(front + _BACK.format(back))
    assert rules.count(dedup.RULE_EQUAL) == 1
    assert rules == _rules(_BACK.format(back))


@pytest.mark.parametrize(
    "field,uses",
    [("Additional Info", VED_USES), ("Translation", VED_USES[:1])],
    ids=["note", "one-use-translation"],
)
def test_a_repeated_core_idea_is_reported_once_on_each_rendered_side(
    field, uses, tmp_path
):
    overrides = {
        **_ved_overrides(),
        **meaning_values(_MARKER, uses),
        field: _MARKER,
    }
    bench = Bench(str(tmp_path))
    try:
        bench.add_immutable(_ved_row(), overrides)
        sides = bench.sides()
    finally:
        bench.close()
    answers = [html for _, _, where, html in sides if where.endswith("/a")]
    assert len(answers) == 2
    assert all('class="info-core"' in html for html in answers)
    assert any('id="core-idea"' in html for html in answers)
    for html in answers:
        hits = [
            violation
            for violation in dedup.violations(html, STRUCTURAL)
            if _MARKER in map(dedup.normalize, violation.texts)
        ]
        assert [v.rule for v in hits].count(dedup.RULE_EQUAL) == 1


_PAIR_USES = (
    ("Zorvak", "blimple", "", "Первый пример.", "Quendle."),
    ("Mastrid", "frondle", "", "Второй пример.", "Yarbik."),
)


@pytest.mark.parametrize("count", [1, 2], ids=["one-use", "two-uses"])
def test_all_pair_notes_with_a_meaning_hold_everything_once(count, tmp_path):
    pairs = variant_pairs.load_pairs()
    values = meaning_values("Plimsoll gadroon", _PAIR_USES[:count], "Snarvel")
    bench = Bench(str(tmp_path))
    try:
        for pair in pairs:
            bench.add_pair(pair, {**values, "Additional Info": "", "Examples": ""})
        sides = bench.sides()
    finally:
        bench.close()
    assert len(pairs) == 21 and len(sides) == 21 * 3 * 2
    assert all(
        'class="info-core"' in html
        for _, _, where, html in sides
        if where.endswith("/a")
    )
    unexplained = [
        (headword, where, violation)
        for name, headword, where, html in sides
        for violation in dedup.violations(html, STRUCTURAL)
        if violation_key(name, headword, violation) not in {*ALLOWED, *OPEN}
    ]
    assert unexplained == []


def test_two_uses_may_govern_the_same_case():
    html = use_row("Toward", "to", "Accusative") + use_row(
        "In return", "for", "Accusative"
    )
    assert _rules(html) == []
    strict = dataclasses.replace(STRUCTURAL, equal_skip_kind_pairs=frozenset())
    assert _rules(html, strict)


def test_use_case_hits_of_one_name_count_once_beside_prose():
    html = (
        '<div id="additional-info">takes accusative</div>'
        + use_row("Toward", "to", "Accusative")
        + use_row("In return", "for", "Accusative")
    )
    assert _rules(html).count(dedup.RULE_CASE) == 1


@pytest.mark.parametrize("sense_first", [True, False], ids=["before", "after"])
def test_a_use_translating_as_a_sense_is_reported_in_either_order(sense_first):
    parts = ['<div id="translation">yes / right</div>', use_row("Checking", "right")]
    html = "".join(parts if sense_first else parts[::-1])
    assert dedup.RULE_EQUAL in _rules(html)
    assert (dedup.SENSE, dedup.USE_ENGLISH) not in STRUCTURAL.equal_skip_kind_pairs
    skipping = dataclasses.replace(
        STRUCTURAL,
        equal_skip_kind_pairs=STRUCTURAL.equal_skip_kind_pairs
        | {(dedup.SENSE, dedup.USE_ENGLISH)},
    )
    assert dedup.RULE_EQUAL not in _rules(html, skipping)


def test_a_use_is_compared_with_every_earlier_segment_not_only_the_first():
    skipping = dataclasses.replace(
        STRUCTURAL,
        equal_skip_kind_pairs=STRUCTURAL.equal_skip_kind_pairs
        | {(dedup.SENSE, dedup.USE_ENGLISH)},
    )
    html = (
        '<div id="translation">yes / right</div>'
        + use_row("Checking", "right")
        + use_row("Agreeing", "right")
    )
    assert dedup.RULE_EQUAL in _rules(html, skipping)


def test_strip_use_pills_removes_only_the_pill_spans():
    row = use_row("Toward", "to", "Accusative")
    bare = use_row("Toward", "to")
    assert dedup.strip_use_pills(row + row) == bare + bare
    assert dedup.strip_use_pills("Takes the accusative") == "Takes the accusative"
    tinted = '<span class="case-text case-accusative">into</span>'
    assert dedup.strip_use_pills(tinted) == tinted


_PILLS = (
    '<div class="case-pills" data-case="Accusative, Prepositional">'
    '<span class="case-pill">Accusative</span></div>'
)


@pytest.mark.parametrize(
    "html,rules",
    [
        ('<div id="translation">hot</div>', []),
        (
            '<div id="translation">hot (weather)</div>'
            '<div id="prompt-hint">(weather)</div>',
            ["equal", "contained"],
        ),
        (
            '<div id="translation">still / yet (ongoing)'
            "<br>more (asking for more)</div>"
            '<div id="prompt-hint">(ongoing, or asking for more)</div>',
            ["union"],
        ),
        ('<div id="translation">stay</div>' + _PILLS, []),
        (
            '<div id="translation">stay</div>' + _PILLS + _PILLS,
            ["equal", "equal", "case-name", "case-name"],
        ),
        (
            '<div id="translation">stay</div>'
            '<div id="additional-info">takes accusative</div>' + _PILLS,
            ["case-name"],
        ),
        (
            '<div id="translation">hot</div><script>var x = "hot";</script>'
            '<span class="hidden">hot</span>',
            [],
        ),
        ('<div id="translation">hot</div><div id="examples">hot hot</div>', []),
    ],
)
def test_rules_on_small_sides(html, rules):
    assert [v.rule for v in dedup.violations(html, STRUCTURAL)] == rules


def test_segments_split_gloss_into_senses_parentheticals_and_the_whole():
    found = dedup.segments('<div id="translation">still / yet (ongoing)<br>more</div>')
    assert [(s.kind, s.text) for s in found] == [
        (dedup.GLOSS_ALL, "still / yet (ongoing)"),
        (dedup.PAREN, "ongoing"),
        (dedup.SENSE, "still"),
        (dedup.SENSE, "yet"),
        (dedup.GLOSS_ALL, "more"),
        (dedup.SENSE, "more"),
    ]


PRONOUN_CASE_CARDS = 552


def test_case_cards_render_two_sides_for_every_filled_cell(tmp_path):
    rows = current_mutable_rows()["Pronouns"]
    assert sum(len(r.forms()) * 2 for r in rows) == PRONOUN_CASE_CARDS
    bench = Bench(str(tmp_path))
    try:
        bench.add_all_current()
        sides = bench.sides()
    finally:
        bench.close()
    case_sides = [
        where
        for name, _headword, where, _html in sides
        if "Pronoun" in name and int(re.match(r"card(\d+)/", where).group(1)) >= 3
    ]
    assert len(case_sides) == PRONOUN_CASE_CARDS * 2


DRAFT_PAIR = ("Prepositions", "в / во")


def _scratch_collection(directory, note=""):
    """The two note types as the live collection holds them, one word each."""
    pair = next(
        p for p in variant_pairs.load_pairs() if (p.deck_leaf, p.headword) == DRAFT_PAIR
    )
    bench = Bench(str(directory))
    try:
        bench.immutable = without_meaning_layout(bench.col, bench.immutable)
        bench.pair = without_meaning_layout(bench.col, bench.pair)
        bench.add_immutable(
            _ved_row(), {"English Distinction": VED_CUE, "Additional Info": note}
        )
        bench.add_pair(pair)
    finally:
        bench.close()
    return bench.path


def _draft(directory, core_idea=VED_CORE_IDEA, extra=(), pair_use="Place"):
    names = [name for name, *_ in VED_USES]
    meanings = [
        meaning("Particles", "ведь", **{"Core Idea": core_idea, "Approved": ""}),
        meaning(*DRAFT_PAIR, **{"Core Idea": "Being within a place or a moment"}),
    ]
    examples = ("Он ведь уста'л.", "Ведь я знал.", "Ты ведь тут?")
    uses = [
        use(
            "Particles",
            "ведь",
            order,
            name,
            example,
            English=sample[1],
        )
        for order, (name, sample, example) in enumerate(
            zip(names, VED_USES, examples, strict=True), start=1
        )
    ]
    uses += [
        use(*DRAFT_PAIR, order, name, example, "Prepositional", English=english)
        for order, name, example, english in (
            (1, pair_use, "Я в до'ме.", "inside"),
            (2, "Moment", "Я в ма'е.", "during"),
        )
    ]
    for section, russian, example in extra:
        meanings.append(meaning(section, russian))
        uses.append(use(section, russian, 1, "Behind", example, "Instrumental"))
    folder = directory / "draft"
    folder.mkdir()
    return write_tables(folder, meanings, uses)


def _run_check(tmp_path, capsys, note="", **draft):
    import check_meaning_draft

    scratch = tmp_path / "scratch"
    scratch.mkdir()
    collection = _scratch_collection(scratch, note)
    with open(collection, "rb") as handle:
        before = hashlib.sha256(handle.read()).hexdigest()
    folder = _draft(tmp_path, **draft)
    status = check_meaning_draft.main([str(folder), str(collection)])
    with open(collection, "rb") as handle:
        assert hashlib.sha256(handle.read()).hexdigest() == before
    captured = capsys.readouterr()
    return status, captured.out + captured.err


def test_check_draft_passes_a_clean_draft(tmp_path, capsys):
    status, output = _run_check(tmp_path, capsys)
    assert status == 0, output


def test_check_draft_names_a_repeat(tmp_path, capsys):
    name = VED_USES[0][0]
    status, output = _run_check(tmp_path, capsys, note=name)
    assert status == 1
    assert "ведь" in output
    assert name.lower() in output.lower()


def test_check_draft_names_a_repeat_on_a_pair_note(tmp_path, capsys):
    status, output = _run_check(
        tmp_path, capsys, pair_use="Being within a place or a moment"
    )
    assert status == 1
    assert "в / во" in output
    assert "being within a place or a moment" in output.lower()


def test_check_draft_names_a_case_name_in_free_text(tmp_path, capsys):
    status, output = _run_check(
        tmp_path, capsys, core_idea="Points back with the accusative"
    )
    assert status != 0
    assert "ведь" in output
    assert "accusative" in output.lower()


def test_check_draft_fails_on_a_word_missing_from_the_copy(tmp_path, capsys):
    status, output = _run_check(
        tmp_path, capsys, extra=[("Prepositions", "за", "Сад за до'мом.")]
    )
    assert status == 1
    assert "за" in output


def test_check_draft_returns_non_zero_on_a_broken_table(tmp_path, capsys):
    status, output = _run_check(tmp_path, capsys, core_idea="")
    assert status != 0
    assert "ведь" in output


def test_the_draft_tables_used_above_load_in_draft_mode(tmp_path):
    loaded = word_meanings.load_meanings(_draft(tmp_path), draft=True)
    assert set(loaded) == {("Particles", "ведь"), DRAFT_PAIR}
