"""Contract tests for ``anki_tools.immutable_words_plan`` (lane l1, Packet A
-- pure core; lane l3 packet re-derived counts/splits per section 6b).

Written from the lane contract's "Packet A -- pure core" section
(``.workflows/russian-immutable-words/.artifacts/contracts/l1.md``), plus
the plan and ask of record it points at, and -- for the split/override/
audio-field additions -- from the AUTHORITATIVE lane l3 contract
(``.workflows/russian-immutable-words/.artifacts/contracts/l3.md``,
sections 3 and 6b), which supersedes l1's row counts and multi-form catalog
where they disagree. The implementation under test
(``anki_tools/immutable_words_plan.py``) is never read by this file's
author -- every expectation below is derived from the contract text, not
from observed behaviour. Packet B (``immutable_words.py`` /
``test_immutable_words.py``) is a separate, parallel, equally blind packet
built against the same contract text; this file never touches Anki, the
``.anki2`` snapshot, or any note type at all -- it is the pure module's
test file only.

The real source document (``tests/data/source-word-list.md``, a
committed repo fixture copy) is read directly by a repo-relative path
below and used as fixture data for the parser tests; it is a plain input
document, not part of the implementation under test, so reading it does
not compromise the blindness this file is required to keep.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from itertools import groupby
from pathlib import Path

import pytest

from anki_tools import word_meanings
from anki_tools.anki_identity import base91 as _base91
from anki_tools.audio_naming import (
    SLOTS,
    audio_field_value,
    parse_audio_filenames,
    strip_stress,
)
from anki_tools.audio_naming import build_filename as shared_build_filename
from anki_tools.case_field import load_case_government
from anki_tools.immutable_words_plan import (
    _EMPTY_INFO,
    DECK_ROOT,
    FIELD_NAMES,
    GUID_PINS,
    POS_FIELD_VALUE,
    SUBDECK_LEAVES,
    TRANSLATION_OVERRIDES,
    SourceDocumentError,
    WordRow,
    all_subdeck_names,
    counts_by_deck,
    guid_for_row,
    parse_word_list,
    rewrite_audio_playback,
    strip_part_of_speech,
    subdeck_name,
)

REAL_SOURCE_PATH = Path(__file__).resolve().parent / "data" / "source-word-list.md"

# The five sections in document order, with the exact counts the real
# document contains after the l3 split/transform pass and lane l14's additions.
EXPECTED_SECTION_COUNTS = [
    ("Prepositions", 50),
    ("Conjunctions", 35),
    ("Particles", 55),
    ("Indeclinable Nouns", 32),
    ("Base Adverbs", 216),
]
EXPECTED_TOTAL_ROWS = sum(count for _, count in EXPECTED_SECTION_COUNTS)

EXPECTED_SUBDECK_PATHS = {
    "Prepositions": "Languages::Russian::3. Immutable Words::a. Prepositions",
    "Conjunctions": "Languages::Russian::3. Immutable Words::b. Conjunctions",
    "Particles": "Languages::Russian::3. Immutable Words::c. Particles & Interjections",
    "Indeclinable Nouns": (
        "Languages::Russian::3. Immutable Words::d. Indeclinable Nouns"
    ),
    "Base Adverbs": "Languages::Russian::3. Immutable Words::e. Base Adverbs",
}

# The 15 multi-form rows SURVIVING the l3 split/transform pass (contract
# l3.md section 6b): the original 17-entry catalog (l1.md) had two entries
# whose source strings no longer appear verbatim in the parsed output --
# "словно / будто" (was Conjunctions rank 16, now split into a standalone
# "словно" row) and "тоже / также" (was Conjunctions rank 18, now split
# into standalone "тоже" and "также" rows) -- both removed here. Every
# Conjunctions rank at/after the old rank 18 shifts by +1 because
# "тоже / также" expanded from 1 row to 2 (see l3.md section 3 for the
# renumbering algorithm); ranks below 16, and Prepositions/Particles
# (untouched by the split), keep their original numbers. The variant-pair
# rows (чтобы / чтоб, пусть / пускай) left the list, shifting later ranks by -1.
# (pos, rank, expected verbatim `.russian` value)
MULTI_FORM_ROWS = [
    ("Conjunctions", 21, "ни... ни..."),
    ("Conjunctions", 22, "то... то..."),
    ("Conjunctions", 24, "с тех пор, как"),
    ("Conjunctions", 25, "до того, как"),
    ("Conjunctions", 26, "перед тем, как"),
]


def test_multi_form_catalog_has_five_entries():
    """Sanity check on the test's own fixture data, not the implementation."""
    assert len(MULTI_FORM_ROWS) == 5


# ---------------------------------------------------------------------------
# Fixtures -- real document
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def real_source_text():
    with open(REAL_SOURCE_PATH, encoding="utf-8") as fh:
        return fh.read()


@pytest.fixture(scope="module")
def real_rows(real_source_text):
    return parse_word_list(real_source_text)


# ---------------------------------------------------------------------------
# Fixtures -- small inline markdown, deliberately smaller than the real
# 152-row document, proving the parser does not hardcode 43/35/43/42.
# ---------------------------------------------------------------------------


def _build_fixture_doc(section_word_counts):
    """Build a minimal markdown document with the same "### <name> (...)"
    heading / pipe-table shape as the real source, but arbitrary (small)
    row counts per section, in the given order.
    """
    parts = []
    for name, count in section_word_counts.items():
        lines = [
            f"### {name} (test)",
            "Intro sentence for this section.",
            "",
            "| Rank | Russian | English |",
            "|---|---|---|",
        ]
        for i in range(1, count + 1):
            lines.append(f"| {i} | слово{i} | word{i} |")
        parts.append("\n".join(lines))
    return "\n\n".join(parts) + "\n"


SMALL_FIXTURE_COUNTS = [
    ("Prepositions", 2),
    ("Conjunctions", 1),
    ("Particles", 1),
    ("Indeclinable Nouns", 1),
    ("Base Adverbs", 1),
]
SMALL_FIXTURE = _build_fixture_doc(dict(SMALL_FIXTURE_COUNTS))


def _remove_section(text, heading_name):
    """Delete a "### <heading_name> (...)" section, heading through its
    table, up to (but not including) the next "### " heading or EOF.
    """
    pattern = re.compile(
        rf"^### {re.escape(heading_name)} \(.*?\)\n.*?(?=^### |\Z)",
        re.MULTILINE | re.DOTALL,
    )
    new_text, count = pattern.subn("", text)
    assert count == 1, (
        f"fixture setup: expected to remove exactly one {heading_name!r} section"
    )
    return new_text


# ---------------------------------------------------------------------------
# parse_word_list -- real document
# ---------------------------------------------------------------------------


def test_parse_real_document_total_row_count(real_rows):
    assert len(real_rows) == EXPECTED_TOTAL_ROWS == 388


def test_parse_real_document_section_order_counts_and_ranks(real_rows):
    """Sections appear in document order with the exact known counts, and
    within each section rows are in rank order starting at 1.
    """
    grouped = [
        (pos, list(group)) for pos, group in groupby(real_rows, key=lambda r: r.pos)
    ]

    assert [pos for pos, _ in grouped] == [name for name, _ in EXPECTED_SECTION_COUNTS]
    for (name, expected_count), (pos, rows_in_section) in zip(
        EXPECTED_SECTION_COUNTS, grouped
    ):
        assert pos == name
        assert len(rows_in_section) == expected_count, (
            f"{name}: expected {expected_count} rows, got {len(rows_in_section)}"
        )
        assert [r.rank for r in rows_in_section] == list(range(1, expected_count + 1))


def test_parse_real_document_row_order_endpoints(real_rows):
    assert real_rows[0].pos == "Prepositions"
    assert real_rows[0].rank == 1
    assert real_rows[-1].pos == "Base Adverbs"
    assert real_rows[-1].rank == 216


@pytest.mark.parametrize(
    "pos,rank,expected_russian",
    MULTI_FORM_ROWS,
    ids=[f"{pos}-{rank}" for pos, rank, _ in MULTI_FORM_ROWS],
)
def test_multi_form_row_preserved_verbatim(real_rows, pos, rank, expected_russian):
    matches = [row for row in real_rows if row.pos == pos and row.rank == rank]
    assert len(matches) == 1, f"expected exactly one row for pos={pos!r} rank={rank}"
    assert matches[0].russian == expected_russian


def test_parse_real_document_part_two_produces_no_spurious_rows(real_rows):
    """Part 2 ("Generating Russian Audio with Anki Plugins" and its
    AwesomeTTS / HyperTTS / add-on-install subsections) has no tables and
    must not contribute rows or raise.
    """
    assert len(real_rows) == 388
    assert all(row.pos in SUBDECK_LEAVES for row in real_rows)


def test_parse_missing_section_raises_on_real_document(real_source_text):
    missing_particles = _remove_section(real_source_text, "Particles")
    with pytest.raises(SourceDocumentError):
        parse_word_list(missing_particles)


# ---------------------------------------------------------------------------
# parse_word_list -- small fixtures
# ---------------------------------------------------------------------------


def test_parse_small_fixture_counts():
    rows = parse_word_list(SMALL_FIXTURE)
    assert len(rows) == sum(count for _, count in SMALL_FIXTURE_COUNTS)

    grouped = [
        (pos, len(list(group))) for pos, group in groupby(rows, key=lambda r: r.pos)
    ]
    assert grouped == SMALL_FIXTURE_COUNTS


def test_parse_missing_section_raises_on_small_fixture():
    missing_conjunctions = _remove_section(SMALL_FIXTURE, "Conjunctions")
    with pytest.raises(SourceDocumentError):
        parse_word_list(missing_conjunctions)


# ---------------------------------------------------------------------------
# subdeck_name / all_subdeck_names
# ---------------------------------------------------------------------------


def test_deck_root_constant():
    assert DECK_ROOT == "Languages::Russian::3. Immutable Words"


def test_subdeck_leaves_order():
    assert list(SUBDECK_LEAVES) == [
        "Prepositions",
        "Conjunctions",
        "Particles",
        "Indeclinable Nouns",
        "Base Adverbs",
    ]


@pytest.mark.parametrize("pos,expected", EXPECTED_SUBDECK_PATHS.items())
def test_subdeck_name_exact_path(pos, expected):
    assert subdeck_name(pos) == expected


@pytest.mark.parametrize("pos", EXPECTED_SUBDECK_PATHS)
def test_subdeck_name_contains_dot_space(pos):
    # Load-bearing: both templates split the leaf on ". " to build the
    # card header (hard constraint 2 in the lane contract).
    assert ". " in subdeck_name(pos)


def test_all_subdeck_names_order():
    assert all_subdeck_names() == list(EXPECTED_SUBDECK_PATHS.values())


def test_subdeck_name_unknown_pos_raises():
    with pytest.raises(Exception):
        subdeck_name("Verbs")


def test_subdeck_name_rejects_a_near_miss_of_a_real_section():
    """A real section's name minus a word is still not that section.

    Guards the sloppy-lookup failure mode directly: `subdeck_name` keys off
    the exact heading text, so "Adverbs" must be rejected even though
    "Base Adverbs" exists.
    """
    with pytest.raises(Exception):
        subdeck_name("Adverbs")


# ---------------------------------------------------------------------------
# strip_part_of_speech
# ---------------------------------------------------------------------------

TEMPLATE_WITH_POS_DIV = """\
<div class="card">
  <div id="russian">{{Russian}}</div>
  <div id="part-of-speech">{{Part of Speech}}</div>
  <div id="translation">{{Translation}}</div>
</div>
"""

TEMPLATE_WITHOUT_POS_DIV = """\
<div class="card">
  <div id="russian">{{Russian}}</div>
  <div id="translation">{{Translation}}</div>
</div>
"""


def test_strip_part_of_speech_removes_div():
    result = strip_part_of_speech(TEMPLATE_WITH_POS_DIV)
    assert "part-of-speech" not in result
    assert "{{Part of Speech}}" not in result


def test_strip_part_of_speech_noop_when_absent():
    assert strip_part_of_speech(TEMPLATE_WITHOUT_POS_DIV) == TEMPLATE_WITHOUT_POS_DIV


def test_strip_part_of_speech_idempotent():
    once = strip_part_of_speech(TEMPLATE_WITH_POS_DIV)
    twice = strip_part_of_speech(once)
    assert twice == once


# ---------------------------------------------------------------------------
# rewrite_audio_playback
# ---------------------------------------------------------------------------

TEMPLATE_WITH_AUDIO_DIV = """\
<div class="card">
  <div id="russian">{{Russian}}</div>
  <div id="audio">{{Audio}}</div>
  <div id="translation">{{Translation}}</div>
</div>
"""

TEMPLATE_WITHOUT_AUDIO_DIV = """\
<div class="card">
  <div id="translation">{{Translation}}</div>
</div>
"""


def test_rewrite_audio_playback_marker_vocabulary_present():
    result = rewrite_audio_playback(TEMPLATE_WITH_AUDIO_DIV)
    for marker in (
        'id="audio-data"',
        "{{Audio}}",
        'class="hidden"',
        "<script",
        "Math.random",
        "autoplay",
        "<button",
    ):
        assert marker in result, f"expected marker {marker!r} in rewritten template"


def test_rewrite_audio_playback_removes_original_literal_block():
    result = rewrite_audio_playback(TEMPLATE_WITH_AUDIO_DIV)
    assert '<div id="audio">{{Audio}}</div>' not in result


def test_rewrite_audio_playback_never_emits_sound_tag_syntax():
    result = rewrite_audio_playback(TEMPLATE_WITH_AUDIO_DIV)
    assert "[sound:" not in result


def test_rewrite_audio_playback_idempotent():
    once = rewrite_audio_playback(TEMPLATE_WITH_AUDIO_DIV)
    twice = rewrite_audio_playback(once)
    assert twice == once


def test_rewrite_audio_playback_noop_when_absent():
    result = rewrite_audio_playback(TEMPLATE_WITHOUT_AUDIO_DIV)
    assert result == TEMPLATE_WITHOUT_AUDIO_DIV


def test_rewrite_audio_playback_byte_identical_to_pre_hoist_golden():
    golden_path = (
        Path(__file__).resolve().parent / "data" / "immutable_audio_block.html"
    )
    golden = golden_path.read_text(encoding="utf-8")
    assert rewrite_audio_playback('<div id="audio">{{Audio}}</div>\n') == golden


# --- New contract tests (lane l5): the "Show Answer plays a second, ---
# different voice" fix. Derived entirely from
# `.workflows/russian-immutable-words/.artifacts/contracts/l5.md` -- the
# implementation (`anki_tools/immutable_words_plan.py`) is never read.

# A "Card 2"-shaped fixture (contract l5.md: the audio div's only
# appearance is inside the answer-side `#back` block, deliberately
# different in shape from TEMPLATE_WITH_AUDIO_DIV above) used to re-derive
# the idempotency/no-op/marker-vocabulary guarantees on a fresh fixture, per
# l5.md section "New tests required ... A.3".
TEMPLATE_WITH_AUDIO_DIV_ANSWER_SIDE = """\
<div class="card">
  {{FrontSide}}
  <hr id="answer">
  <div id="back">
    <div id="audio">{{Audio}}</div>
  </div>
</div>
"""

TEMPLATE_WITHOUT_AUDIO_DIV_ANSWER_SIDE = """\
<div class="card">
  {{FrontSide}}
  <hr id="answer">
  <div id="back">
    <div id="translation">{{Translation}}</div>
  </div>
</div>
"""


def test_rewrite_audio_playback_defers_via_settimeout_and_checks_back_marker():
    # l5.md "New tests required" A.1: the rewrite must defer its work and
    # branch on an answer-side marker.
    result = rewrite_audio_playback(TEMPLATE_WITH_AUDIO_DIV)
    assert "setTimeout" in result
    assert 'getElementById("back")' in result


def test_rewrite_audio_playback_autoplay_is_computed_not_constant():
    # l5.md "New tests required" A.2: `audio.autoplay = true;` unconditionally
    # is exactly the defect this lane fixes and must not appear literally.
    result = rewrite_audio_playback(TEMPLATE_WITH_AUDIO_DIV)
    assert re.search(r"\.autoplay\s*=\s*true\s*;", result) is None


def test_rewrite_audio_playback_marker_vocabulary_present_on_answer_side_fixture():
    # l5.md A.3: re-derive marker vocabulary on a fresh, differently-shaped
    # fixture (Card 2's shape -- audio div lives only inside `#back`).
    result = rewrite_audio_playback(TEMPLATE_WITH_AUDIO_DIV_ANSWER_SIDE)
    for marker in (
        'id="audio-data"',
        "{{Audio}}",
        'class="hidden"',
        "<script",
        "setTimeout",
        "Math.random",
        "autoplay",
        "<button",
        'getElementById("back")',
        "__immutableWordsAudioChoice",
    ):
        assert marker in result, f"expected marker {marker!r} in rewritten template"


def test_rewrite_audio_playback_removes_original_literal_block_on_answer_side_fixture():
    result = rewrite_audio_playback(TEMPLATE_WITH_AUDIO_DIV_ANSWER_SIDE)
    assert '<div id="audio">{{Audio}}</div>' not in result


def test_rewrite_audio_playback_never_emits_sound_tag_syntax_on_answer_side_fixture():
    # l5.md A.3: "no `[sound:`" must keep holding on the new output.
    result = rewrite_audio_playback(TEMPLATE_WITH_AUDIO_DIV_ANSWER_SIDE)
    assert "[sound:" not in result


def test_rewrite_audio_playback_idempotent_on_answer_side_fixture():
    # l5.md A.3: idempotency must hold for the new script too, re-derived on
    # a fresh fixture (not just the module's original TEMPLATE_WITH_AUDIO_DIV).
    once = rewrite_audio_playback(TEMPLATE_WITH_AUDIO_DIV_ANSWER_SIDE)
    twice = rewrite_audio_playback(once)
    assert twice == once


def test_rewrite_audio_playback_noop_when_absent_on_answer_side_fixture():
    # l5.md A.3: "no-op when absent" re-derived on a fresh fixture.
    result = rewrite_audio_playback(TEMPLATE_WITHOUT_AUDIO_DIV_ANSWER_SIDE)
    assert result == TEMPLATE_WITHOUT_AUDIO_DIV_ANSWER_SIDE


# --- Part B: behavioral tests that actually execute the emitted <script> in
# Node, against a minimal hand-written DOM shim (no jsdom, no npm deps), per
# l5.md "New tests required" section B. ---

DEFAULT_AUDIO_FILES = ["a.mp3", "b.mp3", "c.mp3"]


@pytest.fixture(scope="module")
def node_executable():
    """Locate `node` the way a developer shell would (l5.md section B: via
    `shutil.which`, never a hardcoded nvm path), and actually try
    `node --version` before deciding it is unusable -- skip, don't assume."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node not found on PATH; cannot run behavioral JS tests")
    probe = subprocess.run([node, "--version"], capture_output=True, text=True)
    if probe.returncode != 0:
        pytest.skip(
            f"`node --version` failed (rc={probe.returncode}); "
            "cannot run behavioral JS tests"
        )
    return node


def _extract_script_body(rewritten_template: str) -> str:
    """Slice out the JS body between the first `<script>` and the last
    `</script>` in the rewritten template (l5.md section B: "regex or simple
    string slicing ... is sufficient")."""
    start = rewritten_template.index("<script>") + len("<script>")
    end = rewritten_template.rindex("</script>")
    assert start < end, "expected a <script>...</script> block in rewritten output"
    return rewritten_template[start:end]


def _build_harness(
    *,
    script_body: str,
    audio_files,
    back_present: bool,
    inside_back: bool,
    preseeded_choice,
    forced_random: float,
) -> str:
    """Build a standalone Node source file: a minimal hand-written DOM/window/
    setTimeout/Math.random shim (l5.md section B), followed by the extracted
    script body verbatim, followed by a probe that reports the resulting
    state as JSON via console.log. Built by string concatenation (never
    str.format/%-substitution over the untrusted script body, whose braces
    would collide with a format template)."""
    lines = [
        "var __audioSrcs = " + json.dumps(list(audio_files)) + ";",
        "var __audioDataEl = {",
        "  getElementsByTagName: function (tag) {",
        '    if (tag !== "audio") { return []; }',
        "    return __audioSrcs.map(function (s) {",
        "      return { getAttribute: function (a) {",
        '        return a === "src" ? s : null;',
        "      } };",
        "    });",
        "  },",
        "};",
        "var __audioContainerEl = { _children: [], appendChild: function (el) {",
        '  if (el.tagName === "audio") { __createdPlayer = el; }',
        "  this._children.push(el);",
        "} };",
        "var __insideBack = " + ("true" if inside_back else "false") + ";",
        "var __backEl = "
        + ("true" if back_present else "false")
        + " ? { contains: function (el) { return __insideBack; } } : null;",
        "",
        "var __createdPlayer = null;",
        "",
        "var document = {",
        "  getElementById: function (id) {",
        '    if (id === "audio-data") { return __audioDataEl; }',
        '    if (id === "audio") { return __audioContainerEl; }',
        '    if (id === "back") { return __backEl; }',
        '    if (id === "audio-player") { return __createdPlayer; }',
        "    return null;",
        "  },",
        "  createElement: function (tag) {",
        "    return {",
        "      tagName: tag,",
        "      _listeners: {},",
        "      src: undefined,",
        "      autoplay: undefined,",
        "      textContent: undefined,",
        "      currentTime: undefined,",
        "      playCount: 0,",
        "      addEventListener: function (event, handler) {",
        "        this._listeners[event] = handler;",
        "      },",
        "      play: function () {",
        "        this.playCount += 1;",
        "      },",
        "    };",
        "  },",
        "};",
        "",
        "var window = { __immutableWordsAudioChoice: "
        + json.dumps(preseeded_choice)
        + " };",
        "",
        "var setTimeout = function (fn, ms) { fn(); };",
        "",
        "Math.random = function () { return " + repr(float(forced_random)) + "; };",
        "",
        script_body,
        "",
        "var __audioEl = null;",
        "var __buttonEl = null;",
        "__audioContainerEl._children.forEach(function (c) {",
        '  if (c.tagName === "audio") { __audioEl = c; }',
        '  if (c.tagName === "button") { __buttonEl = c; }',
        "});",
        "",
        "var __fallbackSrc = null;",
        "if (__audioEl && __audioEl.onerror) {",
        "  var __bustedSrc = __audioEl.src;",
        "  var __playsBefore = __audioEl.playCount;",
        "  __audioEl.onerror();",
        "  __fallbackSrc = __audioEl.src;",
        "  __audioEl.src = __bustedSrc;",
        "  __audioEl.playCount = __playsBefore;",
        "}",
        "",
        "var __result = {",
        "  audioCreated: !!__audioEl,",
        "  audioSrc: __audioEl ? __audioEl.src : null,",
        "  audioFallbackSrc: __fallbackSrc,",
        "  audioAutoplay: __audioEl ? __audioEl.autoplay : null,",
        "  choiceGlobal: window.__immutableWordsAudioChoice,",
        "  buttonCreated: !!__buttonEl,",
        "  audioCurrentTimeAfterClick: null,",
        "  audioPlayCountAfterClick: null,",
        "};",
        "",
        'if (__buttonEl && typeof __buttonEl._listeners.click === "function") {',
        "  __audioEl.currentTime = 999;",
        "  __buttonEl._listeners.click();",
        "  __result.audioCurrentTimeAfterClick = __audioEl.currentTime;",
        "  __result.audioPlayCountAfterClick = __audioEl.playCount;",
        "}",
        "",
        "console.log(JSON.stringify(__result));",
    ]
    return "\n".join(lines)


def _run_audio_script_scenario(
    node,
    *,
    files,
    back_present,
    inside_back=False,
    preseeded_choice=None,
    forced_random,
):
    rewritten = rewrite_audio_playback(TEMPLATE_WITH_AUDIO_DIV)
    script_body = _extract_script_body(rewritten)
    harness = _build_harness(
        script_body=script_body,
        audio_files=files,
        back_present=back_present,
        inside_back=inside_back,
        preseeded_choice=preseeded_choice,
        forced_random=forced_random,
    )

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".js", delete=False, encoding="utf-8"
    ) as handle:
        handle.write(harness)
        script_path = handle.name
    try:
        completed = subprocess.run(
            [node, script_path], capture_output=True, text=True, check=True
        )
    finally:
        os.unlink(script_path)

    stdout_lines = [line for line in completed.stdout.splitlines() if line.strip()]
    assert stdout_lines, f"harness produced no stdout; stderr={completed.stderr!r}"
    return json.loads(stdout_lines[-1])


def test_rewrite_audio_playback_js_fresh_question_side_pick(node_executable):
    # l5.md section B scenario 1: no #back, no pre-seeded global -> fresh
    # random pick, autoplay true, global set to that pick.
    result = _run_audio_script_scenario(
        node_executable,
        files=DEFAULT_AUDIO_FILES,
        back_present=False,
        preseeded_choice=None,
        forced_random=0.0,  # floor(0.0 * 3) == 0 -> "a.mp3"
    )
    assert result["audioCreated"] is True
    assert result["audioAutoplay"] is True
    assert result["audioSrc"].startswith("a.mp3?v=")
    assert result["audioFallbackSrc"] == "a.mp3"
    assert result["choiceGlobal"] == "a.mp3"


def test_rewrite_audio_playback_js_duplicate_answer_side_reuses_choice(node_executable):
    # l5.md section B scenario 2: #back present, global pre-seeded to a
    # member of this render's files -> reuse it, autoplay false, even though
    # a fresh roll would (wrongly) pick a different file.
    result = _run_audio_script_scenario(
        node_executable,
        files=DEFAULT_AUDIO_FILES,
        back_present=True,
        preseeded_choice="b.mp3",
        forced_random=0.99,  # floor(0.99 * 3) == 2 -> would be "c.mp3" if rerolled
    )
    assert result["audioCreated"] is True
    assert result["audioAutoplay"] is False
    assert result["audioSrc"].startswith("b.mp3?v=")
    assert result["audioFallbackSrc"] == "b.mp3"
    assert result["choiceGlobal"] == "b.mp3"


def test_rewrite_audio_playback_js_answer_side_stale_global_from_other_note_rerolls(
    node_executable,
):
    # l5.md section B scenario 3 (Card 2's shape / "the trap"): the block
    # lives inside #back, and the stored global belongs to a DIFFERENT
    # note's file list -> must still be treated as a fresh pick.
    result = _run_audio_script_scenario(
        node_executable,
        files=DEFAULT_AUDIO_FILES,
        back_present=True,
        inside_back=True,
        preseeded_choice="stale-from-other-note.mp3",
        forced_random=0.4,  # floor(0.4 * 3) == 1 -> "b.mp3"
    )
    assert result["audioCreated"] is True
    assert result["audioAutoplay"] is True
    assert result["audioSrc"].startswith("b.mp3?v=")
    assert result["audioFallbackSrc"] == "b.mp3"
    assert result["choiceGlobal"] == "b.mp3"


def test_rewrite_audio_playback_js_answer_side_unset_global_also_rerolls(
    node_executable,
):
    # l5.md section B scenario 3, "either none was ever stored" variant:
    # inside #back, no global at all -> also a fresh pick.
    result = _run_audio_script_scenario(
        node_executable,
        files=DEFAULT_AUDIO_FILES,
        back_present=True,
        inside_back=True,
        preseeded_choice=None,
        forced_random=0.7,  # floor(0.7 * 3) == 2 -> "c.mp3"
    )
    assert result["audioCreated"] is True
    assert result["audioAutoplay"] is True
    assert result["audioSrc"].startswith("c.mp3?v=")
    assert result["audioFallbackSrc"] == "c.mp3"
    assert result["choiceGlobal"] == "c.mp3"


def test_rewrite_audio_playback_js_answer_side_own_notes_global_still_plays(
    node_executable,
):
    # The silence this block was reported for: an answer-side-only audio
    # div whose stored global is a member of THIS note's own file list --
    # left there by a sibling card, or by an earlier answer render of this
    # same card in the same session. Membership alone cannot tell that
    # apart from a {{FrontSide}} echo, so the pick was reused and never
    # played. Being inside #back is what distinguishes it.
    result = _run_audio_script_scenario(
        node_executable,
        files=DEFAULT_AUDIO_FILES,
        back_present=True,
        inside_back=True,
        preseeded_choice="b.mp3",
        forced_random=0.99,  # floor(0.99 * 3) == 2 -> "c.mp3"
    )
    assert result["audioCreated"] is True
    assert result["audioAutoplay"] is True
    assert result["audioSrc"].startswith("c.mp3?v=")
    assert result["audioFallbackSrc"] == "c.mp3"
    assert result["choiceGlobal"] == "c.mp3"


def test_rewrite_audio_playback_js_front_side_echo_is_silent_and_keeps_the_voice(
    node_executable,
):
    # The other half of the same discrimination: outside #back with #back
    # present is the {{FrontSide}} echo, which must stay silent on the
    # voice already heard rather than re-roll over it.
    result = _run_audio_script_scenario(
        node_executable,
        files=DEFAULT_AUDIO_FILES,
        back_present=True,
        inside_back=False,
        preseeded_choice="b.mp3",
        forced_random=0.99,
    )
    assert result["audioAutoplay"] is False
    assert result["audioSrc"].startswith("b.mp3?v=")
    assert result["audioFallbackSrc"] == "b.mp3"


def test_rewrite_audio_playback_js_a_stale_back_marker_cannot_silence_a_render(
    node_executable,
):
    # Hardening: #back present and the block outside it is the shape of a
    # {{FrontSide}} echo, but only a voice from THIS note's own list can
    # have been the one just heard. A global left by another note must
    # still play rather than being treated as already heard.
    result = _run_audio_script_scenario(
        node_executable,
        files=DEFAULT_AUDIO_FILES,
        back_present=True,
        inside_back=False,
        preseeded_choice="stale-from-other-note.mp3",
        forced_random=0.4,  # floor(0.4 * 3) == 1 -> "b.mp3"
    )
    assert result["audioAutoplay"] is True
    assert result["audioSrc"].startswith("b.mp3?v=")
    assert result["audioFallbackSrc"] == "b.mp3"


def test_rewrite_audio_playback_js_later_review_question_side_always_rerolls(
    node_executable,
):
    # l5.md section B scenario 4: a later review of the same card is still a
    # pure question-side render (#back absent) -> must reroll even though a
    # global from an earlier cycle is pre-seeded and belongs to this file
    # list; force Math.random to pick a DIFFERENT file than the pre-seeded
    # one to prove it's a genuine reroll, not a no-op that happens to match.
    result = _run_audio_script_scenario(
        node_executable,
        files=DEFAULT_AUDIO_FILES,
        back_present=False,
        preseeded_choice="a.mp3",
        forced_random=0.99,  # floor(0.99 * 3) == 2 -> "c.mp3", not "a.mp3"
    )
    assert result["audioAutoplay"] is True
    assert result["audioSrc"].startswith("c.mp3?v=")
    assert result["audioFallbackSrc"] == "c.mp3"
    assert result["choiceGlobal"] == "c.mp3"
    assert result["audioFallbackSrc"] != "a.mp3"


def test_rewrite_audio_playback_js_replay_button_wired_on_question_side(
    node_executable,
):
    # l5.md section B scenario 5, question-side leg: the replay button's
    # click handler rewinds the SAME <audio> element to 0 and plays it again.
    result = _run_audio_script_scenario(
        node_executable,
        files=DEFAULT_AUDIO_FILES,
        back_present=False,
        preseeded_choice=None,
        forced_random=0.0,
    )
    assert result["buttonCreated"] is True
    assert result["audioCurrentTimeAfterClick"] == 0
    assert result["audioPlayCountAfterClick"] == 1


def test_rewrite_audio_playback_js_replay_button_wired_on_answer_side_reuse(
    node_executable,
):
    # l5.md section B scenario 5, answer-side leg: replay button must be
    # wired identically when the render reused a prior choice.
    result = _run_audio_script_scenario(
        node_executable,
        files=DEFAULT_AUDIO_FILES,
        back_present=True,
        preseeded_choice="b.mp3",
        forced_random=0.99,
    )
    assert result["buttonCreated"] is True
    assert result["audioCurrentTimeAfterClick"] == 0
    assert result["audioPlayCountAfterClick"] == 1


# ---------------------------------------------------------------------------
# counts_by_deck
# ---------------------------------------------------------------------------


def test_counts_by_deck_includes_every_deck_even_zero():
    rows = (
        [
            WordRow(pos="Prepositions", rank=i, russian=f"р{i}", english=f"e{i}")
            for i in range(1, 4)
        ]
        + [WordRow(pos="Conjunctions", rank=1, russian="x", english="y")]
        + [
            WordRow(pos="Particles", rank=i, russian=f"p{i}", english=f"q{i}")
            for i in range(1, 3)
        ]
    )

    counts = counts_by_deck(rows)

    assert counts == {
        subdeck_name("Prepositions"): 3,
        subdeck_name("Conjunctions"): 1,
        subdeck_name("Particles"): 2,
        subdeck_name("Indeclinable Nouns"): 0,
        subdeck_name("Base Adverbs"): 0,
    }


# ---------------------------------------------------------------------------
# WordRow
# ---------------------------------------------------------------------------


def test_field_names_constant():
    assert FIELD_NAMES == (
        "Russian",
        "Russian Stressed",
        "Translation",
        "Pronunciation",
        "Part of Speech",
        "Audio",
        "Additional Info",
        "Examples",
        "Case",
        "Russian Distinction",
        "English Distinction",
        "Core Idea",
        "Uses",
        "Use Examples",
        "Watch Out",
    )
    assert FIELD_NAMES[-4:] == word_meanings.FIELD_NAMES


MEANING = word_meanings.Meaning("core", "<div>uses</div>", "<div>ex</div>", "watch")


@pytest.mark.parametrize("pos", list(SUBDECK_LEAVES))
def test_word_row_fields_shape_and_values(pos):
    row = WordRow(pos=pos, rank=1, russian="русский текст", english="english text")

    fields = row.fields({})

    assert len(fields) == len(FIELD_NAMES) == 15
    assert fields[11:] == ["", "", "", ""]
    assert fields[0] == "русский текст"  # Russian
    assert fields[1] == "русский текст"  # Russian Stressed -- no stress row
    assert fields[2] == "english text"  # Translation
    assert fields[3] == ""  # Pronunciation
    assert fields[4] == POS_FIELD_VALUE[pos]  # Part of Speech
    assert fields[5] == audio_field_value(
        shared_build_filename("русский текст", slot) for slot in SLOTS
    )  # Audio -- the four predicted filenames, one <audio> element each
    assert fields[6] == ""  # Additional Info
    assert fields[7] == ""  # Examples
    assert fields[8] == ""  # Case -- unlisted guid
    assert fields[9] == ""  # Russian Distinction -- headword has no parenthetical
    assert fields[10] == ""  # English Distinction -- headword is in no collision set

    # Singular label, not the plural section name verbatim.
    assert POS_FIELD_VALUE[pos] != pos


@pytest.mark.parametrize("pos", list(SUBDECK_LEAVES))
def test_word_row_deck_property_matches_subdeck_name(pos):
    row = WordRow(pos=pos, rank=1, russian="x", english="y")
    assert row.deck == subdeck_name(pos)


CASE_INDEX = FIELD_NAMES.index("Case")
TRANSLATION_INDEX = FIELD_NAMES.index("Translation")
ADDITIONAL_INFO_INDEX = FIELD_NAMES.index("Additional Info")
ENGLISH_DISTINCTION_INDEX = FIELD_NAMES.index("English Distinction")
MULTI_ENGLISH = "in / at (where)<br>into (where/what)"
MULTI_CELL = "in / at (where) => Prepositional || into (where/what) => Accusative"


def _strip_tags(text):
    return re.sub(r"<[^>]*>", "", text)


@pytest.fixture
def government_rows(tmp_path):
    multi = WordRow(pos="Prepositions", rank=1, russian="в", english=MULTI_ENGLISH)
    single = WordRow(pos="Prepositions", rank=2, russian="около", english="near")
    outside = WordRow(pos="Particles", rank=1, russian="не", english="not")
    unlisted = WordRow(pos="Prepositions", rank=3, russian="над", english="above")
    path = tmp_path / "case-government.tsv"
    path.write_text(
        "guid\tcases\tmeaning→case\n"
        f"{multi.guid}\tAccusative, Prepositional\t{MULTI_CELL}\n"
        f"{single.guid}\tGenitive\t\n"
        f"{outside.guid}\tDative\t\n",
        encoding="utf-8",
    )
    return load_case_government(path), multi, single, outside, unlisted


def test_fields_case_value_listed_rows_get_cases_unlisted_get_blank(government_rows):
    government, multi, single, outside, unlisted = government_rows
    assert multi.fields(government)[CASE_INDEX] == "Accusative, Prepositional"
    assert single.fields(government)[CASE_INDEX] == "Genitive"
    assert outside.fields(government)[CASE_INDEX] == "Dative"
    assert unlisted.fields(government)[CASE_INDEX] == ""


def test_fields_multi_case_translation_gets_line_spans(government_rows):
    government, multi, *_ = government_rows
    translation = multi.fields(government)[TRANSLATION_INDEX]
    assert translation != multi.english
    assert 'class="case-text case-prepositional"' in translation
    assert 'class="case-text case-accusative"' in translation
    assert _strip_tags(translation) == _strip_tags(multi.english)


def test_fields_single_case_and_unlisted_translation_is_byte_identical(government_rows):
    government, multi, single, outside, unlisted = government_rows
    for row in (single, outside, unlisted):
        assert row.fields(government)[TRANSLATION_INDEX] == row.english
    assert multi.fields(government)[TRANSLATION_INDEX] != multi.english


def test_fields_with_empty_government_changes_nothing(government_rows):
    _, multi, single, outside, unlisted = government_rows
    for row in (multi, single, outside, unlisted):
        fields = row.fields({})
        assert fields[CASE_INDEX] == ""
        assert fields[TRANSLATION_INDEX] == row.english


def test_fields_default_government_matches_explicit_default(monkeypatch, tmp_path):
    from anki_tools import case_field

    row = WordRow(pos="Prepositions", rank=1, russian="около", english="near")
    path = tmp_path / "gov.tsv"
    path.write_text(f"guid\tcases\n{row.guid}\tGenitive\n", encoding="utf-8")
    monkeypatch.setattr(case_field, "CASE_GOVERNMENT_PATH", path)
    case_field.default_government.cache_clear()
    try:
        assert row.fields()[CASE_INDEX] == "Genitive"
        assert row.fields() == row.fields(case_field.default_government())
    finally:
        case_field.default_government.cache_clear()


def test_fields_additional_info_stays_the_residual(government_rows):
    from anki_tools.case_field import residual_info_for_row

    government, *_ = government_rows
    row = WordRow(
        pos="Prepositions",
        rank=1,
        russian="для",
        english="for",
        info="Genitive — always",
    )
    assert row.fields(government)[ADDITIONAL_INFO_INDEX] == residual_info_for_row(
        "Prepositions", "Genitive — always"
    )
    assert row.fields({})[ADDITIONAL_INFO_INDEX] == "always"


def test_guid_pin_file_still_matches_the_real_source_rows(real_rows):
    pinned = json.loads(
        (Path(__file__).resolve().parent / "data" / "immutable_guids.json").read_text(
            encoding="utf-8"
        )
    )
    assert pinned
    by_key = {(row.pos, row.russian): row.guid for row in real_rows}
    shared = [e for e in pinned if (e["pos"], e["russian"]) in by_key]
    assert len(shared) > 150
    assert [e for e in shared if by_key[(e["pos"], e["russian"])] != e["guid"]] == []


# ---------------------------------------------------------------------------
# ROW_SPLITS / TRANSLATION_OVERRIDES applied through parse_word_list
# (contract l3.md section 3a/6b)
# ---------------------------------------------------------------------------

# The exact override texts from l3.md section 3a's TRANSLATION_OVERRIDES /
# ROW_SPLITS tables (transcribed verbatim from the contract, not read from
# any implementation).
SLOVNO_TRANSLATION = "as if / like"
SLOVNO_CUE = "literary — a poetic simile"
TOZHE_TRANSLATION = "also / too"
TOZHE_CUE = "same action, different subject"
TAKZHE_TRANSLATION = "also / in addition"
TAKZHE_CUE = "same subject, an extra thing; more formal"
BUDTO_TRANSLATION = "as if / as though"
BUDTO_CUE = "often implies doubt"


def test_slovno_row_present_standalone_with_literal_simile_translation(real_rows):
    matches = [
        row
        for row in real_rows
        if row.pos == "Conjunctions" and row.russian == "словно"
    ]
    assert len(matches) == 1
    assert matches[0].english == SLOVNO_TRANSLATION
    assert matches[0].fields()[ENGLISH_DISTINCTION_INDEX] == SLOVNO_CUE


def test_tozhe_row_present_standalone(real_rows):
    matches = [
        row for row in real_rows if row.pos == "Conjunctions" and row.russian == "тоже"
    ]
    assert len(matches) == 1
    assert matches[0].english == TOZHE_TRANSLATION
    assert matches[0].fields()[ENGLISH_DISTINCTION_INDEX] == TOZHE_CUE
    assert matches[0].examples == "Я то́же иду́"


def test_takzhe_row_present_standalone(real_rows):
    matches = [
        row for row in real_rows if row.pos == "Conjunctions" and row.russian == "также"
    ]
    assert len(matches) == 1
    assert matches[0].english == TAKZHE_TRANSLATION
    assert matches[0].fields()[ENGLISH_DISTINCTION_INDEX] == TAKZHE_CUE
    assert matches[0].examples == "Я та́кже купи́л хлеб"


def test_original_combined_split_strings_no_longer_appear(real_rows):
    russians = {row.russian for row in real_rows}
    assert "словно / будто" not in russians
    assert "тоже / также" not in russians


def test_budto_row_translation_not_bare_as_if(real_rows):
    matches = [
        row for row in real_rows if row.pos == "Particles" and row.russian == "будто"
    ]
    assert len(matches) == 1
    assert matches[0].english == BUDTO_TRANSLATION
    assert matches[0].fields()[ENGLISH_DISTINCTION_INDEX] == BUDTO_CUE
    # Not the source document's old, stale bare gloss.
    assert matches[0].english != "as if"


def _parse_raw_section_glosses(text):
    """Independent oracle, built directly from the RAW markdown source (not
    from parse_word_list), mapping pos -> {russian: (english, info)} using
    the same "### <name> (...)" heading / pipe-table shape the real document
    uses. Used only to compare pre-transform cell values against
    post-transform ones; this function is test fixture logic, not a
    re-implementation of anything under test.

    Splits each row on "|" rather than matching a regex with `(.+?)` groups.
    A `.`-based group happily swallows a pipe, so against the four-column
    Base Adverbs table the old two-group regex captured
    "where (at) | Asking for a static location" as the English gloss and
    reported all 56 adverbs as overridden. Splitting cannot make that
    mistake, and handles the three- and four-column shapes with one code
    path. `info` is "" for a three-column row.
    """
    section_re = re.compile(
        r"^### (.+?) \(.*?\)\n(.*?)(?=^### |\Z)", re.MULTILINE | re.DOTALL
    )
    result = {}
    for heading, body in section_re.findall(text):
        heading = heading.strip()
        glosses = {}
        for line in body.splitlines():
            line = line.strip()
            if not line.startswith("|") or not line.endswith("|"):
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            # Skips the header row ("Rank") and the "|---|" separator, both
            # of which fail the leading-digit check.
            if len(cells) < 3 or not cells[0].isdigit():
                continue
            info = cells[3] if len(cells) > 3 else ""
            glosses[cells[1]] = (cells[2], info)
        if glosses:
            result[heading] = glosses
    return result


def test_translation_overrides_table_is_empty_and_no_row_is_overridden(
    real_source_text, real_rows
):
    """TRANSLATION_OVERRIDES must stay empty, and neither a row's
    `.english` nor its `.info` may diverge from the document's own raw cell
    (the словно/тоже/также ROW_SPLITS rows are excluded -- they have no
    pre-transform text to compare against).

    The `.info` half is the new guard, and it exists for the same reason the
    `.english` half does: `Additional Info` is now populated from the
    document's fourth column, and the moment any code holds a second copy of
    that text the two can disagree silently. That is not hypothetical -- it
    is exactly what TRANSLATION_OVERRIDES did to the English glosses before
    it was emptied.
    """
    assert TRANSLATION_OVERRIDES == {}

    raw_cells = _parse_raw_section_glosses(real_source_text)

    split_created_russian = {"словно", "тоже", "также"}
    overridden = []
    for row in real_rows:
        if row.russian in split_created_russian:
            continue
        raw = raw_cells.get(row.pos, {}).get(row.russian)
        assert raw is not None, (
            f"expected {row.russian!r} (pos={row.pos!r}) to exist verbatim in "
            f"the raw source document"
        )
        raw_english, raw_info = raw
        if row.english != raw_english:
            overridden.append((row.russian, "english"))
        # A dash-only cell is the document's way of writing "no info"; the
        # parser normalizes it to "", so compare against that same rule
        # rather than against the literal dash.
        expected_info = "" if raw_info in _EMPTY_INFO else raw_info
        if row.info != expected_info:
            overridden.append((row.russian, "info"))

    assert overridden == []


def test_every_base_adverb_info_cell_reaches_the_additional_info_field(real_rows):
    """The fourth column's whole point: it must land in the field the card
    actually renders, not merely be parsed.

    Positive control built in -- asserts a non-trivial number of populated
    cells, so the test cannot pass by finding nothing to check.
    """
    adverbs = [row for row in real_rows if row.pos == "Base Adverbs"]
    assert len(adverbs) == 216

    populated = 0
    for row in adverbs:
        additional_info = row.fields()[FIELD_NAMES.index("Additional Info")]
        assert additional_info == row.info
        if additional_info:
            populated += 1

    # Exact count: the rest are em-dash rows or restatements the classification dropped.
    assert populated == 137


# Populated info cells per section. Every section is four-column now:
# prepositions carry the case they govern, indeclinable nouns their gender
# (the one thing an indeclinable noun's form cannot tell you), and the
# conjunction/particle rows that had no context in their gloss carry a
# usage note. The rows left blank are the ones whose English gloss already
# explains itself -- info that merely restates the gloss is noise.
EXPECTED_INFO_COUNTS = {
    "Prepositions": (50, 50),
    "Conjunctions": (35, 21),
    "Particles": (55, 21),
    "Indeclinable Nouns": (32, 32),
    "Base Adverbs": (216, 137),
}


@pytest.mark.parametrize("pos", list(EXPECTED_INFO_COUNTS))
def test_info_coverage_per_section(real_rows, pos):
    total, populated = EXPECTED_INFO_COUNTS[pos]
    section = [row for row in real_rows if row.pos == pos]
    assert len(section) == total
    assert sum(1 for row in section if row.info) == populated


def test_every_preposition_states_the_case_it_governs(real_rows):
    """A preposition's gloss says which QUESTION it answers ("(where/what)"),
    never which CASE it takes -- so the info cell is the only place the case
    appears, and a blank one is a real gap rather than a style choice.
    """
    cases = ("Genitive", "Dative", "Accusative", "Instrumental", "Prepositional")
    missing = [
        row.russian
        for row in real_rows
        if row.pos == "Prepositions" and not any(case in row.info for case in cases)
    ]
    assert missing == []


def test_every_indeclinable_noun_states_its_gender(real_rows):
    genders = ("Neutral", "Masculine", "Feminine")
    missing = [
        row.russian
        for row in real_rows
        if row.pos == "Indeclinable Nouns" and not any(g in row.info for g in genders)
    ]
    assert missing == []


@pytest.mark.parametrize(
    "pos,russian",
    [
        ("Prepositions", "около"),
        ("Prepositions", "на"),
        ("Conjunctions", "и"),
        ("Particles", "не"),
        ("Indeclinable Nouns", "метро"),
    ],
)
def test_untouched_rows_keep_original_document_gloss_verbatim(
    real_source_text, real_rows, pos, russian
):
    raw_cells = _parse_raw_section_glosses(real_source_text)
    matches = [row for row in real_rows if row.pos == pos and row.russian == russian]
    assert len(matches) == 1
    assert matches[0].english == raw_cells[pos][russian][0]


# ---------------------------------------------------------------------------
# WordRow.fields() -- Audio slot (index 4), populated (contract l3.md 3b)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "pos,rank,russian",
    [
        ("Prepositions", 1, "в / во"),  # real multi-form row
        ("Conjunctions", 1, "и"),
        ("Particles", 20, "да"),
        ("Indeclinable Nouns", 2, "метро"),
    ],
)
def test_word_row_fields_audio_matches_shared_build_filename(pos, rank, russian):
    row = WordRow(pos=pos, rank=rank, russian=russian, english="whatever")
    fields = row.fields()
    audio_index = FIELD_NAMES.index("Audio")
    expected = audio_field_value(shared_build_filename(russian, slot) for slot in SLOTS)
    assert fields[audio_index] == expected
    assert fields[audio_index] != ""


# ---------------------------------------------------------------------------
# WordRow.fields() -- the Audio slot is the ONLY audio field. It must carry
# the filenames in a shape Anki's media scan counts as a reference, derived
# from the SOURCE text and never from spoken_text_for, and must never be an
# av tag (which would autoplay every recording).
# ---------------------------------------------------------------------------


def test_word_row_fields_audio_formula_for_okolo():
    row = WordRow(pos="Prepositions", rank=1, russian="около", english="near")
    audio = row.fields()[FIELD_NAMES.index("Audio")]
    assert audio == (
        '<audio src="около_f1.mp3" controls preload="none"></audio>'
        '<audio src="около_f2.mp3" controls preload="none"></audio>'
        '<audio src="около_m1.mp3" controls preload="none"></audio>'
        '<audio src="около_m2.mp3" controls preload="none"></audio>'
    )


def test_word_row_has_exactly_one_audio_field():
    assert [name for name in FIELD_NAMES if name.startswith("Audio")] == ["Audio"]


@pytest.mark.parametrize(
    "pos,rank,russian",
    [
        ("Prepositions", 1, "в / во"),
        ("Conjunctions", 1, "и"),
        ("Particles", 20, "да"),
        ("Indeclinable Nouns", 2, "метро"),
        ("Prepositions", 2, "около"),
    ],
)
def test_word_row_fields_audio_references_all_four_slots(pos, rank, russian):
    row = WordRow(pos=pos, rank=rank, russian=russian, english="whatever")
    audio = row.fields()[FIELD_NAMES.index("Audio")]
    names = parse_audio_filenames(audio)
    assert names == [shared_build_filename(russian, slot) for slot in SLOTS]
    assert len(names) == len(SLOTS) == 4


def test_word_row_fields_audio_is_never_an_av_tag():
    row = WordRow(pos="Prepositions", rank=2, russian="около", english="near")
    audio = row.fields()[FIELD_NAMES.index("Audio")]
    assert "[sound:" not in audio
    assert "[anki:tts" not in audio
    assert "autoplay" not in audio


def test_word_row_fields_audio_multi_form_hazard_uses_source_text():
    """The multi-form hazard: filenames must derive from the SOURCE text
    "в / во", never from spoken_text_for's "во".
    """
    row = WordRow(pos="Prepositions", rank=1, russian="в / во", english="in")
    audio = row.fields()[FIELD_NAMES.index("Audio")]
    names = parse_audio_filenames(audio)
    assert names == [shared_build_filename("в / во", slot) for slot in SLOTS]
    # Compared as whole names: "во_f1.mp3" is a SUBSTRING of "в-во_f1.mp3",
    # so a substring check here would pass on the wrong value.
    assert names != [shared_build_filename("во", slot) for slot in SLOTS]


# ---------------------------------------------------------------------------
# New contract tests (lane l8): deterministic GUID derivation for note
# identity, per
# `.workflows/russian-immutable-words/.artifacts/contracts/l8.md`, section 1
# ("anki_tools/immutable_words_plan.py -- deterministic GUID derivation").
# Derived entirely from that contract's prose and its embedded docstrings --
# `anki_tools/immutable_words_plan.py` itself is never read.
# ---------------------------------------------------------------------------

# Anki's own guid64 alphabet, transcribed VERBATIM from the l8 contract text
# (section 1) as an independent oracle -- deliberately NOT imported from the
# module under test's own `_GUID_ALPHABET`, so alphabet-membership checks
# below don't just restate the implementation.
GUID_ALPHABET = (
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    "!#$%&()*+,-./:;<=>?@[]^_`{|}~"
)


def test_guid_alphabet_oracle_has_91_characters():
    """Sanity check on the test's own fixture data, not the implementation."""
    assert len(GUID_ALPHABET) == 91


# ---------------------------------------------------------------------------
# _base91
# ---------------------------------------------------------------------------


def test_base91_zero_returns_alphabet_first_char_not_empty():
    # l8.md section 1 acceptance for _base91: "_base91(0) returns a
    # non-empty string (the alphabet's first character, "a"), not ""."
    result = _base91(0)
    assert result != ""
    assert result == "a"
    assert result == GUID_ALPHABET[0]


@pytest.mark.parametrize(
    "num,expected",
    [
        (1, "b"),
        (91, "ba"),
    ],
)
def test_base91_hand_computed_values(num, expected):
    # l8.md section 1 acceptance for _base91: "verify against a couple of
    # hand-computed values (e.g. _base91(1) == "b"`, `_base91(91) == "ba"`)."
    assert _base91(num) == expected


def test_base91_matches_independent_positional_encoder_oracle():
    """Re-derives `_base91` against a from-scratch base-N encoder built
    directly from the contract's own description of the algorithm
    ("standard base-N positional algorithm ... repeated divmod,
    most-significant digit first", l8.md section 1) over the GUID_ALPHABET
    oracle above -- an independent implementation, not a restatement of the
    one under test.
    """

    def oracle_base91(num):
        if num == 0:
            return GUID_ALPHABET[0]
        digits = []
        while num > 0:
            num, remainder = divmod(num, len(GUID_ALPHABET))
            digits.append(GUID_ALPHABET[remainder])
        return "".join(reversed(digits))

    for num in (0, 1, 2, 90, 91, 92, 8280, 123456789, 2**63 - 1):
        assert _base91(num) == oracle_base91(num), f"mismatch for num={num}"


# ---------------------------------------------------------------------------
# guid_for_row
# ---------------------------------------------------------------------------


# Package root (one level above this `tests/` directory), inserted onto the
# subprocess's `sys.path` explicitly below -- mirrors this package's own
# `conftest.py`, which solves the identical "bare ambient interpreter can't
# import anki_tools" problem for the CURRENT process; a freshly spawned
# subprocess gets none of that for free, so it needs the same fix repeated.
_PACKAGE_ROOT = Path(__file__).resolve().parents[1]


def _guid_for_row_in_subprocess(russian, pos, pythonhashseed):
    """Call `guid_for_row(russian, pos)` in a brand-new Python process with a
    given `PYTHONHASHSEED`, returning its printed result.

    Used to prove determinism holds ACROSS processes (l8.md: "calling it
    twice with the same (russian, pos) returns the identical string, called
    from a fresh Python process each time (spawn a subprocess ...)"), and
    specifically that the value does NOT vary with `PYTHONHASHSEED` (l8.md:
    "Not Python's built-in hash(): ... PYTHONHASHSEED differs by default
    per-process ... this is the test that would have caught the defect if
    someone had implemented this with hash((russian, pos)) instead of
    hashlib.sha256").
    """
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = pythonhashseed
    code = (
        "import sys\n"
        f"sys.path.insert(0, {str(_PACKAGE_ROOT)!r})\n"
        "from anki_tools.immutable_words_plan import guid_for_row\n"
        f"print(guid_for_row({russian!r}, {pos!r}))\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return completed.stdout.strip()


def test_guid_for_row_deterministic_across_fresh_subprocesses():
    first = _guid_for_row_in_subprocess("около", "Prepositions", "0")
    second = _guid_for_row_in_subprocess("около", "Prepositions", "0")
    assert first != ""
    assert first == second


def test_guid_for_row_not_sensitive_to_pythonhashseed():
    # The test that would have caught `hash((russian, pos))` in place of
    # `hashlib.sha256`: PYTHONHASHSEED differs by default per process, so a
    # salted-builtin-hash implementation would disagree across these two
    # explicitly-different-seed subprocess invocations.
    seed_0 = _guid_for_row_in_subprocess("до того, как", "Conjunctions", "0")
    seed_1 = _guid_for_row_in_subprocess("до того, как", "Conjunctions", "1")
    assert seed_0 != ""
    assert seed_0 == seed_1


def test_guid_for_row_no_collision_on_da_da_case():
    assert guid_for_row("да", "Conjunctions") != guid_for_row("да", "Particles")


def test_guid_for_row_sensitive_to_russian():
    assert guid_for_row("а", "Prepositions") != guid_for_row("б", "Prepositions")


def test_guid_for_row_sensitive_to_pos_general_property():
    # Restated as the general property (l8.md): different pos, same
    # russian -> different result -- same underlying assertion as the
    # да/да collision case above.
    assert guid_for_row("да", "Conjunctions") != guid_for_row("да", "Particles")


def test_guid_for_row_signature_accepts_only_russian_and_pos():
    # l8.md: "there is no english/Translation parameter at all -- the
    # function's signature itself enforces this; a test should confirm the
    # signature only accepts (russian, pos)."
    import inspect

    signature = inspect.signature(guid_for_row)
    assert list(signature.parameters) == ["russian", "pos"]

    with pytest.raises(TypeError):
        guid_for_row("да", "Particles", english="yes")

    with pytest.raises(TypeError):
        guid_for_row("да", "Particles", "yes")


@pytest.fixture(scope="module")
def guid_probe_russian_strings(real_rows):
    """A dozen-plus varied real Russian strings pulled from the parsed
    source document, deliberately including the multi-form entries the l8
    contract names explicitly ("в / во", "-то", "с тех пор, как"), per
    l8.md section 1's "Non-empty, alphabet-only" acceptance criterion.
    """
    required = ["в / во", "-то", "с тех пор, как"]
    picks = list(required)
    seen = set(picks)
    for row in real_rows:
        if row.russian not in seen:
            seen.add(row.russian)
            picks.append(row.russian)
        if len(picks) >= 12:
            break
    for russian in required:
        assert russian in picks, f"expected {russian!r} to survive into the probe set"
    assert len(picks) >= 12
    return picks


@pytest.mark.parametrize("pos", list(SUBDECK_LEAVES))
def test_guid_for_row_nonempty_and_alphabet_only_across_real_strings(
    guid_probe_russian_strings, pos
):
    for russian in guid_probe_russian_strings:
        result = guid_for_row(russian, pos)
        assert result != "", f"empty guid for russian={russian!r} pos={pos!r}"
        bad_chars = [ch for ch in result if ch not in GUID_ALPHABET]
        assert not bad_chars, (
            f"non-alphabet characters {bad_chars!r} in guid for "
            f"russian={russian!r} pos={pos!r}: {result!r}"
        )


# ---------------------------------------------------------------------------
# WordRow.guid
# ---------------------------------------------------------------------------


def test_word_row_guid_matches_guid_for_row():
    # l8.md section 1 acceptance: WordRow(pos="Particles", rank=1,
    # russian="да", english="anything").guid == guid_for_row("да",
    # "Particles").
    row = WordRow(pos="Particles", rank=1, russian="да", english="anything")
    assert row.guid == guid_for_row("да", "Particles")


def test_word_row_guid_same_when_rank_or_english_differ():
    base = WordRow(pos="Conjunctions", rank=1, russian="и", english="and")
    different_rank = WordRow(pos="Conjunctions", rank=99, russian="и", english="and")
    different_english = WordRow(
        pos="Conjunctions", rank=1, russian="и", english="totally different gloss"
    )

    assert different_rank.guid == base.guid
    assert different_english.guid == base.guid


def test_word_row_guid_differs_when_russian_or_pos_differ():
    base = WordRow(pos="Conjunctions", rank=1, russian="да", english="and, but")
    different_russian = WordRow(
        pos="Conjunctions", rank=1, russian="и", english="and, but"
    )
    different_pos = WordRow(pos="Particles", rank=1, russian="да", english="and, but")

    assert different_russian.guid != base.guid
    assert different_pos.guid != base.guid


EXPECTED_EXAMPLES_COUNTS = {
    "Prepositions": 15,
    "Conjunctions": 10,
    "Particles": 8,
    "Indeclinable Nouns": 30,
    "Base Adverbs": 119,
}


@pytest.mark.parametrize("pos", list(EXPECTED_EXAMPLES_COUNTS))
def test_examples_coverage_per_section(real_rows, pos):
    section = [row for row in real_rows if row.pos == pos]
    assert sum(1 for row in section if row.examples) == EXPECTED_EXAMPLES_COUNTS[pos]


def test_examples_reach_the_examples_field(real_rows):
    index = FIELD_NAMES.index("Examples")
    for row in real_rows:
        assert row.fields()[index] == row.examples


def test_parse_word_list_reads_optional_fifth_examples_cell():
    stub = "| Rank | R | E | I | X |\n|---|---|---|---|---|\n| 1 | а | a | — | — |\n"
    text = "\n".join(
        f"### {heading} (x)\n{stub}"
        for heading in SUBDECK_LEAVES
        if heading != "Prepositions"
    ) + (
        "\n### Prepositions (x)\n| Rank | R | E | I | X |\n|---|---|---|---|---|\n"
        "| 1 | в | in | Prepositional | в доме |\n"
        "| 2 | на | on | — | — |\n"
    )
    rows = [row for row in parse_word_list(text) if row.pos == "Prepositions"]
    assert [row.examples for row in rows] == ["в доме", ""]


# ---------------------------------------------------------------------------
# Qualifier supersession: `Russian` holds the bare word, `Russian Distinction`
# holds the qualifier, and the GUID keeps hashing the QUALIFIED source text.
# ---------------------------------------------------------------------------

# (pos, source text, bare headword, qualifier, GUID). The GUIDs are hard-coded
# literals, not recomputed: these eleven notes already exist in the collection
# with review history, and feeding stripped text to `guid_for_row` would
# re-identify every one of them. A refactor that does so fails here.
QUALIFIED_ROWS = (
    (
        "Prepositions",
        "согласно (preposition)",
        "согласно",
        "preposition",
        "sOIrDtHy,;",
    ),
    (
        "Prepositions",
        "прежде (preposition)",
        "прежде",
        "preposition",
        "G[CY/_;t.!",
    ),
    ("Conjunctions", "как (conjunction)", "как", "conjunction", "rMK!oN+,fY"),
    ("Conjunctions", "когда (conjunction)", "когда", "conjunction", "j^<Rt&~%@c"),
    ("Conjunctions", "пока (conjunction)", "пока", "conjunction", "dpu^rGACeg"),
    ("Conjunctions", "чем (conjunction)", "чем", "conjunction", "ekK$Z9-T+-"),
    ("Conjunctions", "что (conjunction)", "что", "conjunction", "s-(vnZ$JU="),
    ("Conjunctions", "хоть (conjunction)", "хоть", "conjunction", "v*fpit`1C{"),
    ("Conjunctions", "то (conjunction)", "то", "conjunction", "AeTd@1pd;c"),
    ("Particles", "просто (particle)", "просто", "particle", "e?fXscN7<r"),
    ("Particles", "так (particle)", "так", "particle", "zrbEss%Xjc"),
    ("Particles", "всего (particle)", "всего", "particle", "dR_Af5#/P|"),
    ("Particles", "хоть (particle)", "хоть", "particle", "FVBi$xzwR["),
    ("Base Adverbs", "как (adverb)", "как", "adverb", "B!s$bTdC60"),
    ("Base Adverbs", "когда (adverb)", "когда", "adverb", "PK!!ts-EGZ"),
    ("Base Adverbs", "пока (adverb)", "пока", "adverb", "d/(bEQ_U/Y"),
    ("Particles", "пока (particle)", "пока", "particle", "K~Pvc=WMq8"),
    ("Base Adverbs", "так (adverb)", "так", "adverb", "p[f.<aMxja"),
    ("Base Adverbs", "правда (adverb)", "правда", "adverb", "kaU+d{l/fy"),
    ("Base Adverbs", "прежде (adverb)", "прежде", "adverb", "uCVxB6est7"),
    ("Particles", "всё (particle)", "всё", "particle", "Lg%gNBJ$6m"),
    ("Particles", "во (particle)", "во", "particle", "yl>Di.+#$H"),
    ("Particles", "ничего (particle)", "ничего", "particle", "d:/Oppcf(9"),
    ("Particles", "это (particle)", "это", "particle", "wl)uQ86OIg"),
    ("Base Adverbs", "надо (adverb)", "надо", "adverb", "QT*;XCgS!i"),
    ("Base Adverbs", "пора (adverb)", "пора", "adverb", "QWHvqQ[-a~"),
)

RUSSIAN_INDEX = 0
RUSSIAN_DISTINCTION_INDEX = FIELD_NAMES.index("Russian Distinction")


@pytest.fixture
def real_rows_by_source_text(real_rows):
    return {(row.pos, row.russian): row for row in real_rows}


@pytest.mark.parametrize(
    ("pos", "source_text", "bare", "qualifier", "guid"), QUALIFIED_ROWS
)
def test_qualifier_lives_only_in_russian_distinction(
    real_rows_by_source_text, pos, source_text, bare, qualifier, guid
):
    row = real_rows_by_source_text[(pos, source_text)]

    fields = row.fields()
    assert strip_stress(fields[RUSSIAN_INDEX]) == bare
    assert "(" not in fields[RUSSIAN_INDEX]
    assert ")" not in fields[RUSSIAN_INDEX]
    assert fields[RUSSIAN_DISTINCTION_INDEX] == qualifier


@pytest.mark.parametrize(
    ("pos", "source_text", "bare", "qualifier", "guid"), QUALIFIED_ROWS
)
def test_stripping_the_russian_field_does_not_move_the_guid(
    real_rows_by_source_text, pos, source_text, bare, qualifier, guid
):
    row = real_rows_by_source_text[(pos, source_text)]

    assert row.guid == guid
    if (pos, source_text) not in GUID_PINS:
        assert row.guid == guid_for_row(source_text, pos)
        assert row.guid != guid_for_row(bare, pos)


def test_every_source_row_carrying_a_qualifier_is_in_the_table(real_rows):
    qualified = {
        (row.pos, row.russian)
        for row in real_rows
        if row.fields()[RUSSIAN_DISTINCTION_INDEX] or "(" in row.russian
    }
    assert qualified == {(pos, text) for pos, text, _, _, _ in QUALIFIED_ROWS}


def test_no_russian_field_in_the_real_document_carries_a_parenthetical(real_rows):
    assert len(real_rows) == 388
    assert len(QUALIFIED_ROWS) == 26
    offenders = [row.russian for row in real_rows if "(" in row.fields()[RUSSIAN_INDEX]]
    assert offenders == []


def test_unqualified_headword_is_untouched(real_rows_by_source_text):
    row = real_rows_by_source_text[("Prepositions", "на")]

    fields = row.fields()
    assert fields[RUSSIAN_INDEX] == "на"
    assert fields[RUSSIAN_DISTINCTION_INDEX] == ""
    assert row.guid == guid_for_row("на", "Prepositions")


def test_word_row_decouples_russian_field_from_guid_input():
    row = WordRow(
        pos="Conjunctions", rank=1, russian="как (conjunction)", english="as, like"
    )

    assert row.fields()[RUSSIAN_INDEX] == "как"
    assert row.fields()[RUSSIAN_DISTINCTION_INDEX] == "conjunction"
    assert row.guid == guid_for_row("как (conjunction)", "Conjunctions")


def test_audio_filenames_ignore_the_qualifier(real_rows_by_source_text):
    conjunction = real_rows_by_source_text[("Conjunctions", "как (conjunction)")]
    adverb = real_rows_by_source_text[("Base Adverbs", "как (adverb)")]
    audio_index = FIELD_NAMES.index("Audio")

    names = parse_audio_filenames(conjunction.fields()[audio_index])
    assert names == [f"как_{slot}.mp3" for slot in SLOTS]
    assert names == parse_audio_filenames(adverb.fields()[audio_index])


def _meaning_row():
    return WordRow(
        pos="Particles", rank=1, russian="просто (particle)", english="simply"
    )


def test_fields_append_the_meaning_of_the_section_and_qualified_word():
    row = _meaning_row()
    meanings = {("Particles", "просто (particle)"): MEANING}

    fields = row.fields({}, meanings=meanings)

    assert fields[-4:] == ["core", "<div>uses</div>", "<div>ex</div>", "watch"]
    assert fields[:-4] == row.fields({}, meanings={})[:-4]
    assert len(fields) == len(FIELD_NAMES)


def test_fields_accept_meanings_as_the_third_argument():
    row = _meaning_row()
    meanings = {("Particles", "просто (particle)"): MEANING}

    assert row.fields({}, None, meanings)[-4:] == MEANING.fields()


@pytest.mark.parametrize(
    "key",
    [
        ("Base Adverbs", "просто (particle)"),
        ("Particles", "просто"),
        ("Particle", "просто (particle)"),
    ],
)
def test_fields_ignore_a_meaning_under_another_key(key):
    fields = _meaning_row().fields({}, meanings={key: MEANING})

    assert fields[-4:] == ["", "", "", ""]


def test_fields_default_meanings_are_looked_up_when_none_is_passed(monkeypatch):
    row = _meaning_row()
    table = {("Particles", "просто (particle)"): MEANING}
    monkeypatch.setattr(word_meanings, "default_meanings", lambda: table)

    assert row.fields({})[-4:] == MEANING.fields()
    assert row.fields({}, meanings={})[-4:] == ["", "", "", ""]


def test_a_meaning_does_not_move_the_guid(monkeypatch):
    row = _meaning_row()
    before = row.guid
    table = {("Particles", "просто (particle)"): MEANING}
    monkeypatch.setattr(word_meanings, "default_meanings", lambda: table)

    assert row.guid == before == guid_for_row("просто (particle)", "Particles")


def test_every_source_row_carries_its_shipped_meaning_or_four_blanks(real_rows):
    shipped = word_meanings.default_meanings()
    for row in real_rows:
        expected = shipped.get((row.pos, row.russian))
        assert row.fields()[-4:] == (expected.fields() if expected else [""] * 4)
