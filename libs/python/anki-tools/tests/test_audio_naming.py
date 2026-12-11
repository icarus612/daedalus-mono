"""Contract tests for ``anki_tools.audio_naming`` (lane l3 packet, section 6a;
``parse_audio_filenames`` added by lane l4, section 1).

Written from the lane contract alone
(``.workflows/russian-immutable-words/.artifacts/contracts/l3.md``, section 1
"``anki_tools/audio_naming.py`` -- the ONE shared module" plus section 6a
"NEW ``tests/test_audio_naming.py``"; ``parse_audio_filenames`` from
``.artifacts/contracts/l4.md``, section 1). The implementation
(``anki_tools/audio_naming.py``, and the two modules that import from it,
``anki_tools/immutable_words_plan.py`` / ``anki_tools/elevenlabs_tts.py``) is
never read by this file's author -- every expectation below comes from the
contract text, not from observed behaviour.

The real source document (``tests/data/source-word-list.md``, a
committed repo fixture copy) is read directly by a repo-relative path
below and used as fixture data for the parser-agreement test; it is a plain
input document, not part of the implementation under test, so reading it
does not compromise the blindness this file is required to keep.
"""

import os
from pathlib import Path

import pytest

from anki_tools.audio_naming import (
    AUDIO_WORD_OVERRIDES,
    SLOTS,
    SPOKEN_TEXT_OVERRIDES,
    audio_field_value,
    audio_word,
    build_filename,
    get_anki_collection_path,
    get_anki_media_dir,
    parse_audio_filenames,
    sanitize_word_slug,
    spoken_text_for,
    strip_qualifier,
)
from anki_tools.elevenlabs_tts import VOICES
from anki_tools.elevenlabs_tts import build_filename as tts_build_filename
from anki_tools.grammar_endings import SPOKEN_BY_AUDIO_WORD
from anki_tools.immutable_words_plan import FIELD_NAMES, parse_word_list

REAL_SOURCE_PATH = Path(__file__).resolve().parent / "data" / "source-word-list.md"


# ---------------------------------------------------------------------------
# SLOTS
# ---------------------------------------------------------------------------


def test_slots_constant():
    assert SLOTS == ("f1", "f2", "m1", "m2")


# ---------------------------------------------------------------------------
# sanitize_word_slug / build_filename -- moved-verbatim spot checks
# ---------------------------------------------------------------------------


def test_build_filename_bare_no_dir_name():
    # Docstring's own example (contract section 1).
    assert build_filename("около", "f1") == "около_f1.mp3"


def test_build_filename_with_dir_name_uses_os_path_join():
    assert build_filename("около", "f1", dir_name="x") == os.path.join(
        "x", "около_f1.mp3"
    )


def test_build_filename_none_dir_name_returns_bare_name_explicitly():
    # None must behave identically to omitting the argument.
    assert build_filename("около", "f1", dir_name=None) == "около_f1.mp3"


@pytest.mark.parametrize("slot", list(SLOTS))
def test_build_filename_uses_word_slug_underscore_slot_dot_mp3(slot):
    assert build_filename("на", slot) == f"{sanitize_word_slug('на')}_{slot}.mp3"


def test_sanitize_word_slug_never_empty_and_no_hostile_chars():
    for word in ["в / во", "-то", "-ка", "ни... ни...", "простой"]:
        slug = sanitize_word_slug(word)
        assert slug
        for bad_char in ("/", "\\", "\0"):
            assert bad_char not in slug


def test_sanitize_word_slug_empty_input_falls_back_to_word():
    assert sanitize_word_slug("") == "word"


def test_sanitize_word_slug_deterministic():
    for word in ["около", "в / во", "-то"]:
        assert sanitize_word_slug(word) == sanitize_word_slug(word)


# ---------------------------------------------------------------------------
# spoken_text_for / SPOKEN_TEXT_OVERRIDES
# ---------------------------------------------------------------------------


def test_spoken_text_overrides_table_contents():
    assert SPOKEN_TEXT_OVERRIDES == {
        "замок-а": "за\u0301мок",
        "замок-о": "замо\u0301к",
        "в / во": "во",
        "с / со": "со",
        "к / ко": "ко",
        "о / об": "об",
        "-то": "то",
        "-ка": "ка",
        "ни... ни...": "ни, ни",
        "то... то...": "то, то",
        "самого-самый": "са\u0301мого",
        "самой-самый": "са\u0301мой",
        "самому-самый": "са\u0301мому",
        "самом-самый": "са\u0301мом",
        "вместо": "вме\u0301ста",
        "вспышка": "вспы\u0301шка",
        "вступление": "вступле\u0301ние",
        "щека": "щека\u0301",
        "тариф": "тари\u0301ф",
    }


@pytest.mark.parametrize("source,expected", list(SPOKEN_TEXT_OVERRIDES.items()))
def test_spoken_text_for_returns_override_for_every_table_key(source, expected):
    assert spoken_text_for(source) == expected[0].upper() + expected[1:] + "."


@pytest.mark.parametrize(
    "name,spoken",
    [
        ("самого-самый", "Са\u0301мого."),
        ("самой-самый", "Са\u0301мой."),
        ("самому-самый", "Са\u0301мому."),
        ("самом-самый", "Са\u0301мом."),
    ],
)
def test_spoken_text_for_samyj_homograph_names_keeps_the_stress_mark(name, spoken):
    assert spoken_text_for(name) == spoken


def test_spoken_text_for_clitic_particles_do_not_collapse_with_their_examples():
    # The exact hazard named in the contract: "-то"/"-ка" must speak as
    # bare "то"/"ка", never as some example word the particle attaches to.
    assert spoken_text_for("-то") == "То."
    assert spoken_text_for("-то") != "-то"
    assert "кто" not in spoken_text_for("-то")
    assert spoken_text_for("-ка") == "Ка."
    assert spoken_text_for("-ка") != "-ка"
    assert "скажи" not in spoken_text_for("-ка")


@pytest.mark.parametrize("word", ["около", "словно", "будто", "тоже", "также"])
def test_spoken_text_for_passthrough_for_unlisted_words(word):
    # словно/будто/тоже/также are split into standalone single-word rows
    # upstream and therefore never appear as combined strings here -- each
    # speaks itself.
    assert spoken_text_for(word) == word[0].upper() + word[1:] + "."


def test_spoken_text_for_ending_clips_reads_the_ending_table():
    assert spoken_text_for("ого-окончание") == "А\u0301ва."
    assert spoken_text_for("его-окончание") == "Е\u0301ва."


@pytest.mark.parametrize("word,spoken", list(SPOKEN_BY_AUDIO_WORD.items()))
def test_spoken_text_for_every_ending_audio_word(word, spoken):
    assert spoken_text_for(word) == spoken[0].upper() + spoken[1:] + "."
    assert audio_word(word) == word


def test_ending_audio_words_never_shadow_an_override():
    assert not set(SPOKEN_BY_AUDIO_WORD) & set(SPOKEN_TEXT_OVERRIDES)
    assert not set(SPOKEN_BY_AUDIO_WORD) & set(AUDIO_WORD_OVERRIDES)


@pytest.mark.parametrize(
    "word,spoken", [("-то", "То."), ("его", "Его."), ("ей", "Ей.")]
)
def test_spoken_text_for_existing_names_are_unchanged_by_endings(word, spoken):
    assert spoken_text_for(word) == spoken


def test_ending_clip_filename():
    assert build_filename("ого-окончание", "m2") == "ого-окончание_m2.mp3"


# ---------------------------------------------------------------------------
# THE load-bearing divergence test: filename derives from the source text,
# spoken text differs -- for all four preposition pairs plus both clitics.
# ---------------------------------------------------------------------------

DIVERGENT_PAIRS = [
    ("в / во", "во"),
    ("с / со", "со"),
    ("к / ко", "ко"),
    ("о / об", "об"),
    ("-то", "то"),
    ("-ка", "ка"),
]


@pytest.mark.parametrize(
    "source,expected_spoken", DIVERGENT_PAIRS, ids=[p[0] for p in DIVERGENT_PAIRS]
)
def test_filename_and_spoken_text_diverge_for_documented_pairs(source, expected_spoken):
    filename = build_filename(source, "f1")
    spoken = spoken_text_for(source)

    # Filename is built from the SOURCE text's own slug -- never the spoken
    # form's slug.
    assert filename == f"{sanitize_word_slug(source)}_f1.mp3"
    assert spoken == expected_spoken[0].upper() + expected_spoken[1:] + "."

    # The two must be different strings for every one of these six pairs.
    assert filename != spoken

    # Fails loudly if filename and spoken text were ever swapped or unified:
    # a "backwards" implementation that named the file after the SPOKEN form
    # would produce this value instead -- assert we did NOT produce it. (Not
    # meaningful for the two clitics, where sanitizing the bare spoken form
    # happens to coincide with sanitizing the hyphen-prefixed source -- the
    # `filename != spoken` assertion above is what carries the divergence
    # check for those two.)
    if sanitize_word_slug(source) != sanitize_word_slug(expected_spoken):
        wrong_filename = f"{sanitize_word_slug(expected_spoken)}_f1.mp3"
        assert filename != wrong_filename


# ---------------------------------------------------------------------------
# get_anki_media_dir
# ---------------------------------------------------------------------------


def test_get_anki_media_dir_derives_from_get_anki_collection_path():
    expected = os.path.join(
        os.path.dirname(get_anki_collection_path()), "collection.media"
    )
    assert get_anki_media_dir() == expected


def test_get_anki_media_dir_accepts_explicit_collection_path_override(tmp_path):
    fake_collection = os.path.join(str(tmp_path), "User 1", "collection.anki2")
    expected = os.path.join(str(tmp_path), "User 1", "collection.media")
    assert get_anki_media_dir(fake_collection) == expected


def test_get_anki_media_dir_override_does_not_call_get_anki_collection_path(
    monkeypatch, tmp_path
):
    import anki_tools.audio_naming as audio_naming_module

    def _boom():
        raise AssertionError(
            "get_anki_collection_path() must not be called when an explicit "
            "collection_path override is given"
        )

    monkeypatch.setattr(audio_naming_module, "get_anki_collection_path", _boom)

    fake_collection = os.path.join(str(tmp_path), "User 1", "collection.anki2")
    expected = os.path.join(str(tmp_path), "User 1", "collection.media")
    assert get_anki_media_dir(fake_collection) == expected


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
# THE full 207x4 agreement test -- the single most important test in this
# lane: the deck builder's predicted Audio field and the TTS tool's own
# build_filename must agree byte-for-byte, for every row and every slot, on
# the full real document, never a sample.
# ---------------------------------------------------------------------------


def test_deck_audio_field_agrees_with_tts_build_filename_for_every_row_and_slot(
    real_rows,
):
    assert len(real_rows) == 350  # positive control: don't trivially pass on 0 rows

    audio_index = FIELD_NAMES.index("Audio")
    slot_to_voice = {voice.slot: voice for voice in VOICES}
    assert set(slot_to_voice) == set(SLOTS)  # all four slots represented

    checked = 0
    for row in real_rows:
        fields = row.fields()
        audio_names = parse_audio_filenames(fields[audio_index])
        assert len(audio_names) == len(SLOTS)

        for slot, predicted_name in zip(SLOTS, audio_names):
            voice = slot_to_voice[slot]
            # dir_name=None explicitly: the Audio field holds bare
            # filenames only (contract section 3b), so the TTS side's own
            # build_filename must be asked for the same bare form to agree
            # byte-for-byte.
            expected_name = tts_build_filename(row.russian, voice, dir_name=None)
            assert predicted_name == expected_name, (
                f"row pos={row.pos!r} rank={row.rank!r} russian={row.russian!r} "
                f"slot={slot!r}: deck predicted {predicted_name!r}, TTS side "
                f"produced {expected_name!r}"
            )
            checked += 1

    assert checked == 350 * 4 == 1400


# ---------------------------------------------------------------------------
# Collision/uniqueness check restated at the module level
# ---------------------------------------------------------------------------


# The three words that are genuinely two parts of speech at once. Each has
# a Conjunctions row AND a Base Adverbs row, distinguished for the reader by
# a parenthetical qualifier -- "как (conjunction)" / "как (adverb)" -- which
# `strip_qualifier` removes before a filename is built. They therefore SHARE
# one recording per slot, deliberately: it is one word, pronounced one way.
DUAL_CLASS_WORDS = {"как", "когда", "пока", "так", "хоть", "прежде"}


def test_real_document_slugs_no_collision_between_different_words(real_rows):
    """The real invariant, stated precisely: two rows may share a slug ONLY
    when they are the same word.

    Not "all slugs are distinct" -- that was true only while no word
    appeared under two parts of speech, and it stopped being the right
    assertion the moment `как`/`когда`/`пока` gained Base Adverbs rows
    alongside their Conjunctions rows. `sanitize_word_slug`'s docstring has
    always named identical text under different parts of speech as a
    legitimate shared file rather than a collision; this asserts exactly
    that, and still fails loudly on a genuine collision (two DIFFERENT words
    landing on one slug), which is the defect the hash-free naming scheme
    has to stay clear of.
    """
    assert len(real_rows) == 350

    slug_to_words = {}
    for row in real_rows:
        slug_to_words.setdefault(sanitize_word_slug(row.russian), set()).add(
            strip_qualifier(row.russian)
        )

    # A genuine collision: one slug reached by two different words.
    collisions = {
        slug: sorted(words) for slug, words in slug_to_words.items() if len(words) > 1
    }
    assert collisions == {}

    # 223 rows, 219 distinct slugs: the four dual-class words each
    # contribute two rows and one slug.
    assert len(slug_to_words) == 343

    shared = {
        slug
        for slug, words in slug_to_words.items()
        if sum(1 for row in real_rows if sanitize_word_slug(row.russian) == slug) > 1
    }
    assert shared == {sanitize_word_slug(w) for w in DUAL_CLASS_WORDS}


def test_dual_class_rows_share_one_recording_per_slot(real_rows):
    """Positive control for the rule above, at the filename level.

    "как (conjunction)" and "как (adverb)" must predict the SAME four
    filenames -- the ones that already exist in the media folder as
    `как_f1.mp3` and friends. If the qualifier ever leaked into a filename
    these would differ, and both would miss the existing recordings.
    """
    audio_index = FIELD_NAMES.index("Audio")
    for word in sorted(DUAL_CLASS_WORDS):
        rows = [row for row in real_rows if strip_qualifier(row.russian) == word]
        classes = 3 if word == "пока" else 2
        assert len(rows) == classes, f"{word}: expected one row per class"
        if word != "хоть":
            assert "Base Adverbs" in {row.pos for row in rows}
        assert len({row.pos for row in rows}) == classes

        audio_fields = {row.fields()[audio_index] for row in rows}
        assert len(audio_fields) == 1, (
            f"{word}: the two rows predict different Audio fields {audio_fields}"
        )
        assert audio_fields == {
            audio_field_value(f"{word}_{slot}.mp3" for slot in SLOTS)
        }


def test_budto_is_not_a_duplicate(real_rows):
    """The split rule was corrected specifically to avoid manufacturing a
    "будто" duplicate -- assert it explicitly is not one. Likewise 'да',
    whose duplicate Conjunctions row was removed.
    """
    slug_to_rows = {}
    for row in real_rows:
        slug_to_rows.setdefault(sanitize_word_slug(row.russian), []).append(row)

    da_slug = sanitize_word_slug("да")
    budto_slug = sanitize_word_slug("будто")
    assert budto_slug != da_slug
    assert len(slug_to_rows.get(budto_slug, [])) == 1
    assert len(slug_to_rows.get(da_slug, [])) == 1


# ---------------------------------------------------------------------------
# audio_field_value / parse_audio_filenames -- the Audio field's one shape,
# written and read by the same module, mirroring the card template's own DOM
# read in card_audio, so attach_media looks up on disk exactly the filenames
# the browser will try to play.
# ---------------------------------------------------------------------------


def test_audio_field_value_emits_one_element_per_name():
    value = audio_field_value(["a.mp3", "b.mp3"])
    assert value.count("<audio ") == 2
    assert 'src="a.mp3"' in value and 'src="b.mp3"' in value


def test_audio_field_value_never_emits_an_av_tag():
    # An av tag would mark the media used but autoplay every recording.
    assert "[sound:" not in audio_field_value(["a.mp3", "b.mp3"])


def test_audio_field_value_elements_carry_no_autoplay():
    assert "autoplay" not in audio_field_value(["a.mp3"])


def test_audio_field_value_elements_are_playable_in_the_editor_but_not_preloaded():
    value = audio_field_value(["a.mp3"])
    assert "controls" in value
    assert 'preload="none"' in value


def test_audio_field_value_of_nothing_is_empty():
    assert audio_field_value([]) == ""


def test_parse_audio_filenames_reads_back_what_audio_field_value_wrote():
    names = ["a.mp3", "b.mp3", "c.mp3"]
    assert parse_audio_filenames(audio_field_value(names)) == names


def test_parse_audio_filenames_preserves_order():
    names = ["z.mp3", "a.mp3", "m.mp3"]
    assert parse_audio_filenames(audio_field_value(names)) == names


def test_parse_audio_filenames_empty_string_yields_empty_list():
    assert parse_audio_filenames("") == []


def test_parse_audio_filenames_whitespace_only_string_yields_empty_list():
    assert parse_audio_filenames("  ") == []


def test_parse_audio_filenames_never_yields_a_lone_empty_string_entry():
    assert parse_audio_filenames("") != [""]
    assert parse_audio_filenames("   ") != [""]


def test_parse_audio_filenames_ignores_a_bare_filename_list():
    # The pre-collapse shape is not a reference and must not be read as one;
    # a field still holding it is a migration that did not run.
    assert parse_audio_filenames("a.mp3,b.mp3") == []


def test_parse_audio_filenames_real_four_slot_value_round_trips():
    names = [build_filename("около", slot) for slot in SLOTS]
    assert parse_audio_filenames(audio_field_value(names)) == names


def test_parse_audio_filenames_tolerates_attribute_order_and_case():
    assert parse_audio_filenames('<AUDIO controls src="a.mp3"></AUDIO>') == ["a.mp3"]
