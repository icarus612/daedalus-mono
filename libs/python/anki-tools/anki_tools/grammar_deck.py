#!/usr/bin/env python3
"""Install the Russian grammar-rule deck from `data/russian-grammar/case-endings.tsv`.

Writes straight into the real collection: one note type, one subdeck per source
table, one note per row. Notes are keyed by a deterministic GUID, so a re-run
updates them in place and never touches their scheduling.
"""

import argparse
import csv
import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path

from anki.collection import Collection
from anki.errors import AnkiException, DBError
from anki.utils import to_json_bytes

from anki_tools import card_audio, case_pill
from anki_tools.anki_identity import guid_for_row, notetype_id_for_name
from anki_tools.audio_naming import (
    build_filename,
    get_anki_collection_path,
    strip_stress,
)
from anki_tools.grammar_endings import (
    alphabet_file,
    displayed_ending,
    ending_audio_word,
    ending_slot,
    ending_spans,
    ending_tokens,
)

DATA_PATH = Path(__file__).parent / "data" / "russian-grammar" / "case-endings.tsv"
STRESS_PATH = Path(__file__).parent / "data" / "russian-grammar" / "example-stress.tsv"


def load_example_stress(path: str | os.PathLike = STRESS_PATH) -> dict[str, str]:
    """Example form as stored -> as displayed. Recordings are named after the
    stored form, so the stress marks live only in what the card shows."""
    with open(path, encoding="utf-8", newline="") as handle:
        return {
            row["form"]: row["displayed"]
            for row in csv.DictReader(handle, delimiter="\t")
        }


EXAMPLE_STRESS = load_example_stress()
DECK_ROOT = "Languages::Russian::2. Grammar"
OPTIONS_SOURCE_DECK = "Languages::Russian"
NOTE_TYPE_NAME = "Russian - Grammar Rules (Ellis Version)"
NOTE_TYPE_ID = notetype_id_for_name(NOTE_TYPE_NAME)
GUID_NAMESPACE = "Grammar"
FIELD_NAMES = ("Type", "Front", "Target", "Example", "Notes")
MALE_SLOT = "m2"
STRESS_DISPLAYED_ENDINGS = False
FEMALE_SLOT = "f1"
TABLE_SUBDECKS = {
    "Singular Noun Endings": "a. Singular Noun Endings",
    "Plural Noun Endings": "b. Plural Noun Endings",
    "Adjective Endings": "c. Adjective Endings",
    "Particles": "d. Particles",
    "Verb Endings": "e. Verb Endings",
}
SUBTITLES = {
    "Singular Noun Endings": "Singular Nouns",
    "Plural Noun Endings": "Plural Nouns",
    "Adjective Endings": "Adjectives",
    "Particles": "Particles",
    "Verb Endings": "Verbs",
}

_GENDER_COLOURS = {
    "Masculine": ("#0288d1", "#4fc3f7"),
    "Neutral": ("#00796b", "#4db6ac"),
    "Feminine": ("#ad1457", "#f48fb1"),
    "Plural": ("#6d4c41", "#bcaaa4"),
}
_TENSE_COLOURS = {
    "Present": ("#1565c0", "#90caf9"),
    "Past": ("#9a6700", "#ffb74d"),
    "Future": ("#c62828", "#ef9a9a"),
    "Imperative": ("#6a1b9a", "#ce93d8"),
    "Reflexive": ("#2e7d32", "#a5d6a7"),
}
_TENSES_JSON = "[" + ",".join(f'"{t}"' for t in _TENSE_COLOURS) + "]"
_CASES_JSON = "[" + ",".join(f'"{c}"' for c in case_pill.CASE_ORDER) + "]"
_GENDERS_JSON = "[" + ",".join(f'"{g}"' for g in _GENDER_COLOURS) + "]"
_COLOUR_SCRIPT = """<script>(function () {
  var root = document.querySelector('.g-card');
  if (!root || root.dataset.coloured) return;
  root.dataset.coloured = '1';
  var cases = @@CASES@@, genders = @@GENDERS@@, tenses = @@TENSES@@;
  var all = cases.concat(genders, tenses);
  var words = new RegExp('\\\\b(' + all.join('|') + ')\\\\b', 'g');
  function paint(el, kind) {
    if (!el) return;
    el.innerHTML = el.innerHTML.replace(words, function (w) {
      var slug = w.toLowerCase();
      if (cases.indexOf(w) >= 0) {
        return '<span class="' + kind + ' case-' + slug + '">' + w + '</span>';
      }
      if (tenses.indexOf(w) >= 0) {
        return '<span class="g-tense t-' + slug + '">' + w + '</span>';
      }
      return '<span class="g-gender g-' + slug + '">' + w + '</span>';
    });
  }
  var front = root.querySelector('.front');
  var text = front ? front.textContent : '';
  var asked = cases.filter(function (c) {
    return text.indexOf('→ ' + c) >= 0;
  })[0];
  var tense = tenses.filter(function (t) {
    return text.indexOf(t) === 0;
  })[0];
  asked = asked || tense;
  if (asked) root.classList.add('g-' + asked.toLowerCase());
  paint(front, 'case-text');
  function plain(t) { return t.replace(/\\u0301/g, ''); }
  function mark(span, keep) {
    var t = span.textContent, j = 0;
    for (var seen = 0; j < t.length && seen < keep; j++) if (t[j] !== '\\u0301') seen++;
    while (j < t.length && t[j] === '\\u0301') j++;
    if (j < t.length) {
      span.innerHTML = t.slice(0, j) + '<b class="g-end">' + t.slice(j) + '</b>';
    }
  }
  root.querySelectorAll('.ex-line').forEach(function (line) {
    var spans = Array.prototype.map.call(
      line.querySelectorAll(':scope > span:not(.ex-note)'),
      function (s) { return s.querySelector('.ex-w') || s; });
    if (spans.length < 3) return;
    var a = plain(spans[0].textContent), b = plain(spans[2].textContent);
    if (b.indexOf('-') > 0) {
      mark(spans[2], b.indexOf('-'));
      return;
    }
    if (b.length > a.length && b.slice(-a.length - 1) === ' ' + a) {
      var head = spans[2].textContent.length - spans[0].textContent.length;
      var t = spans[2].textContent;
      spans[2].innerHTML =
        '<b class="g-end">' + t.slice(0, head) + '</b>' + t.slice(head);
      return;
    }
    var stem = tense
      ? a.replace(/(ить|еть|ть)$/, '')
      : a.replace(/(ый|ий|ой|[аяоеьй])$/, '');
    var i = 0;
    while (i < stem.length && i < b.length && a[i] === b[i]) i++;
    mark(spans[0], i);
    mark(spans[2], i);
  });
})();</script>"""
_COLOUR_SCRIPT = _COLOUR_SCRIPT.replace("@@CASES@@", _CASES_JSON)
_COLOUR_SCRIPT = _COLOUR_SCRIPT.replace("@@GENDERS@@", _GENDERS_JSON)
_COLOUR_SCRIPT = _COLOUR_SCRIPT.replace("@@TENSES@@", _TENSES_JSON)

_HEADER_HTML = (
    '<div id="path"></div>\n<div id="deck">Russian - Grammar</div>\n'
    '<div id="subtitle">{{Deck}}</div>\n'
)
_HEADER_SCRIPT = (
    "<script>(function () {\n"
    "  var sub = document.getElementById('subtitle');\n"
    "  var parts = sub.innerText.split('::');\n"
    "  var leaf = parts[parts.length - 1].replace(/^[a-z]\\. /, '');\n"
    "  var names = @@SUBTITLES@@;\n"
    "  sub.innerHTML = names[leaf] || leaf;\n"
    "  document.getElementById('path').innerHTML = parts.join(' > ');\n"
    "})();</script>\n"
).replace("@@SUBTITLES@@", json.dumps(SUBTITLES, ensure_ascii=False))

QFMT = (
    _HEADER_HTML + '<div class="g-card">\n'
    '<div class="front">{{Front}}</div></div>\n' + _HEADER_SCRIPT + _COLOUR_SCRIPT
)
ENDING_GAP_MS = 500
_ENDING_AUTOPLAY_SCRIPT = """<script>(function () {
  var target = document.querySelector('.g-card .target');
  if (!target) return;
  var clips = target.getElementsByTagName('audio');
  if (!clips.length) return;
  var run = (window.gEndingRun || 0) + 1;
  window.gEndingRun = run;
  var i = 0;
  function next() {
    if (window.gEndingRun !== run || i >= clips.length) return;
    var clip = clips[i++];
    var done = false;
    function after() {
      if (done) return;
      done = true;
      setTimeout(next, @@GAP@@);
    }
    clip.onended = after;
    clip.onerror = after;
    clip.currentTime = 0;
    var playing = clip.play();
    if (playing && playing.catch) playing.catch(after);
  }
  setTimeout(next, 0);
})();</script>""".replace("@@GAP@@", str(ENDING_GAP_MS))
AFMT = (
    _HEADER_HTML + '<div class="g-card">\n'
    '<div class="front">{{Front}}</div>\n<hr id=answer>\n'
    '<div class="target">{{Target}}</div>\n'
    '{{#Example}}<div class="example">{{Example}}</div>{{/Example}}\n'
    '{{#Notes}}<div class="notes">{{Notes}}</div>{{/Notes}}</div>\n'
    + _HEADER_SCRIPT
    + _COLOUR_SCRIPT
    + _ENDING_AUTOPLAY_SCRIPT
)


def _grammar_colour_css() -> str:
    rules = []
    for name, (light, dark) in _GENDER_COLOURS.items():
        rules.append(f".g-{name.lower()} {{ color: {light}; }}")
        rules.append(f".nightMode .g-{name.lower()} {{ color: {dark}; }}")
    for name, (light, dark) in _TENSE_COLOURS.items():
        slug = name.lower()
        rules.append(f".t-{slug}, .g-{slug} .g-end {{ color: {light}; }}")
        night = f".nightMode .t-{slug}, .nightMode .g-{slug} .g-end"
        rules.append(f"{night} {{ color: {dark}; }}")
    for name in case_pill.CASE_ORDER:
        text, _, dark_text, _ = case_pill._PALETTE[name]
        slug = name.lower()
        rules.append(f".g-{slug} .g-end {{ color: {text}; }}")
        rules.append(f".nightMode .g-{slug} .g-end {{ color: {dark_text}; }}")
    return "\n".join(rules) + "\n"


CSS = """.card { font-family: arial; font-size: 22px; text-align: center;
  color: black; background-color: white; }
#path { color: #605C8B; font-size: .9rem; text-align: left; }
#deck { text-align: center; font-weight: bold; margin-top: 20px; }
#subtitle { text-align: center; font-size: 18px; color: #555; padding: 4px 0 10px;
  margin-bottom: 8px; border-bottom: 1px solid #555; }
.nightMode #subtitle { color: #bbb; }
.front { margin-top: 8px; }
.target { font-size: 34px; font-weight: bold; margin: 12px 0; }
.t-line { white-space: nowrap; font-size: min(1em, 6.5vw); }
.t-wrap { white-space: normal; font-size: min(.6em, 5vw); }
.target .audio-play-sm { margin-right: .3em; }
.example { font-size: min(22px, 5vw); color: black; display: grid;
  grid-template-columns: repeat(5, max-content);
  align-items: center; column-gap: 8px; row-gap: 8px;
  width: fit-content; max-width: 100%; margin: 8px auto; }
.notes { font-size: 16px; color: #666; margin-top: 12px; }
.ex-line { display: contents; }
.ex-line > :first-child { grid-column: 1; }
.ex-line > span { justify-self: start; text-align: left; }
.ex-note { grid-column: 5; margin-top: -6px; font-size: 15px; color: #888; }
.ex-noun { display: block; font-size: .8em; color: #888; }
.nightMode .ex-noun { color: #aaa; }
.nightMode .card, .card.nightMode { color: white; background-color: #2f2f31; }
.nightMode .notes { color: #aaa; }
.nightMode .example { color: white; }
.front .case-text { font-weight: bold; }
.g-gender, .g-tense { font-weight: bold; }
"""
CSS += _grammar_colour_css() + card_audio.AUDIO_BUTTON_CSS
CSS += "\n" + case_pill.CASE_PILL_CSS


@dataclass(frozen=True)
class Example:
    base: str
    form: str
    note: str
    slot: str
    noun: str = ""
    noun_form: str = ""


def _play_file(filename: str) -> str:
    return (
        f'<button class="{card_audio.BUTTON_CLASS} {card_audio.SMALL_BUTTON_CLASS}" '
        'onclick="this.nextElementSibling.play()">&#9654;</button>'
        f'<audio src="{filename}" preload="none"></audio>'
    )


def _play(word: str, slot: str) -> str:
    return _play_file(build_filename(word, slot))


def ending_file(ending: str) -> str:
    if len(ending) == 1:
        return alphabet_file(ending)
    return build_filename(ending_audio_word(ending), ending_slot(ending))


_TARGET_BREAK = re.compile(r" / | (?=\(-)")


def target_html(target: str, stress: bool | None = None) -> str:
    """`target` with a small play button right before each ending; more than
    one ending stacks one per line."""
    lines = _TARGET_BREAK.split(target)
    if len(ending_spans(target)) > 1 or ": " in target:
        return "".join(
            f'<div class="{_line_class(line)}">{_target_line(line, stress)}</div>'
            for line in lines
        )
    return _target_line(target, stress)


def _line_class(line: str) -> str:
    return "t-line t-wrap" if ": " in line else "t-line"


def _target_line(target: str, stress: bool | None) -> str:
    if stress is None:
        stress = STRESS_DISPLAYED_ENDINGS
    parts = []
    start = 0
    for index, ending in ending_spans(target):
        shown = displayed_ending(ending) if stress else ending
        parts.append(target[start:index] + _play_file(ending_file(ending)))
        parts.append("-" + shown)
        start = index + 1 + len(ending)
    return "".join(parts) + target[start:]


def _example_word(word: str, noun: str) -> str:
    shown = EXAMPLE_STRESS.get(word, word)
    if not noun:
        return f"<span>{shown}</span>"
    return (
        f'<span><span class="ex-w">{shown}</span>'
        f'<span class="ex-noun">{noun}</span></span>'
    )


def example_line(example: Example) -> str:
    note = f' <span class="ex-note">({example.note})</span>' if example.note else ""
    return (
        '<div class="ex-line">'
        f"{_play(example.base, example.slot)}"
        f"{_example_word(example.base, example.noun)}"
        "<span>&rarr;</span>"
        f"{_play(example.form, example.slot)}"
        f"{_example_word(example.form, example.noun_form)}{note}"
        "</div>"
    )


@dataclass(frozen=True)
class GrammarRow:
    table: str
    type: str
    front: str
    target: str
    examples: tuple[Example, ...]
    notes: str
    pinned_guid: str = ""

    @property
    def guid(self) -> str:
        return self.pinned_guid or guid_for_row(
            strip_stress(self.front), GUID_NAMESPACE
        )

    @property
    def deck(self) -> str:
        return f"{DECK_ROOT}::{TABLE_SUBDECKS[self.table]}"

    def fields(self) -> list[str]:
        example = "".join(example_line(e) for e in self.examples)
        return [self.type, self.front, target_html(self.target), example, self.notes]


class SourceError(Exception):
    pass


EXAMPLE_SLOTS = (MALE_SLOT, FEMALE_SLOT, MALE_SLOT)


def _examples(record: dict[str, str | None]) -> tuple[Example, ...]:
    """Examples 1 and 2 are required; example 3 only when its base is filled."""
    examples = []
    for number, slot in enumerate(EXAMPLE_SLOTS, start=1):
        cell = {
            key: record.get(f"Example {number} {key}") or ""
            for key in ("Base", "Form", "Note", "Noun", "Noun Form")
        }
        if number == 3 and not (cell["Base"] or cell["Form"]):
            continue
        examples.append(
            Example(
                cell["Base"],
                cell["Form"],
                cell["Note"],
                slot,
                cell["Noun"],
                cell["Noun Form"],
            )
        )
    return tuple(examples)


def parse_rows(path: str | os.PathLike = DATA_PATH) -> list[GrammarRow]:
    """Parse the TSV, rejecting unknown tables, blank targets, duplicate GUIDs
    and fronts repeated within a table."""
    with open(path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)
        rows = [
            GrammarRow(
                table=r["Table"],
                type=r["Type"],
                front=r["Front"],
                target=r["Target"],
                examples=_examples(r),
                notes=r["Notes"],
                pinned_guid=r.get("GUID") or "",
            )
            for r in reader
        ]
    seen: set[tuple[str, str]] = set()
    guids: set[str] = set()
    for row in rows:
        if row.table not in TABLE_SUBDECKS:
            raise SourceError(f"unknown table {row.table!r} for {row.front!r}")
        if not row.front.strip() or not row.target.strip():
            raise SourceError(f"blank front or target: {row!r}")
        for example in row.examples:
            if not example.base.strip() or not example.form.strip():
                raise SourceError(f"blank example for {row.front!r}")
        if row.guid in guids:
            raise SourceError(f"duplicate guid: {row.guid!r}")
        guids.add(row.guid)
        if (row.table, row.front) in seen:
            raise SourceError(f"duplicate front: {row.front!r}")
        seen.add((row.table, row.front))
    return rows


def ensure_notetype(col: Collection) -> dict:
    """Create the note type under its fixed id, or update its templates in place."""
    existing = col.models.get(NOTE_TYPE_ID)
    if existing is not None:
        existing["tmpls"][0]["qfmt"] = QFMT
        existing["tmpls"][0]["afmt"] = AFMT
        existing["css"] = CSS
        col.models.update_dict(existing)
        return col.models.get(NOTE_TYPE_ID)
    model = col.models.new(NOTE_TYPE_NAME)
    for name in FIELD_NAMES:
        col.models.add_field(model, col.models.new_field(name))
    model["sortf"] = FIELD_NAMES.index("Front")
    template = col.models.new_template("Rule")
    template["qfmt"] = QFMT
    template["afmt"] = AFMT
    col.models.add_template(model, template)
    model["css"] = CSS
    model["id"] = NOTE_TYPE_ID
    model["mod"] = int(time.time())
    model["usn"] = -1
    # add_dict panics on a preset id; this call keeps ours (usn -1 so it syncs).
    col._backend.add_or_update_notetype(
        json=to_json_bytes(model), preserve_usn_and_mtime=True, skip_checks=False
    )
    return col.models.get(NOTE_TYPE_ID)


def ensure_decks(col: Collection) -> dict[str, int]:
    """Create the deck tree, giving new decks the parent Russian deck's options."""
    source = col.decks.by_name(OPTIONS_SOURCE_DECK)
    conf_id = source["conf"] if source is not None else 1
    deck_ids: dict[str, int] = {}
    for name in [DECK_ROOT] + [f"{DECK_ROOT}::{s}" for s in TABLE_SUBDECKS.values()]:
        is_new = col.decks.id_for_name(name) is None
        deck_id = col.decks.id(name, create=True)
        if is_new:
            deck = col.decks.get(deck_id)
            deck["conf"] = conf_id
            col.decks.save(deck)
        deck_ids[name] = deck_id
    return deck_ids


def audio_words(rows: list[GrammarRow]) -> dict[str, set[str]]:
    """Every word each voice must have a recording of, keyed by slot."""
    needed: dict[str, set[str]] = {MALE_SLOT: set(), FEMALE_SLOT: set()}
    for row in rows:
        for example in row.examples:
            needed[example.slot].update((example.base, example.form))
        for ending in ending_tokens(row.target):
            if len(ending) > 1:
                needed[ending_slot(ending)].add(ending_audio_word(ending))
    return needed


@dataclass(frozen=True)
class ApplyResult:
    added: int
    updated: int
    unchanged: int


def apply_rows(col: Collection, rows: list[GrammarRow]) -> ApplyResult:
    """Add missing notes and refresh changed fields; scheduling is never touched."""
    model = ensure_notetype(col)
    deck_ids = ensure_decks(col)
    added = updated = unchanged = 0
    for row in rows:
        note_id = col.db.scalar("select id from notes where guid = ?", row.guid)
        if note_id is None:
            note = col.new_note(model)
            note.guid = row.guid
            for name, value in zip(FIELD_NAMES, row.fields()):
                note[name] = value
            col.add_note(note, deck_ids[row.deck])
            added += 1
            continue
        note = col.get_note(note_id)
        if [note[name] for name in FIELD_NAMES] == row.fields():
            unchanged += 1
            continue
        for name, value in zip(FIELD_NAMES, row.fields()):
            note[name] = value
        col.update_note(note)
        updated += 1
    return ApplyResult(added, updated, unchanged)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anki-grammar-deck",
        description="Install or refresh the Russian grammar-rule deck.",
    )
    parser.add_argument("--collection", default=None)
    parser.add_argument("--source", default=str(DATA_PATH))
    parser.add_argument("--no-backup", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    rows = parse_rows(args.source)
    counts: dict[str, int] = {}
    for row in rows:
        counts[row.deck] = counts.get(row.deck, 0) + 1
    for deck, n in counts.items():
        print(f"{deck}: {n}")
    if args.dry_run:
        print(f"Dry run: {len(rows)} rows parsed, nothing written.")
        return
    collection_path = args.collection or get_anki_collection_path()
    try:
        col = Collection(collection_path)
    except (DBError, AnkiException) as exc:
        print(f"Could not open the collection (is Anki running?): {exc}")
        raise SystemExit(1)
    try:
        if not args.no_backup:
            backup_dir = os.path.join(os.path.dirname(collection_path), "backups")
            col.create_backup(
                backup_folder=backup_dir, force=True, wait_for_completion=True
            )
        result = apply_rows(col, rows)
        print(
            f"added {result.added}, updated {result.updated}, "
            f"unchanged {result.unchanged}"
        )
    finally:
        col.close()


if __name__ == "__main__":
    main()
