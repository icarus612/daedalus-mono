"""Shared audio-naming convention for the Russian immutable-words lane.

Pure module -- stdlib plus the pure `grammar_endings` table. No Anki
imports, no `requests`. Both `anki_tools/immutable_words_plan.py` (the
deck-building side, itself Anki-free) and `anki_tools/elevenlabs_tts.py` (the
Anki-agnostic TTS side) import from here, so the filename a note *predicts*
and the filename the TTS side actually *writes* are computed by the exact
same code path and can never drift apart.

Two separate, deliberately un-mergeable concerns live here:

- `build_filename` (and `sanitize_word_slug`, which it's built on) always
  derives from the RAW SOURCE text of a row/word -- e.g. `"в / во"` yields
  the slug `"в-во"`. This is the filename identity; it never changes based
  on what gets spoken.
- `spoken_text_for` is a separate, later transform applied only when
  building the text actually sent to a TTS API -- never when building a
  filename. Collapsing these two into one value is the single easiest
  mistake to make in this lane; keep them apart.
"""

import os
import re
import unicodedata
from collections.abc import Iterable

from anki_tools.grammar_endings import SPOKEN_BY_AUDIO_WORD

# The four default roster slots -- see `elevenlabs_tts.Voice.slot` for the
# full voice roster this pairs with. Kept here, not there, because
# `immutable_words_plan.py` needs the slot list to predict Audio-field
# filenames without importing anything ElevenLabs- or Anki-related.
SLOTS: tuple[str, ...] = ("f1", "f2", "m1", "m2")

# Cyrillic letters, digits, and underscore all count as "word" characters
# under Python's unicode-aware \w, so the source text survives intact; every
# run of anything else (spaces, "/", ",", ".", quotes, ...) collapses to a
# single hyphen. This alone makes "/" -- which cannot appear in a filename
# at all -- disappear along with every other filesystem-hostile character.
_UNSAFE_RUN = re.compile(r"[^\w\-]+", re.UNICODE)
_MULTI_HYPHEN = re.compile(r"-{2,}")

# A trailing "(...)" qualifier on a source row's Russian text, e.g.
# "как (conjunction)". See `strip_qualifier`.
_TRAILING_QUALIFIER = re.compile(r"\s*\([^()]*\)\s*$")


def strip_qualifier(word: str) -> str:
    """Drop a trailing parenthetical qualifier from a Russian source string.

    Three words in the source document -- `как`, `когда`, `пока` -- are
    genuinely two parts of speech at once, so each appears twice: once under
    Conjunctions and once under Base Adverbs. Their `Russian` text carries a
    qualifier ("как (conjunction)" / "как (adverb)") purely so the two cards
    can be told apart at a glance while reviewing.

    That qualifier is EDITORIAL, not part of the word. It must never reach:

    - a filename, or the two senses would want `как-conjunction_f1.mp3` and
      `как-adverb_f1.mp3` -- two copies of one identical recording, and
      neither matching the `как_f1.mp3` that already exists in the media
      folder with review history behind it; or
    - the text sent to a TTS API, which would dutifully read the English
      word "conjunction" out loud in the middle of a Russian recording.

    Stripping it in both places means both senses share the one recording of
    the one word, which is exactly right -- `sanitize_word_slug`'s docstring
    already names two identical Russian strings under different parts of
    speech as a legitimate shared file rather than a collision. This is the
    same situation, reached by a different route.

    Only a trailing parenthetical is stripped, and only a non-nested one.
    Parentheses elsewhere in a row's text are left alone.
    """
    return _TRAILING_QUALIFIER.sub("", word.strip())


STRESS_MARK = "\u0301"


def strip_stress(text: str) -> str:
    """`text` without stress marks: the plain spelling every identity key
    (GUID, audio filename, TTS text, cue and case lookups) is built from.

    Deliberately NOT applied inside `strip_qualifier`/`build_filename`: the
    grammar deck names recordings of stress-only homographs (`ме́ста` vs
    `места́`) from their stressed text, so stripping there would merge them.
    Code that reads a displayed headword back must call this first.
    """
    return text.replace(STRESS_MARK, "")


_VOWELS = "аеиоуыэюяАЕИОУЫЭЮЯ"
_CYRILLIC_RUN = re.compile(r"(?<![-\w])[А-Яа-яЁё\u0301]+(?:-[А-Яа-яЁё\u0301]+)*")


def mark_single_vowel_words(text: str) -> str:
    """`text` with a stress mark on every word (a hyphenated word counts as
    one) that has exactly one vowel and none yet. Words with ё, marked words,
    vowelless words and suffix particles such as -то are left as they are."""

    def mark(match: re.Match[str]) -> str:
        word = match.group(0)
        if STRESS_MARK in word or "ё" in word or "Ё" in word:
            return word
        vowels = [i for i, ch in enumerate(word) if ch in _VOWELS]
        if len(vowels) != 1:
            return word
        return word[: vowels[0] + 1] + STRESS_MARK + word[vowels[0] + 1 :]

    return _CYRILLIC_RUN.sub(mark, text)


def stressed_headword(plain: str, stressed: str) -> str:
    """`plain` with its word replaced by `stressed`, keeping any qualifier
    suffix. Falls back to `plain` when `stressed` is blank or spells a
    different word.
    """
    plain = plain.strip()
    bare = strip_qualifier(plain)
    candidate = stressed.strip()
    parts = [part.strip() for part in candidate.split(" / ")]
    if not candidate or any(strip_stress(part) != bare for part in parts):
        return plain
    return candidate + plain[len(bare) :]


def sanitize_word_slug(word: str) -> str:
    """Turn a Russian word/phrase into a filesystem-safe, readable slug.

    No hash suffix, by design (the user asked for `[word]_[slot].mp3`, not
    an opaque hash) -- but that is safe ONLY because it has been VERIFIED
    collision-free across the real 151-row source word list, including the
    genuinely awkward rows ("в / во", "ни... ни...", "-то", "несмотря на то,
    что", ...): see `test_slug_collision_free_across_real_source_word_list`.
    Every slug in the current list is distinct -- but the sanitizer must
    still treat two IDENTICAL Russian strings appearing under different
    parts of speech as a legitimate shared file, not a collision, should
    such a case ever recur (it has before, and does not today only because
    a duplicate note was removed from the source document).

    If a future word list ever produces a genuine collision (two DIFFERENT
    strings sanitizing to the same slug), that must be reported and
    resolved explicitly, never silently patched by re-adding a hash here.
    """
    normalized = unicodedata.normalize("NFC", audio_word(word))
    slug = _UNSAFE_RUN.sub("-", normalized)
    slug = _MULTI_HYPHEN.sub("-", slug).strip("-")
    if not slug:
        slug = "word"
    return slug


def build_filename(word: str, slot: str, dir_name: str | None = None) -> str:
    """The filename for one (word, slot) pair: `<word-slug>_<slot>.mp3`.

    When `dir_name` is `None`, returns the bare filename (no path join) --
    this is what the deck builder needs for the `Audio` field, which must
    hold bare filenames, never paths. When `dir_name` is given, joins as
    `os.path.join(dir_name, name)`.
    """
    word_slug = sanitize_word_slug(word)
    name = f"{word_slug}_{slot}.mp3"
    if dir_name is None:
        return name
    return os.path.join(dir_name, name)


# Keyed by the EXACT source-row text, table-driven, no branching logic
# elsewhere. `словно / будто` and `тоже / также` never reach `spoken_text_for`
# as combined strings any more -- they are split into standalone single-word
# rows upstream, in `immutable_words_plan.py`'s `ROW_SPLITS` -- so they need
# no override here; each split word speaks itself.
# Homographs told apart only by stress get their own recordings, so their
# rows map to distinct audio words instead of sharing the stripped spelling.
AUDIO_WORD_OVERRIDES: dict[str, str] = {
    "замок (stressed а)": "замок-а",
    "замок (stressed о)": "замок-о",
}

STRESSED_AUDIO_WORDS: dict[str, str] = {
    "за́мок": "замок-а",
    "замо́к": "замок-о",
}


def audio_word(source_text: str) -> str:
    """The word a row's recordings are named and voiced after."""
    source_text = source_text.strip()
    return AUDIO_WORD_OVERRIDES.get(source_text, strip_qualifier(source_text))


SPOKEN_TEXT_OVERRIDES: dict[str, str] = {
    "замок-а": "за́мок",
    "замок-о": "замо́к",
    "в / во": "во",
    "с / со": "со",
    "к / ко": "ко",
    "о / об": "об",
    "-то": "то",
    "-ка": "ка",
    "ни... ни...": "ни, ни",
    "то... то...": "то, то",
    "самого-самый": "са́мого",
    "самой-самый": "са́мой",
    "самому-самый": "са́мому",
    "самом-самый": "са́мом",
    "вместо": "вме́ста",
    "вспышка": "вспы́шка",
    "вступление": "вступле́ние",
    "щека": "щека́",
    "тариф": "тари́ф",
}


def spoken_text_for(source_text: str) -> str:
    """The text to actually send to a TTS API for `source_text`.

    A separate, later transform from filename-building: this is applied
    only at the point of building the API payload, never at the point of
    building a filename. `build_filename` always uses the raw source text.

    The one thing the two DO share is `strip_qualifier`: an editorial
    "(conjunction)"/"(adverb)" suffix is not part of the word, so it is
    absent from the filename and absent from what gets spoken. The override
    table is keyed on the stripped text, so "как (conjunction)" and plain
    "как" resolve through the same entry rather than needing one each.
    """
    stripped = audio_word(source_text)
    spoken = SPOKEN_TEXT_OVERRIDES.get(stripped)
    if spoken is None:
        spoken = SPOKEN_BY_AUDIO_WORD.get(stripped, stripped)
    return _sentence_form(spoken)


def _sentence_form(text: str) -> str:
    """Capitalised and closed with a full stop: a bare lowercase word makes
    the TTS model split it (a fragment, a gap, then the word)."""
    if not text:
        return text
    text = text[0].upper() + text[1:]
    return text if text[-1] in ".!?" else text + "."


_AUDIO_SRC = re.compile(r'<audio[^>]*\bsrc="([^"]+)"', re.I)


def audio_field_value(names: Iterable[str]) -> str:
    """An `Audio`-field value carrying `names`, one `<audio>` element each.

    Anki's media-usage scan (export bundling, import, Tools -> Check Media)
    reads note field text looking for REFERENCES, not for text that happens
    to resemble a filename: an av tag (`[sound:...]`, `[anki:tts]`) or an
    HTML media tag's `src`/`data`. A bare filename is therefore just a
    string, and every recording named only that way reads as unused and is
    offered for deletion, while an export gathers no audio at all.

    An av tag would mark them used but Anki autoplays every one of them, in
    order, before any template JS runs -- which is what makes picking a
    single voice impossible. An HTML `<audio>` element is the one shape that
    satisfies both: the scan counts it, and rendering it plays nothing,
    because only av tags feed Anki's own autoplay queue. `controls` makes
    each voice individually playable in the note editor, and `preload`
    keeps the card from fetching recordings it may never play. The card's
    own CSS hides the field, so none of it is visible during review.
    """
    return "".join(
        f'<audio src="{name}" controls preload="none"></audio>' for name in names
    )


def parse_audio_filenames(value: str) -> list[str]:
    """The filenames an `Audio`-field value references, in order.

    The inverse of `audio_field_value`, and the counterpart to the card
    template's own DOM read (`getElementsByTagName("audio")` in
    `card_audio`), so the Python side that looks these files up on disk
    agrees exactly with what the browser will try to play. An empty field
    yields `[]`, never `[""]`.
    """
    return [name.strip() for name in _AUDIO_SRC.findall(value) if name.strip()]


def get_anki_collection_path() -> str:
    if os.name == "nt":  # Windows
        return os.path.expanduser(
            "~\\AppData\\Roaming\\Anki2\\User 1\\collection.anki2"
        )
    elif os.name == "posix":  # macOS/Linux
        return os.path.expanduser("~/.local/share/Anki2/User 1/collection.anki2")
    else:
        raise OSError("Unsupported operating system")


def get_anki_media_dir(collection_path: str | None = None) -> str:
    """The Anki media directory sibling to the collection file.

    Derives from `collection_path` if given, else from
    `get_anki_collection_path()`.
    """
    return os.path.join(
        os.path.dirname(collection_path or get_anki_collection_path()),
        "collection.media",
    )
