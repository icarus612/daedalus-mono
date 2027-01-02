"""Contract tests for anki_tools.meaning_block, written from the contracts alone."""

import colorsys
import copy
import functools
import itertools
import re

import pytest
from anki.collection import Collection
from anki.utils import to_json_bytes

from anki_tools import (
    card_audio,
    case_pill,
    examples_field,
    immutable_words,
    meaning_block,
    prompt_hint,
    variant_pairs,
)
from anki_tools.audio_naming import audio_field_value

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import sync_playwright  # noqa: E402

ACUTE = "\u0301"
MOBILE = 390
MEANING_FIELDS = ("Core Idea", "Uses", "Use Examples", "Watch Out")
OLD_EXAMPLE = "OLDEXAMPLETEXT"

_DECK_SCRIPT = """<script>
  var deck = document.getElementById("deck");
  var names = deck.innerText.split("::");
  deck.innerHTML = "Russian - " + names[names.length - 1];
  document.getElementById("path").innerHTML = names.join(" > ");
</script>"""

_DETAILS = """<div id="additional-info">{{Additional Info}}</div>
<script>
  function addTitle(id, title) {
    let el = document.getElementById(id);
    if (el.innerText) {
      let t = document.createElement("div");
      t.classList.add("title");
      t.innerHTML = title;
      let b = document.createElement("div");
      b.classList.add("body");
      b.innerHTML = el.innerHTML;
      while (el.firstChild) el.removeChild(el.firstChild);
      el.append(t, b);
    }
  }
  addTitle("additional-info", "&#9432;");
</script>"""

_TRANSLATION = '<div id="translation">\n\t\t{{Translation}}\n\t</div>'

_RUSSIAN_ROW = (
    f'{prompt_hint.CUE_ROW_OPEN}<span id="russian">{{{{Russian}}}}</span>\n'
    '<span id="russian-distinction">{{#Russian Distinction}}'
    "({{Russian Distinction}}){{/Russian Distinction}}</span></div>"
)


def _hinted(html):
    return case_pill.add_pill_block(
        prompt_hint.add_prompt_hint(html, "English Distinction")
    )


def _immutable_sides():
    audio = card_audio.audio_block("Audio", "audio", "__meaningTestAudio")
    pronunciation = '<div id="pronunciation">{{hint:Pronunciation}}</div>'
    english_front = _hinted(
        '<div id="front">\n\t<div id="path"></div>\n\t<div id="deck">{{Deck}}</div>\n\t'
        f"{_TRANSLATION}\n</div>\n{_DECK_SCRIPT}"
    )
    english_back = examples_field.add_examples_block(
        f'{{{{FrontSide}}}}\n\n<div id="back">\n{audio}{_RUSSIAN_ROW}\n'
        f"{pronunciation}\n{_DETAILS}\n</div>"
    )
    russian_front = f'<div id="front">\n{audio}{_RUSSIAN_ROW}\n{pronunciation}\n</div>'
    russian_back = examples_field.add_examples_block(
        _hinted(
            f'{{{{FrontSide}}}}\n\n<div id="back">\n{_TRANSLATION}\n{_DETAILS}\n</div>'
        )
    )
    return {
        "Russian": (russian_front, russian_back),
        "English": (english_front, english_back),
    }


_LINE = """<div id="pair-SLOT" class="pair-line tappable" onclick="playFN(event)">\
<span id="pair-SLOT-slot">\
<span id="pair-SLOT-slot-data" class="hidden">{{FIELD}}</span>\
</span>
<script>
(function () {
  window.playFN = function (event) {
    if (event) { event.stopPropagation(); event.preventDefault(); }
    var player = document.getElementById("pair-SLOT-slot-player");
    if (!player) return;
    player.currentTime = 0;
    player.play();
  };
  var source = document.querySelector("#pair-SLOT-slot-data audio");
  if (!source) return;
  var file = source.getAttribute("src");
  setTimeout(function () {
    var slot = document.getElementById("pair-SLOT-slot");
    if (!slot || document.getElementById("pair-SLOT-slot-player")) return;
    var player = document.createElement("audio");
    player.id = "pair-SLOT-slot-player";
    player.src = file + "?v=" + Date.now();
    var button = document.createElement("button");
    button.type = "button";
    button.className = "audio-play audio-play-sm";
    button.textContent = "\\u25b6";
    slot.appendChild(player);
    slot.appendChild(button);
    document.getElementById("pair-SLOT").classList.add("audio-line");
  }, 0);
})();
</script>
 <span class="pair-word">{{WORD}}</span> \
<span class="pair-label">(LABEL)</span></div>"""

_PLAY_DEFAULT = """<script>
setTimeout(function () {
  var player = document.getElementById("pair-default-slot-player");
  if (player) player.play();
}, 50);
</script>"""


def _line(slot, field, word, label):
    swaps = {
        "SLOT": slot,
        "FN": f"Pair{slot.title()}",
        "FIELD": field,
        "WORD": word,
        "LABEL": label,
    }
    return re.sub("|".join(swaps), lambda match: swaps[match[0]], _LINE)


def _live_pair_sides():
    top = '<div id="path"></div>\n<div id="deck">{{Deck}}</div>\n'
    default = _line("default", "Audio", "Russian", "default")
    variant = _line("variant", "Variant Audio", "Variant", "{{Register}}")

    def front(field, word):
        audio = card_audio.audio_block(field, "audio", "__variantPairsAudioChoice")
        row = _RUSSIAN_ROW.replace("{{Russian}}", f"{{{{{word}}}}}")
        return f'<div id="front">\n{top}{audio}{row}\n</div>\n{_DECK_SCRIPT}'

    def back(line):
        return examples_field.add_examples_block(
            _hinted(
                f'{{{{FrontSide}}}}\n\n<div id="back">\n{_TRANSLATION}\n'
                '<div class="pair-lines"><div class="pair-heading">Alternative Russian:'
                f"</div>{line}</div>\n{_DETAILS}\n</div>"
            )
        )

    english_front = _hinted(
        f'<div id="front">\n{top}{_TRANSLATION}\n</div>\n{_DECK_SCRIPT}'
    )
    english_back = examples_field.add_examples_block(
        '{{FrontSide}}\n\n<div id="back">\n'
        f'<div class="pair-lines">{default}{variant}</div>\n'
        f"{_PLAY_DEFAULT}\n{_DETAILS}\n</div>"
    )
    by_name = {
        "Russian": (front("Audio", "Russian"), back(variant)),
        "Variant": (front("Variant Audio", "Variant"), back(default)),
        "English": (english_front, english_back),
    }
    return {name: by_name[name] for name in variant_pairs.TEMPLATE_NAMES}


IMMUTABLE = _immutable_sides()
SHIPPED_PAIR = {
    name: tuple(variant_pairs.TEMPLATES[name]) for name in variant_pairs.TEMPLATE_NAMES
}
PAIR = {
    name: tuple(map(meaning_block.remove_meaning_blocks, sides))
    for name, sides in SHIPPED_PAIR.items()
}
SOURCES = {"immutable": IMMUTABLE, "pair": PAIR, "live-pair": _live_pair_sides()}

IMMUTABLE_FIELDS = (
    "Russian",
    "Translation",
    "Pronunciation",
    "Part of Speech",
    "Audio",
    "Additional Info",
    "Examples",
    "Russian Distinction",
    "English Distinction",
    "Case",
)
FIELDS = {
    "immutable": IMMUTABLE_FIELDS + MEANING_FIELDS,
    "pair": tuple(variant_pairs.FIELD_NAMES) + MEANING_FIELDS,
    "live-pair": tuple(variant_pairs.FIELD_NAMES) + MEANING_FIELDS,
}


COMMENT = re.compile(r"<!--.*?-->", re.S)
FRONT_SLOT = "@@FRONT-SLOT@@"
PROBE = "\n<!-- PROBEHEAD `{{FrontSide}}` PROBETAIL -->"


def _without_comments(html):
    return COMMENT.sub("", html)


BASE_CSS = "\n\n".join(
    [
        ".card { font-family: arial; font-size: 20px; text-align: center; "
        "color: black; background-color: white; }\n"
        ".card.nightMode { color: #fcfcfc; background-color: #2c2c2c; }",
        card_audio.AUDIO_BUTTON_CSS,
        examples_field.EXAMPLES_CSS,
        prompt_hint.PROMPT_HINT_CSS,
        case_pill.CASE_PILL_CSS,
        meaning_block.remove_meaning_css(variant_pairs.PAIR_CSS),
    ]
)


def _pill(case):
    if not case:
        return ""
    return f'<span class="case-pill case-{case_pill.case_slug(case)}">{case}</span>'


def _use_row(name, english, case):
    return (
        f'<div class="use-row"><span class="use-name">{name}</span>'
        f'<span class="use-english">{english}</span>{_pill(case)}</div>'
    )


def _use_block(row, russian, english):
    return (
        f'<div class="use-block">{row}<div class="use-ru">{russian}</div>'
        f'<div class="use-en">{english}</div></div>'
    )


USES = (
    ("In return for", "for", "Accusative"),
    ("Behind something", "behind", "Instrumental"),
    (
        "Within the span of a remarkably long stretch of time",
        "in the course of an exceptionally long period",
        "",
    ),
)
STRESSED_RU = (
    f"Спаси{ACUTE}бо за по{ACUTE}мощь и за о{ACUTE}чень до{ACUTE}лгое ожида{ACUTE}ние."
)
STRESSED_EN = f"Thanks for the word за{ACUTE}."

COMMON = {
    "Translation": "for<br>behind",
    "English Distinction": "asking about the reason",
    "Pronunciation": "za",
    "Part of Speech": "Preposition",
    "Audio": audio_field_value(["a.mp3"]),
    "Additional Info": f"Note about за{ACUTE} here",
    "Examples": OLD_EXAMPLE,
}
NO_MEANING = dict.fromkeys(MEANING_FIELDS, "")

SEVERAL = {
    "Core Idea": "Something standing on the far side, or traded across it",
    "Uses": "".join(_use_row(*use) for use in USES),
    "Use Examples": "".join(
        _use_block(_use_row(*use), STRESSED_RU, STRESSED_EN) for use in USES
    ),
    "Watch Out": f"Not the same as пе{ACUTE}ред.",
}
ONE_USE = {
    "Core Idea": "Credit given to a cause",
    "Uses": "",
    "Use Examples": _use_block("", STRESSED_RU, STRESSED_EN),
    "Watch Out": "Only for good causes.",
}

WORDS = {
    "several": {**COMMON, "Case": "Accusative, Instrumental", **SEVERAL},
    "one": {**COMMON, "Case": "Dative", **ONE_USE},
}


def _values(kind, word):
    values = dict(WORDS[word])
    if kind == "immutable":
        values["Russian"] = "за"
    else:
        values.update(
            {
                "Russian": "за",
                "Russian Stressed": "за",
                "Variant": "заради",
                "Variant Stressed": "заради",
                "Register": "colloquial",
                "Variant Audio": audio_field_value(["b.mp3"]),
            }
        )
    return values


def _echo_slots(note_type):
    for template in note_type["tmpls"]:
        template["qfmt"] = template["qfmt"].replace("{{FrontSide}}", "")
        template["afmt"] = template["afmt"].replace("{{FrontSide}}", FRONT_SLOT)


class Cards:
    def __init__(self, path, base=BASE_CSS):
        self.col = Collection(str(path))
        self.types = {}
        for kind, sides in SOURCES.items():
            self.types[kind, False] = self._register(kind, "plain", sides, base)
            self.types[kind, True] = self._meaning_type(kind, "meaning", sides, base)
            probed = {name: (q, a + PROBE) for name, (q, a) in sides.items()}
            if kind == "pair":
                probed = {name: (q, a + PROBE) for name, (q, a) in SHIPPED_PAIR.items()}
            self.types[kind, "echo"] = self._meaning_type(
                kind, "echo", probed, base, _echo_slots
            )

    def _meaning_type(self, kind, label, sides, base, edit=None):
        if kind == "pair":
            if label == "meaning":
                sides = SHIPPED_PAIR
            css = meaning_block.add_meaning_css(base)
            return self._register(kind, label, sides, css, edit=edit)
        return self._register(kind, label, sides, base, layout=True, edit=edit)

    def _register(self, kind, label, sides, css, layout=False, edit=None):
        models = self.col.models
        note_type = models.new(f"{kind} {label}")
        for name in FIELDS[kind]:
            note_type["flds"].append(models.new_field(name))
        for name, (qfmt, afmt) in sides.items():
            template = models.new_template(name)
            template["qfmt"], template["afmt"] = qfmt, afmt
            note_type["tmpls"].append(template)
        note_type["css"] = css
        if layout:
            immutable_words.add_meaning_layout(self.col, note_type)
        if edit:
            edit(note_type)
        note_type_id = self.col._backend.add_or_update_notetype(
            json=to_json_bytes(note_type),
            preserve_usn_and_mtime=True,
            skip_checks=False,
        )
        return models.get(note_type_id)

    def render(self, kind, values, meaning=True):
        note_type = self.types[kind, meaning]
        note = self.col.new_note(note_type)
        for name in FIELDS[kind]:
            note[name] = values.get(name, "")
        self.col.add_note(note, self.col.decks.id("Russian::1. Prepositions"))
        sides = {}
        for card in note.cards():
            output = card.render_output()
            name = note_type["tmpls"][card.ord]["name"]
            sides[name] = (output.question_text, output.answer_text)
        assert set(sides) == set(SOURCES[kind])
        return sides, note_type["css"]


@pytest.fixture(scope="module")
def cards(tmp_path_factory):
    scratch = Cards(tmp_path_factory.mktemp("meaning") / "scratch.anki2")
    yield scratch
    scratch.col.close()


@pytest.fixture(scope="module")
def browser():
    try:
        playwright = sync_playwright().start()
    except Exception as error:
        pytest.skip(f"WebKit unavailable: playwright did not start: {error}")
    try:
        webkit = playwright.webkit.launch()
    except Exception as error:
        playwright.stop()
        pytest.skip(f"WebKit cannot launch: {error}")
    yield webkit
    webkit.close()
    playwright.stop()


@pytest.fixture
def page(browser):
    fresh = browser.new_page(viewport={"width": MOBILE, "height": 900})
    errors = []
    fresh.on("pageerror", lambda error: errors.append(str(error)))
    yield fresh
    fresh.close()
    assert errors == []


PLAY_STUB = """<script>
window.__plays = [];
HTMLMediaElement.prototype.play = function () {
  window.__plays.push(this);
  return Promise.resolve();
};
</script>"""


def _load(page, html, css, night=False):
    body_class = "card nightMode" if night else "card"
    page.set_content(
        "<!doctype html><html><head>"
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"{PLAY_STUB}<style>{css}</style></head>"
        f'<body class="{body_class}">{html}</body></html>'
    )
    page.wait_for_timeout(150)


SNAPSHOT_JS = """
() => {
  const elements = Array.from(document.body.querySelectorAll('*'))
    .filter(e => !['SCRIPT', 'STYLE', 'BR'].includes(e.tagName))
    .map(e => [e, e.getBoundingClientRect()])
    .filter(([e, r]) => r.width > 0 && r.height > 0)
    .map(([e, r]) => [e.tagName, e.id, e.getAttribute('class') || '',
      Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]);
  return {elements, text: document.body.innerText.replace(/\\s+/g, ' ').trim()};
}
"""

VISIBLE_JS = """
(selector) => Array.from(document.querySelectorAll(selector))
  .filter(e => e.getBoundingClientRect().height > 0 &&
    getComputedStyle(e).visibility !== 'hidden')
  .map(e => e.id || e.getAttribute('class').split(' ')[0])
"""


def _visible(page, selector):
    return page.evaluate(VISIBLE_JS, selector)


PARTS = {
    "deck": "#deck",
    "audio": ".audio-play:not(.audio-play-sm)",
    "russian": "#russian",
    "forms": ".pair-lines",
    "core-idea": "#core-idea",
    "translation": "#translation",
    "pills": ".case-pills",
    "uses": "#uses",
    "info": "#additional-info",
    "use-examples": "#use-examples",
    "watch-out": "#watch-out",
    "examples": "#examples",
}

PARTS_JS = """
(parts) => Object.entries(parts)
  .flatMap(([name, selector]) => Array.from(document.querySelectorAll(selector))
    .filter(e => getComputedStyle(e).visibility !== 'hidden')
    .map(e => [name, e.getBoundingClientRect()])
    .filter(([n, r]) => r.height > 0)
    .map(([n, r]) => [n, r.top, r.bottom]))
  .sort((a, b) => a[1] - b[1])
"""


def _parts(page):
    return page.evaluate(PARTS_JS, PARTS)


def _order(page):
    found = _parts(page)
    for above, below in zip(found, found[1:]):
        assert above[2] <= below[1] + 0.5, (above, below)
    return [name for name, _top, _bottom in found]


def _meaning_parts(word):
    return ["uses"] if word == "several" else ["translation", "pills"]


def _back_order(kind, name, word):
    meaning = _meaning_parts(word)
    tail = ["info", "use-examples", "watch-out"]
    if name == "English":
        top = ["deck", "forms"] if kind != "immutable" else ["deck", "audio", "russian"]
        return top + meaning + tail
    top = ["deck"] if kind != "immutable" else []
    alternative = ["forms"] if kind != "immutable" else []
    return top + ["audio", "russian"] + meaning + alternative + tail


def _text(page):
    return page.evaluate("() => document.body.innerText").lower()


SIDE_CASES = [
    (kind, name, side)
    for kind, sides in SOURCES.items()
    for name in sides
    for side in (0, 1)
]
SIDE_IDS = [f"{k}-{n}-{'qa'[s]}" for k, n, s in SIDE_CASES]
IDEA_CASES = [(k, n, s) for k, n, s in SIDE_CASES if n == "English" or s == 1]
IDEA_IDS = [f"{k}-{n}-{'qa'[s]}" for k, n, s in IDEA_CASES]
TOP_IDEA_CASES = [(kind, "English", 0) for kind in SOURCES]
TOP_IDEA_IDS = [f"{k}-{n}-q" for k, n, _s in TOP_IDEA_CASES]
CARD_CASES = [(kind, name) for kind, sides in SOURCES.items() for name in sides]
CARD_IDS = [f"{k}-{n}" for k, n in CARD_CASES]


@pytest.mark.parametrize("night", [False, True], ids=["light", "night"])
@pytest.mark.parametrize("case", ["Accusative", ""], ids=["case", "nocase"])
@pytest.mark.parametrize("kind,name,side", SIDE_CASES, ids=SIDE_IDS)
def test_empty_fields_leave_every_side_as_before(
    cards, page, kind, name, side, case, night
):
    values = {**_values(kind, "several"), **NO_MEANING, "Case": case}
    snapshots = []
    for meaning in (False, True):
        sides, css = cards.render(kind, values, meaning)
        _load(page, sides[name][side], css, night)
        snapshots.append(page.evaluate(SNAPSHOT_JS))
    assert snapshots[0]["elements"]
    assert snapshots[1] == snapshots[0]


@pytest.mark.parametrize("kind", SOURCES)
def test_snapshot_comparison_detects_filled_fields(cards, page, kind):
    snapshots = []
    for meaning in (False, True):
        sides, css = cards.render(kind, _values(kind, "several"), meaning)
        _load(page, sides["English"][0], css)
        snapshots.append(page.evaluate(SNAPSHOT_JS))
    assert snapshots[1] != snapshots[0]


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("kind", SOURCES)
def test_english_front_order(cards, page, kind, word):
    sides, css = cards.render(kind, _values(kind, word))
    _load(page, sides["English"][0], css)
    assert _order(page) == ["deck", *_meaning_parts(word), "core-idea"]


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_back_order(cards, page, kind, name, word):
    sides, css = cards.render(kind, _values(kind, word))
    _load(page, sides[name][1], css)
    assert _order(page) == _back_order(kind, name, word)


@pytest.mark.parametrize("kind,name,side", SIDE_CASES, ids=SIDE_IDS)
def test_order_without_a_core_idea_is_the_old_one(cards, page, kind, name, side):
    values = {**_values(kind, "several"), **NO_MEANING}
    orders = []
    for meaning in (False, True):
        sides, css = cards.render(kind, values, meaning)
        _load(page, sides[name][side], css)
        orders.append(_order(page))
    assert orders[1] == orders[0]
    if name == "English" or side == 1:
        assert orders[1].count("translation") == 1
        assert orders[1].count("pills") == 1
    else:
        assert "russian" in orders[1]
    assert not {"core-idea", "uses", "use-examples", "watch-out"} & set(orders[1])


MEANING_STATES = {"several": False, "one": True, "none": True}


@pytest.mark.parametrize("state", MEANING_STATES)
@pytest.mark.parametrize("kind,name,side", IDEA_CASES, ids=IDEA_IDS)
def test_translation_cue_and_pills_are_hidden_only_when_uses_show(
    cards, page, kind, name, side, state
):
    if state == "none":
        values = {**_values(kind, "several"), **NO_MEANING}
    else:
        values = _values(kind, state)
    sides, css = cards.render(kind, values)
    _load(page, sides[name][side], css)
    shown = int(MEANING_STATES[state])
    for selector in ("#translation", "#prompt-hint", ".case-pills"):
        assert len(_visible(page, selector)) == shown, selector
    assert len(_visible(page, "#uses")) == 1 - shown
    cue = values["English Distinction"].lower()
    assert _text(page).count(cue) == shown


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_nothing_is_visible_twice_after_the_flip(cards, page, kind, name, word):
    values = _values(kind, word)
    sides, css = cards.render(kind, values)
    _load(page, sides[name][1], css)
    order = _order(page)
    assert len(order) == len(set(order)), order
    text = _text(page)
    assert text.count(values["Core Idea"].lower()) == 1
    if word == "one":
        assert _visible(page, ".case-pill") == ["case-pill"]
        assert _visible(page, ".use-row") == []
        return
    assert len(_visible(page, "#uses .use-row")) == len(USES)
    assert len(_visible(page, "#use-examples .use-row")) == len(USES)
    assert len(_visible(page, ".use-english")) == len(USES)
    for use_name, _english, _case in USES:
        assert text.count(use_name.lower()) == 2, use_name


PLAYS_JS = """
() => {
  const calls = window.__plays.filter(a => a.isConnected);
  const autoplay = Array.from(document.querySelectorAll('audio'))
    .filter(a => a.autoplay);
  const file = a => (a.getAttribute('src') || '').split('?')[0];
  return {
    heard: Array.from(new Set([...calls, ...autoplay])).map(file).sort(),
    repeated: calls.filter((a, i) => !a.autoplay && calls.indexOf(a) !== i).map(file),
  };
}
"""


def _expected_buttons(kind, name, side):
    if kind == "immutable":
        return 0 if (name, side) == ("English", 0) else 1
    if side == 0:
        return 0 if name == "English" else 1
    return 2


def _expected_plays(name):
    if name == "English":
        return [[], ["a.mp3"]]
    return [["b.mp3" if name == "Variant" else "a.mp3"], []]


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("meaning", [False, True], ids=["plain", "meaning"])
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_audio_shows_once_and_plays_once(cards, page, kind, name, meaning, word):
    sides, css = cards.render(kind, _values(kind, word), meaning)
    page.goto("about:blank")
    heard = []
    for side in (0, 1):
        _load(page, sides[name][side], css)
        found = page.evaluate(PLAYS_JS)
        assert found["repeated"] == [], side
        heard.append(found["heard"])
        shown = _visible(page, ".audio-play")
        assert len(shown) == _expected_buttons(kind, name, side), side
    assert heard == _expected_plays(name)


def _tap_targets(kind, name):
    main = {"Russian": "a.mp3", "Variant": "b.mp3"}
    if kind == "immutable":
        return {".audio-play": "a.mp3"}
    default = {"#pair-default .pair-word": "a.mp3"}
    variant = {"#pair-variant .pair-word": "b.mp3"}
    if name == "English":
        return {**default, **variant}
    other = variant if name == "Russian" else default
    return {".audio-play:not(.audio-play-sm)": main[name], **other}


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_tapping_a_visible_player_on_a_back_plays_its_file(
    cards, page, kind, name, word
):
    sides, css = cards.render(kind, _values(kind, word))
    page.goto("about:blank")
    for side in (0, 1):
        _load(page, sides[name][side], css)
    for selector, file in _tap_targets(kind, name).items():
        page.evaluate("window.__plays = []")
        page.click(selector)
        played = page.evaluate(
            "window.__plays.map(a => a.getAttribute('src').split('?')[0])"
        )
        assert played == [file], selector


PAIR_CARDS = [(k, n) for k, n in CARD_CASES if k != "immutable"]
PAIR_IDS = [f"{k}-{n}" for k, n in PAIR_CARDS]

LINES_ORDER_JS = """
() => Array.from(document.querySelectorAll('.pair-line'))
  .filter(e => e.getBoundingClientRect().height > 0)
  .map(e => ({
    id: e.id,
    top: e.getBoundingClientRect().top,
    bottom: e.getBoundingClientRect().bottom,
    word: e.querySelector('.pair-word').innerText.trim(),
    label: e.querySelector('.pair-label').innerText.trim(),
    buttons: e.querySelectorAll('.audio-play-sm').length,
  }))
"""


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("kind,name", PAIR_CARDS, ids=PAIR_IDS)
def test_pair_back_shows_each_form_in_its_place(cards, page, kind, name, word):
    values = _values(kind, word)
    sides, css = cards.render(kind, values)
    _load(page, sides[name][1], css)
    lines = page.evaluate(LINES_ORDER_JS)
    forms = {
        "pair-default": (values["Russian"], "(default)"),
        "pair-variant": (values["Variant"], f"({values['Register']})"),
    }
    wanted = {
        "English": ["pair-default", "pair-variant"],
        "Russian": ["pair-variant"],
        "Variant": ["pair-default"],
    }[name]
    assert [line["id"] for line in lines] == wanted
    for line in lines:
        assert (line["word"], line["label"]) == forms[line["id"]], line
        assert line["buttons"] == 1, line
    meaning = "#uses" if word == "several" else "#translation"
    block = page.locator(f"{meaning} >> visible=true").bounding_box()
    if name == "English":
        assert lines[0]["bottom"] <= lines[1]["top"] + 0.5
        assert lines[1]["bottom"] <= block["y"] + 0.5
        assert "alternative russian" not in _text(page)
    else:
        assert block["y"] + block["height"] <= lines[0]["top"] + 0.5
        assert _text(page).count("alternative russian") == 1


COPY_GAP_JS = """
(word) => {
  const shown = e => e.getBoundingClientRect().height > 0 &&
    getComputedStyle(e).visibility !== 'hidden';
  const row = Array.from(document.querySelectorAll('#translation'))
    .filter(shown).map(e => e.closest('.cue-row'))[0];
  const above = Array.from(document.querySelectorAll(word)).filter(shown)[0];
  return row.getBoundingClientRect().top - above.getBoundingClientRect().bottom;
}
"""


@pytest.mark.parametrize("case", ["Dative", ""], ids=["pills", "nopills"])
@pytest.mark.parametrize("kind", SOURCES)
def test_copied_cue_row_does_not_overlap_the_russian_word(cards, page, kind, case):
    sides, css = cards.render(kind, {**_values(kind, "one"), "Case": case})
    _load(page, sides["English"][1], css)
    word = "#russian" if kind == "immutable" else ".pair-lines"
    assert page.evaluate(COPY_GAP_JS, word) >= -2


def _add(function, kind, html, front=None):
    if function == "add_english_back":
        return meaning_block.add_english_back(
            html, front or SOURCES[kind]["English"][0]
        )
    return getattr(meaning_block, function)(html)


@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_back_templates_put_the_info_block_before_use_examples(kind, name):
    function = "add_english_back" if name == "English" else "add_russian_back"
    out = _add(function, kind, SOURCES[kind][name][1])
    positions = [
        out.index(f'id="{element}"')
        for element in ("additional-info", "use-examples", "watch-out", "examples")
    ]
    assert positions == sorted(positions)
    assert 'id="core-idea"' not in out
    chunk = '{{#Core Idea}}<div class="info-core">{{Core Idea}}</div>{{/Core Idea}}'
    assert out.count(chunk) == 1
    assert (
        out.index('id="additional-info"')
        < out.index(chunk)
        < out.index("{{Additional Info}}")
    )
    assert chunk not in meaning_block.remove_meaning_blocks(out)


NOTE = COMMON["Additional Info"]
INFO_STATES = {
    "both": (True, True),
    "core-only": (True, False),
    "note-only": (False, True),
    "neither": (False, False),
}

INFO_JS = """
() => {
  const block = document.getElementById('additional-info');
  const shown = !!block && block.getBoundingClientRect().height > 0;
  const body = block && block.querySelector('.body');
  const core = block && block.querySelector('.info-core');
  const title = block && block.querySelector('.title');
  const out = {
    shown,
    title: title ? title.innerText.trim() : '',
    cores: document.querySelectorAll('.info-core').length,
    core: core ? core.textContent.trim() : null,
    first: false, note: '', below: null,
  };
  if (!body) return out;
  const copy = body.cloneNode(true);
  copy.querySelectorAll('.info-core').forEach(e => e.remove());
  out.note = copy.textContent.trim();
  if (!core) return out;
  const before = document.createRange();
  before.setStart(body, 0);
  before.setEndBefore(core);
  out.first = core.parentElement === body && !before.toString().trim();
  if (out.note) {
    const after = document.createRange();
    after.setStartAfter(core);
    after.setEnd(body, body.childNodes.length);
    const rects = Array.from(after.getClientRects()).filter(r => r.width > 0);
    out.below = Math.min(...rects.map(r => r.top))
      - core.getBoundingClientRect().bottom;
  }
  return out;
}
"""


def _info_values(kind, state, word="several"):
    with_core, with_note = INFO_STATES[state]
    values = _values(kind, word)
    if not with_core:
        values["Core Idea"] = ""
    if not with_note:
        values["Additional Info"] = ""
    return values


@pytest.mark.parametrize("state", INFO_STATES)
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_info_block_holds_the_core_idea_then_the_note(cards, page, kind, name, state):
    with_core, with_note = INFO_STATES[state]
    sides, css = cards.render(kind, _info_values(kind, state))
    _load(page, sides[name][1], css)
    found = page.evaluate(INFO_JS)
    assert found["shown"] == (with_core or with_note), found
    assert found["title"] == ("\u24d8" if with_core or with_note else ""), found
    assert ("\u24d8" in _text(page)) == (with_core or with_note), found
    assert found["cores"] == int(with_core), found
    assert found["note"] == (NOTE if with_note else ""), found
    if with_core:
        assert found["core"] == SEVERAL["Core Idea"], found
        assert found["first"], found
    if with_core and with_note:
        assert found["below"] >= -0.5, found
    if with_note:
        assert ACUTE in found["note"]


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_core_idea_is_not_shown_at_the_top_after_the_flip(
    cards, page, kind, name, word
):
    values = _values(kind, word)
    sides, css = cards.render(kind, values)
    _load(page, sides[name][1], css)
    assert _visible(page, "#core-idea") == []
    assert _text(page).count(values["Core Idea"].lower()) == 1
    if name != "English":
        assert page.locator("#core-idea").count() == 0
        _load(page, sides[name][0], css)
        assert page.locator("#core-idea, .info-core").count() == 0
    else:
        _load(page, sides[name][0], css)
        assert _visible(page, "#core-idea") == ["core-idea"]
        assert page.locator(".info-core").count() == 0


@pytest.mark.parametrize("night", [False, True], ids=["light", "night"])
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_info_core_takes_the_info_text_style(cards, page, kind, name, night):
    sides, css = cards.render(kind, _values(kind, "several"))
    _load(page, sides[name][1], css, night)
    core = _styles(page, "#additional-info .info-core")[0]
    body = _styles(page, "#additional-info .body")[0]
    for key in ("size", "weight", "colour", "align"):
        assert core[key] == body[key], (key, core, body)
    assert core["weight"] < 600, core


@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_a_back_with_only_the_info_core_keeps_the_core_idea_rules(
    cards, page, kind, name
):
    values = {
        **_values(kind, "several"),
        **NO_MEANING,
        "Core Idea": SEVERAL["Core Idea"],
    }
    sides, css = cards.render(kind, values)
    _load(page, sides[name][1], css)
    assert page.locator(".info-core").count() == 1
    assert page.locator("#use-examples, #watch-out").count() == 0
    assert _visible(page, "#examples") == []
    nearest = page.evaluate(GAP_JS)
    assert nearest, "no cue row or nothing below it"
    assert nearest[0] >= 7.5, nearest


@pytest.mark.parametrize("kind", SOURCES)
def test_template_order_of_english_front(kind):
    out = meaning_block.add_english_front(SOURCES[kind]["English"][0])
    idea = out.index('id="core-idea"')
    for marker in ('id="translation"', 'class="case-pills"', 'id="uses"'):
        assert out.index(marker) < idea, marker


@pytest.mark.parametrize("kind", SOURCES)
def test_english_back_prints_its_own_meaning_block(kind):
    front, back = SOURCES[kind]["English"]
    out = meaning_block.add_english_back(back, front)
    word = 'id="russian"' if kind == "immutable" else 'class="pair-lines"'
    info = out.index('id="additional-info"')
    for marker in ('id="translation"', 'class="case-pills"', 'id="uses"'):
        assert out.count(marker) == 1, marker
        assert out.index(word) < out.index(marker) < info, marker
    assert "{{FrontSide}}" in out
    assert 'id="core-idea"' not in out


@pytest.mark.parametrize("kind", SOURCES)
def test_english_back_takes_the_front_with_or_without_meaning_blocks(kind):
    front, back = SOURCES[kind]["English"]
    marked = meaning_block.add_english_front(front)
    assert meaning_block.add_english_back(
        back, marked
    ) == meaning_block.add_english_back(back, front)


@pytest.mark.parametrize("kind", SOURCES)
def test_fronts_never_refer_to_answer_fields(cards, kind):
    front = meaning_block.add_english_front(SOURCES[kind]["English"][0])
    assert "Use Examples" not in front
    assert "Watch Out" not in front
    assert 'id="use-examples"' not in front
    assert 'id="watch-out"' not in front
    sides, _css = cards.render(kind, _values(kind, "several"))
    for name, (question, _answer) in sides.items():
        assert SEVERAL["Watch Out"] not in question, name
        assert "use-ru" not in question, name


@pytest.mark.parametrize("kind,name", [(k, n) for k, n in CARD_CASES if n != "English"])
def test_russian_front_is_unchanged_with_fields_filled(cards, page, kind, name):
    snapshots = []
    for meaning in (False, True):
        sides, css = cards.render(kind, _values(kind, "several"), meaning)
        _load(page, sides[name][0], css)
        snapshots.append(page.evaluate(SNAPSHOT_JS))
    assert snapshots[1] == snapshots[0]


def _use_views(name):
    front = [(0, "#uses")] if name == "English" else []
    return front + [(1, "#uses"), (1, "#use-examples")]


PILL_COLOURS = {
    False: {"accusative": "rgb(21, 101, 192)", "instrumental": "rgb(154, 103, 0)"},
    True: {"accusative": "rgb(144, 202, 249)", "instrumental": "rgb(255, 183, 77)"},
}


@pytest.mark.parametrize("night", [False, True], ids=["light", "night"])
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_uses_replace_the_pill_row_and_show_their_pills(cards, page, kind, name, night):
    sides, css = cards.render(kind, _values(kind, "several"))
    for side, root in _use_views(name):
        _load(page, sides[name][side], css, night)
        assert _visible(page, ".case-pills") == []
        assert len(_visible(page, f"{root} .use-row")) == len(USES)
        assert len(_visible(page, f"{root} .use-row .case-pill")) == 2
        for slug, colour in PILL_COLOURS[night].items():
            shown = page.eval_on_selector(
                f"{root} .use-row .case-{slug}", "e => getComputedStyle(e).color"
            )
            assert shown == colour, slug


@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_one_use_word_keeps_its_pill_row(cards, page, kind, name):
    sides, css = cards.render(kind, _values(kind, "one"))
    question, answer = sides[name]
    for html in [answer] + ([question] if name == "English" else []):
        _load(page, html, css)
        assert _visible(page, ".case-pills") == ["case-pills"]
        assert _visible(page, ".case-pills .case-pill") == ["case-pill"]
        assert _visible(page, "#translation") == ["translation"]
        assert _visible(page, "#prompt-hint") == ["prompt-hint"]
        assert _visible(page, ".use-row") == []
        assert page.locator("#uses").count() == 0


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_old_examples_are_not_rendered_with_a_core_idea(cards, page, kind, name, word):
    values = _values(kind, word)
    plain, plain_css = cards.render(kind, values, meaning=False)
    _load(page, plain[name][1], plain_css)
    assert OLD_EXAMPLE.lower() in _text(page)
    sides, css = cards.render(kind, values)
    _load(page, sides[name][1], css)
    assert OLD_EXAMPLE not in sides[name][1]
    assert OLD_EXAMPLE.lower() not in _text(page)
    assert page.locator("#examples").count() == 1
    assert _visible(page, "#examples") == []


GATED = {"Uses": "uses", "Use Examples": "use-examples", "Watch Out": "watch-out"}


@pytest.mark.parametrize("empty", GATED)
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_an_empty_field_leaves_no_element_or_label(cards, page, kind, name, empty):
    sides, css = cards.render(kind, {**_values(kind, "several"), empty: ""})
    for side in (0, 1):
        _load(page, sides[name][side], css)
        assert page.locator(f"#{GATED[empty]}").count() == 0
        if empty == "Watch Out":
            assert "watch out" not in _text(page)


@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_nothing_new_without_a_core_idea(cards, page, kind, name):
    sides, css = cards.render(kind, {**_values(kind, "several"), "Core Idea": ""})
    for side in (0, 1):
        _load(page, sides[name][side], css)
        for element_id in ("core-idea", *GATED.values()):
            assert page.locator(f"#{element_id}").count() == 0, element_id
        assert page.locator(".info-core").count() == 0
        assert "watch out" not in _text(page)


@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_watch_out_carries_the_template_label(cards, page, kind, name):
    sides, css = cards.render(kind, _values(kind, "one"))
    _load(page, sides[name][1], css)
    block = page.locator("#watch-out").inner_text().lower()
    assert "watch out" in block
    assert ONE_USE["Watch Out"].lower() in block


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_stress_marks_are_stripped_from_use_russian_only(cards, page, kind, name, word):
    sides, css = cards.render(kind, _values(kind, word))
    answer = sides[name][1]
    assert STRESSED_RU in answer
    _load(page, answer, css)
    russian = page.locator("#use-examples .use-ru").all_text_contents()
    assert russian
    assert all(ACUTE not in line for line in russian), russian
    assert russian[0] == STRESSED_RU.replace(ACUTE, "")
    for line in page.locator("#use-examples .use-en").all_text_contents():
        assert line == STRESSED_EN
    assert ACUTE in page.locator("#additional-info").text_content()
    if word == "several":
        assert ACUTE in page.locator("#watch-out").text_content()


ADDERS = {
    "add_english_front": (("English", 0), ("translation", "prompt-hint")),
    "add_russian_back": (
        ("Russian", 1),
        ("back", "translation", "prompt-hint", "additional-info", "examples"),
    ),
    "add_english_back": (("English", 1), ("back", "additional-info", "examples")),
}

ADD_CASES = [
    (function, kind, name, side)
    for kind, sides in SOURCES.items()
    for function, ((target, side), _ids) in ADDERS.items()
    for name in sides
    if name == target or (target == "Russian" and name == "Variant")
]
ADD_IDS = [f"{f}-{k}-{n}" for f, k, n, _s in ADD_CASES]

TEMPLATE_MARKER = re.compile(r"<template\b[^>]*>\s*</template>")


def _previous_layout(html):
    markers = itertools.cycle(["<!--meaning-->", "<!--/meaning-->"])
    return TEMPLATE_MARKER.sub(lambda _match: next(markers), html)


OLD_CHUNK = "<!--meaning-->old\nstuff {{Core Idea}}<!--/meaning-->"


@pytest.mark.parametrize("function,kind,name,side", ADD_CASES, ids=ADD_IDS)
def test_add_is_marked_idempotent_and_reversible(function, kind, name, side):
    add = functools.partial(_add, function, kind)
    original = SOURCES[kind][name][side]
    once = add(original)
    assert once != original
    if function == "add_english_front":
        assert "<!--" not in once and "-->" not in once
        assert len(TEMPLATE_MARKER.findall(once)) > 0
    else:
        assert once.count("<!--meaning-->") == once.count("<!--/meaning-->") > 0
    assert add(once) == once
    assert meaning_block.remove_meaning_blocks(once) == original
    assert meaning_block.remove_meaning_blocks(original) == original


@pytest.mark.parametrize("function,kind,name,side", ADD_CASES, ids=ADD_IDS)
def test_add_replaces_any_older_chunk(function, kind, name, side):
    add = functools.partial(_add, function, kind)
    original = SOURCES[kind][name][side]
    fresh = add(original)
    assert add(OLD_CHUNK + original) == fresh
    assert add(original + OLD_CHUNK) == fresh
    if function == "add_english_front":
        return
    altered = re.sub(
        r"<!--meaning-->.*?<!--/meaning-->",
        lambda match: match.group(0) + OLD_CHUNK,
        fresh,
        flags=re.S,
    )
    assert altered != fresh
    assert add(altered) == fresh


MISSING_CASES = [
    (function, kind, missing)
    for kind in SOURCES
    for function, (_target, ids) in ADDERS.items()
    for missing in ids
]


@pytest.mark.parametrize("function,kind,missing", MISSING_CASES)
def test_missing_anchor_raises_and_names_it(function, kind, missing):
    (name, side), _ids = ADDERS[function]
    original = SOURCES[kind][name][side]
    assert f'id="{missing}"' in original
    broken = original.replace(f'id="{missing}"', 'id="gone"')
    with pytest.raises(ValueError, match=re.escape(missing)):
        _add(function, kind, broken)


@pytest.mark.parametrize("function", ADDERS)
def test_side_without_a_pill_block_is_reversible(function):
    (name, side), _ids = ADDERS[function]
    original = IMMUTABLE[name][side].replace(case_pill.pill_block(), "")
    front = IMMUTABLE["English"][0].replace(case_pill.pill_block(), "")
    out = _add(function, "immutable", original, front)
    assert meaning_block.remove_meaning_blocks(out) == original


@pytest.mark.parametrize("function,kind,name,side", ADD_CASES, ids=ADD_IDS)
def test_no_side_or_copy_wraps_the_pill_row_in_the_template(function, kind, name, side):
    out = _add(function, kind, SOURCES[kind][name][side])
    assert "{{^Uses}}" not in out


@pytest.mark.parametrize("name", variant_pairs.TEMPLATE_NAMES)
def test_shipped_pair_templates_do_not_wrap_the_pill_row(name):
    for template in SHIPPED_PAIR[name]:
        assert "{{^Uses}}" not in template


@pytest.mark.parametrize("kind,name,side", IDEA_CASES, ids=IDEA_IDS)
def test_uses_without_a_core_idea_keep_the_pills(cards, page, kind, name, side):
    values = {**_values(kind, "several"), "Core Idea": ""}
    assert values["Uses"]
    snapshots = []
    for meaning in (False, True):
        sides, css = cards.render(kind, values, meaning)
        _load(page, sides[name][side], css)
        snapshots.append(page.evaluate(SNAPSHOT_JS))
    assert snapshots[1] == snapshots[0]
    assert _visible(page, ".case-pills") == ["case-pills"]
    assert len(_visible(page, ".case-pills .case-pill")) == 2
    assert _visible(page, "#translation") == ["translation"]
    assert page.locator("#uses").count() == 0


@pytest.mark.parametrize("kind,name,side", IDEA_CASES, ids=IDEA_IDS)
def test_pill_row_stays_in_the_page_where_uses_hide_it(cards, page, kind, name, side):
    sides, css = cards.render(kind, _values(kind, "several"))
    _load(page, sides[name][side], css)
    assert page.locator(".case-pills").count() > 0
    assert _visible(page, ".case-pills") == []


def test_meaning_css_is_one_marked_chunk():
    assert meaning_block.MEANING_CSS.startswith("/* meaning */")
    assert meaning_block.MEANING_CSS.endswith("/* /meaning */")
    assert meaning_block.MEANING_CSS.count("/* meaning */") == 1
    assert ".nightMode" in meaning_block.MEANING_CSS


@pytest.mark.parametrize("css", [BASE_CSS, BASE_CSS + "\n", ""], ids=["b", "nl", "e"])
def test_meaning_css_add_and_remove(css):
    once = meaning_block.add_meaning_css(css)
    assert once == css + "\n\n" + meaning_block.MEANING_CSS
    assert meaning_block.add_meaning_css(once) == once
    assert meaning_block.remove_meaning_css(once) == css
    assert meaning_block.remove_meaning_css(css) == css
    older = css + "\n\n/* meaning */\n.old { color: red; }\n/* /meaning */"
    assert meaning_block.add_meaning_css(older) == once


LINES_JS = """
(selector) => Array.from(document.querySelectorAll(selector))
  .filter(e => e.getClientRects().length)
  .map(e => {
    const range = document.createRange();
    range.selectNodeContents(e);
    const rects = Array.from(range.getClientRects()).filter(r => r.width > 0);
    const root = e.closest('#uses, #use-examples, #watch-out');
    const box = root.getBoundingClientRect();
    const body = document.body.getBoundingClientRect();
    return {
      what: e.getAttribute('class') || e.id,
      align: getComputedStyle(e).textAlign,
      indent: Math.min(...rects.map(r => r.left)) - box.left,
      gapLeft: box.left - body.left,
      gapRight: body.right - box.right,
    };
  })
"""

OVERFLOW_JS = """
() => Array.from(document.body.querySelectorAll('*'))
  .filter(e => !['SCRIPT', 'STYLE'].includes(e.tagName))
  .map(e => [e, e.getBoundingClientRect()])
  .filter(([e, r]) => r.width > 0 &&
    (r.right > window.innerWidth + 0.5 || r.left < -0.5))
  .map(([e, r]) => `${e.tagName}#${e.id}.${e.className}:${r.left}-${r.right}`)
"""


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_nothing_new_is_wider_than_a_phone(cards, page, kind, name, word):
    sides, css = cards.render(kind, _values(kind, word))
    for side in (0, 1):
        _load(page, sides[name][side], css)
        assert page.evaluate(OVERFLOW_JS) == []
        assert page.evaluate("document.documentElement.scrollWidth") <= MOBILE


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_use_blocks_are_left_aligned_and_full_width(cards, page, kind, name, word):
    sides, css = cards.render(kind, _values(kind, word))
    for side, root in _use_views(name):
        if word == "one" and root == "#uses":
            continue
        _load(page, sides[name][side], css)
        selector = (
            f"{root} .use-name, {root} .use-english, {root} .use-ru, {root} .use-en"
        )
        if side == 1:
            selector += ", #watch-out .watch-label"
        lines = page.evaluate(LINES_JS, selector)
        assert lines
        for line in lines:
            assert line["align"] in ("left", "start"), line
            limit = 20 if line["what"] == "watch-label" else 8
            assert -0.5 <= line["indent"] <= limit, line
            assert abs(line["gapLeft"]) <= 1, line
            assert abs(line["gapRight"]) <= 1, line


BORDERS_JS = """
(selector) => Array.from(document.querySelectorAll(selector))
  .filter(e => e.getClientRects().length)
  .map(e => {
    const s = getComputedStyle(e);
    return [s.borderTopWidth, s.borderTopStyle, s.borderTopColor];
  })
"""

INNER_DIVIDERS_JS = """
(root) => Array.from(document.querySelectorAll(root + ' *'))
  .filter(e => e.getClientRects().length && !e.closest('.case-pill'))
  .filter(e => !e.matches('.use-block'))
  .filter(e => {
    const s = getComputedStyle(e);
    return e.tagName === 'HR' ||
      parseFloat(s.borderTopWidth) > 0 || parseFloat(s.borderBottomWidth) > 0;
  })
  .map(e => e.tagName + '.' + e.className)
"""


@pytest.mark.parametrize("night", [False, True], ids=["light", "night"])
@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_a_thin_line_sits_above_each_use(cards, page, kind, name, word, night):
    sides, css = cards.render(kind, _values(kind, word))
    count = len(USES) if word == "several" else 1
    for side, root in _use_views(name):
        if word == "one" and root == "#uses":
            continue
        _load(page, sides[name][side], css, night)
        item = ".use-row" if root == "#uses" else ".use-block"
        borders = page.evaluate(BORDERS_JS, f"{root} {item}")
        assert len(borders) == count
        if root == "#uses":
            first = borders.pop(0)
            assert first[0] == "0px" or first[1] == "none", first
        for width, style, colour in borders:
            assert (width, style) == ("1px", "solid")
            assert colour not in ("transparent", "rgba(0, 0, 0, 0)")
        if root == "#use-examples":
            assert page.evaluate(INNER_DIVIDERS_JS, root) == []


@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_use_english_is_not_displayed_on_a_back(cards, page, kind, name):
    sides, css = cards.render(kind, _values(kind, "several"))
    question, answer = sides[name]
    _load(page, answer, css)
    assert len(_visible(page, "#uses .use-english")) == len(USES)
    hidden = page.locator("#use-examples .use-english")
    assert hidden.count() == len(USES)
    assert [hidden.nth(i).is_visible() for i in range(len(USES))] == [False] * len(USES)
    for selector in ("#use-examples .use-name", "#use-examples .use-ru"):
        assert len(_visible(page, selector)) == len(USES), selector
    if name == "English":
        _load(page, question, css)
        assert len(_visible(page, "#uses .use-english")) == len(USES)


PHONE_CARD_CSS = ".card { margin: 0; padding: 1.5rem; text-align: left; }"
ROW_WIDTH = 342
NAMES_OF_25 = (
    "Movement among many women",
    "Moving downward somewhere",
    "Movement toward something",
    "Amount of something known",
)
WIDER_NAME = "Movement somewhere among many women who wait at home"
PILL_USES = tuple(
    (name, "toward", case)
    for name in (*NAMES_OF_25, WIDER_NAME)
    for case in ("Instrumental", "Prepositional")
)

PILL_LINE_JS = """
(root) => Array.from(document.querySelectorAll(root + ' .use-row'))
  .filter(row => row.getClientRects().length).map(row => {
  const name = row.querySelector('.use-name');
  const range = document.createRange();
  range.selectNodeContents(name);
  const rects = Array.from(range.getClientRects()).filter(r => r.width > 0);
  const pill = row.querySelector('.case-pill').getBoundingClientRect();
  const box = row.getBoundingClientRect();
  return {
    name: name.textContent,
    case: row.querySelector('.case-pill').textContent,
    lines: new Set(rects.map(r => Math.round(r.top))).size,
    top: Math.min(...rects.map(r => r.top)),
    bottom: Math.max(...rects.map(r => r.bottom)),
    middle: (pill.top + pill.bottom) / 2,
    gap: pill.left - Math.max(...rects.map(r => r.right)),
    before: Math.min(...rects.map(r => r.left)) - box.left,
    past: pill.right - box.right,
    width: box.width,
  };
})
"""


@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_pill_shares_the_line_of_a_25_character_name(cards, page, kind, name):
    assert {len(use_name) for use_name in NAMES_OF_25} == {25}
    values = {
        **_values(kind, "several"),
        "Uses": "".join(_use_row(*use) for use in PILL_USES),
        "Use Examples": "".join(
            _use_block(_use_row(*use), STRESSED_RU, STRESSED_EN) for use in PILL_USES
        ),
    }
    sides, css = cards.render(kind, values)
    for side, root in _use_views(name):
        _load(page, sides[name][side], f"{css}\n\n{PHONE_CARD_CSS}")
        rows = page.evaluate(PILL_LINE_JS, root)
        assert len(rows) == len(PILL_USES)
        wrong = [
            row
            for row in rows
            if abs(row["width"] - ROW_WIDTH) > 1
            or not row["top"] <= row["middle"] <= row["bottom"]
            or row["gap"] < -0.5
            or row["before"] < -0.5
            or row["past"] > 0.5
            or (
                row["lines"] < 2
                if row["name"] == WIDER_NAME
                else row["lines"] != 1 or row["gap"] > 16
            )
        ]
        assert wrong == []
        assert page.evaluate(OVERFLOW_JS) == []


WATCH_JS = """
() => {
  const box = document.getElementById('watch-out');
  const label = box.querySelector('.watch-label');
  const walker = document.createTreeWalker(box, NodeFilter.SHOW_TEXT);
  let body = null;
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    if (n.textContent.trim() && !label.contains(n)) { body = n; break; }
  }
  const range = document.createRange();
  range.selectNodeContents(body);
  const first = Array.from(range.getClientRects()).find(r => r.width > 1);
  const mark = label.getBoundingClientRect();
  const s = getComputedStyle(box), l = getComputedStyle(label);
  const t = getComputedStyle(body.parentElement);
  return {
    display: l.display, weight: Number(l.fontWeight), label: l.color,
    bar: [s.borderLeftWidth, s.borderLeftStyle, s.borderLeftColor],
    tint: s.backgroundColor, text: t.color, size: parseFloat(t.fontSize),
    normal: getComputedStyle(document.body).color,
    overlap: Math.min(mark.bottom, first.bottom) - Math.max(mark.top, first.top),
    gap: first.left - mark.right,
  };
}
"""

PURPLE = "rgb(96, 92, 139)"


@pytest.mark.parametrize("night", [False, True], ids=["light", "night"])
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_watch_out_is_a_tinted_box_with_an_inline_label(cards, page, kind, name, night):
    sides, css = cards.render(kind, _values(kind, "one"))
    _load(page, sides[name][1], css, night)
    found = page.evaluate(WATCH_JS)
    assert found["display"] == "inline", found
    assert found["overlap"] > 8 and found["gap"] >= -0.5, found
    assert found["weight"] >= 600, found
    assert found["bar"][:2] == ["4px", "solid"], found
    assert found["text"] == found["normal"], found
    assert abs(found["size"] - 16) <= 1, found
    assert found["tint"] != "rgba(0, 0, 0, 0)", found
    if not night:
        assert found["label"] == PURPLE, found
        assert found["bar"][2] == PURPLE, found
        assert found["tint"] == "rgb(243, 242, 248)", found
    else:
        assert found["tint"] != "rgb(243, 242, 248)", found


GAP_JS = """
() => {
  const row = Array.from(document.querySelectorAll('.cue-row'))
    .find(e => e.querySelector('#prompt-hint') && e.getClientRects().length);
  if (!row) return null;
  const bottom = row.getBoundingClientRect().bottom;
  const tops = [];
  for (const e of document.body.querySelectorAll('*')) {
    if (['SCRIPT', 'STYLE', 'BR'].includes(e.tagName) || row.contains(e)) continue;
    if (!(row.compareDocumentPosition(e) & Node.DOCUMENT_POSITION_FOLLOWING)) continue;
    const box = e.getBoundingClientRect();
    if (!box.width || !box.height) continue;
    const s = getComputedStyle(e);
    if (s.visibility === 'hidden') continue;
    if (['IMG', 'svg', 'BUTTON', 'A', 'HR'].includes(e.tagName) ||
        parseFloat(s.borderTopWidth) > 0 || s.backgroundColor !== 'rgba(0, 0, 0, 0)') {
      tops.push([box.top - bottom, e.tagName + '#' + e.id + '.' + e.className]);
    }
    for (const n of e.childNodes) {
      if (n.nodeType !== Node.TEXT_NODE || !n.textContent.trim()) continue;
      const range = document.createRange();
      range.selectNodeContents(n);
      for (const r of range.getClientRects()) {
        if (r.width > 0) tops.push([r.top - bottom, n.textContent.trim()]);
      }
    }
  }
  return tops.sort((a, b) => a[0] - b[0])[0];
}
"""


@pytest.mark.parametrize("kind,name,side", IDEA_CASES, ids=IDEA_IDS)
def test_clear_space_below_the_cue_row(cards, page, kind, name, side):
    sides, css = cards.render(kind, _values(kind, "one"))
    _load(page, sides[name][side], css)
    nearest = page.evaluate(GAP_JS)
    assert nearest, "no cue row or nothing below it"
    assert nearest[0] >= 7.5, nearest


STYLE_JS = """
(selector) => Array.from(document.querySelectorAll(selector))
  .filter(e => e.getClientRects().length)
  .map(e => {
    const s = getComputedStyle(e);
    return {
      size: parseFloat(s.fontSize), weight: Number(s.fontWeight), colour: s.color,
      align: s.textAlign, normal: getComputedStyle(document.body).color,
    };
  })
"""


def _styles(page, selector):
    found = page.evaluate(STYLE_JS, selector)
    assert found, selector
    return found


def _is_grey(style):
    channels = [float(v) for v in re.findall(r"[\d.]+", style["colour"])][:3]
    return max(channels) - min(channels) <= 30 and style["colour"] != style["normal"]


IDEA_LINE_JS = """
() => {
  const line = document.getElementById('core-idea');
  const sign = line.querySelector(':scope > span.info-sign');
  const text = line.querySelector(':scope > div.info-text');
  const rects = e => {
    const range = document.createRange();
    range.selectNodeContents(e);
    return Array.from(range.getClientRects()).filter(r => r.width > 0);
  };
  const mark = rects(sign)[0], first = rects(text)[0];
  const body = getComputedStyle(document.body);
  return {
    sign: sign.textContent.trim(),
    text: text.textContent.trim(),
    indent: mark.left - document.body.getBoundingClientRect().left
      - parseFloat(body.paddingLeft),
    gap: first.left - mark.right,
    overlap: Math.min(mark.bottom, first.bottom) - Math.max(mark.top, first.top),
  };
}
"""


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("night", [False, True], ids=["light", "night"])
@pytest.mark.parametrize("kind,name,side", TOP_IDEA_CASES, ids=TOP_IDEA_IDS)
def test_core_idea_is_a_small_grey_info_line(
    cards, page, kind, name, side, night, word
):
    values = _values(kind, word)
    sides, css = cards.render(kind, values)
    _load(page, sides[name][side], css, night)
    line = page.evaluate(IDEA_LINE_JS)
    assert line["sign"] == "\u24d8", line
    assert line["text"] == values["Core Idea"], line
    assert abs(line["indent"]) <= 2, line
    assert 0 <= line["gap"] <= 20 and line["overlap"] > 8, line
    for selector in ("#core-idea .info-sign", "#core-idea .info-text"):
        style = _styles(page, selector)[0]
        assert abs(style["size"] - 19.2) <= 0.5, style
        assert _is_grey(style), style
        if not night:
            assert style["colour"] == "rgb(101, 101, 101)", style
    text = _styles(page, "#core-idea .info-text")[0]
    assert text["weight"] < 600, text
    assert text["align"] in ("left", "start"), text


@pytest.mark.parametrize("night", [False, True], ids=["light", "night"])
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_use_text_sizes_weights_and_greys(cards, page, kind, name, night):
    sides, css = cards.render(kind, _values(kind, "several"))
    for side, root in _use_views(name):
        _load(page, sides[name][side], css, night)
        for style in _styles(page, f"{root} .use-name"):
            assert abs(style["size"] - 16) <= 0.5, style
            assert style["weight"] < 600, style
            assert _is_grey(style), style
        for style in _styles(page, f"{root} .use-row .case-pill"):
            assert abs(style["size"] - 12) <= 1.5, style
        if root == "#uses":
            for style in _styles(page, f"{root} .use-english"):
                assert abs(style["size"] - 20) <= 1, style
                assert style["weight"] >= 600, style
                assert style["colour"] == style["normal"], style
        else:
            for style in _styles(page, f"{root} .use-ru"):
                assert abs(style["size"] - 19.2) <= 1, style
                assert style["colour"] == style["normal"], style
            for style in _styles(page, f"{root} .use-en"):
                assert abs(style["size"] - 16) <= 0.5, style
                assert _is_grey(style), style


COLOURS_JS = """
() => {
  const found = [];
  const roots = document.querySelectorAll(
    '#core-idea, #uses, #use-examples, #watch-out');
  for (const root of roots) {
    const id = root.id;
    if (!root.getBoundingClientRect().height) continue;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      const el = n.parentElement;
      if (!n.textContent.trim() || el.closest('.case-pill, script')) continue;
      let opacity = 1;
      for (let e = el; e; e = e.parentElement) {
        opacity *= Number(getComputedStyle(e).opacity);
      }
      const layers = [];
      for (let e = el; e; e = e.parentElement) {
        layers.unshift(getComputedStyle(e).backgroundColor);
      }
      const colour = getComputedStyle(el).color;
      found.push([id, n.textContent.trim(), colour, opacity, layers]);
    }
  }
  return found;
}
"""


def _luminance(rgb):
    channels = []
    for value in rgb:
        c = value / 255
        channels.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _over(layers, background):
    for layer in layers:
        parts = [float(v) for v in re.findall(r"[\d.]+", layer)]
        alpha = parts[3] if len(parts) == 4 else 1.0
        background = [
            alpha * f + (1 - alpha) * b for f, b in zip(parts[:3], background)
        ]
    return background


def _contrast(colour, background, opacity=1.0):
    parts = [float(v) for v in re.findall(r"[\d.]+", colour)]
    alpha = (parts[3] if len(parts) == 4 else 1.0) * opacity
    mixed = [alpha * f + (1 - alpha) * b for f, b in zip(parts[:3], background)]
    high, low = sorted((_luminance(mixed), _luminance(background)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_contrast_measure_rejects_a_faint_grey():
    assert _contrast("rgb(127, 127, 127)", (255, 255, 255)) < 4.5
    assert _contrast("rgb(96, 92, 139)", (44, 44, 44)) < 4.5
    assert _contrast("rgb(0, 0, 0)", (255, 255, 255)) > 20


@pytest.mark.parametrize("night", [False, True], ids=["light", "night"])
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_new_text_has_enough_contrast(cards, page, kind, name, night):
    sides, css = cards.render(kind, _values(kind, "several"))
    background = (44, 44, 44) if night else (255, 255, 255)
    for side in (0, 1):
        _load(page, sides[name][side], css, night)
        found = page.evaluate(COLOURS_JS)
        if side == 1 or name == "English":
            assert found
        for element_id, text, colour, opacity, layers in found:
            ratio = _contrast(colour, _over(layers, background), opacity)
            assert ratio >= 4.5, (element_id, text, colour, ratio)


LIVE_RULES = """
a { color: #605C8B; }
.card { font-family: arial; font-size: 20px; text-align: left; color: black;
  background-color: white; padding: 1.5rem; }
#path { color: #605C8B; }
.title { font-weight: bold; color: #605C8B; }
#deck { border-bottom: 1px solid #555; }
.audio-play { background-color: #605C8B; color: white; }
#part-of-speech { color: #7f7f7f; }
.audio-play-sm { width: 1.6rem; height: 1.6rem; }
#additional-info .title, #additional-info .body { color: #656565; }
.qualifier { color: #7f7f7f; }
#examples .title, #examples .body { color: #656565; }
.pair-label, .pair-heading { color: grey; }
#prompt-hint, #russian-distinction { color: #7f7f7f; }
.card.nightMode { color: #fcfcfc; background-color: #2c2c2c; }
"""

LIVE_CSS = "\n\n".join(
    [
        LIVE_RULES,
        card_audio.AUDIO_BUTTON_CSS,
        examples_field.EXAMPLES_CSS,
        prompt_hint.PROMPT_HINT_CSS,
        case_pill.CASE_PILL_CSS,
        meaning_block.remove_meaning_css(variant_pairs.PAIR_CSS),
    ]
)

CASES = (
    "Nominative",
    "Genitive",
    "Dative",
    "Accusative",
    "Instrumental",
    "Prepositional",
)

EXTRA_HTML = (
    '<div id="part-of-speech">Preposition</div>'
    '<div class="title">Heading</div>'
    '<a href="#">plain link</a>'
    '<span class="qualifier">(motion)</span>'
    '<span class="pair-label">colloquial</span>'
    '<div class="pair-heading">Alternative Russian</div>'
    '<button class="audio-play">&#9654;</button>'
    '<button class="audio-play audio-play-sm">&#9654;</button>'
)


def _night_values(kind, variant):
    values = {
        **_values(kind, "several"),
        "Case": ", ".join(CASES),
        "Translation": "<br>".join(
            f'<span class="case-text case-{case_pill.case_slug(case)}">{case}</span>'
            for case in CASES
        ),
        "Russian Distinction": "motion",
        "Additional Info": 'Note with <a href="#">a link</a>',
        "Examples": 'Example with <a href="#">a link</a>',
    }
    if variant == "plain":
        values.update(NO_MEANING)
    return values


TEXT_TARGETS = {
    "deck path": "#path",
    "link": "a:not(.audio-play):not(.audio-play-sm)",
    "title": "div.title",
    "info title": "#additional-info .title",
    "examples title": "#examples .title",
    "info text": "#additional-info .body",
    "info core": ".info-core",
    "examples": "#examples .body",
    "cue": "#prompt-hint",
    "russian distinction": "#russian-distinction",
    "qualifier": ".qualifier",
    "pair label": ".pair-label",
    "pair heading": ".pair-heading",
    "part of speech": "#part-of-speech",
    "case text": ".case-text",
    "case pill": ".case-pill",
    "core idea sign": "#core-idea .info-sign",
    "core idea text": "#core-idea .info-text",
    "use name": ".use-name",
    "use english": ".use-english",
    "watch label": "#watch-out .watch-label",
    "watch out": "#watch-out",
}
EDGE_TARGETS = {
    "deck divider": ("#deck", "Bottom"),
    "use row line": (".use-row", "Top"),
    "use block line": (".use-block", "Top"),
    "watch bar": ("#watch-out", "Left"),
}
HAIRLINES = ("use row line", "use block line")
BUTTON_TARGETS = {
    "play button": ".audio-play:not(.audio-play-sm)",
    "small play button": ".audio-play-sm",
}

MEASURE_JS = """
([texts, edges, buttons]) => {
  const layers = e => {
    const out = [];
    for (; e; e = e.parentElement) out.unshift(getComputedStyle(e).backgroundColor);
    return out;
  };
  const opacity = e => {
    let out = 1;
    for (; e; e = e.parentElement) out *= Number(getComputedStyle(e).opacity);
    return out;
  };
  const shown = e => e.getClientRects().length > 0 &&
    getComputedStyle(e).visibility !== 'hidden';
  const found = [];
  const add = (name, kind, e, colour, back) => found.push({
    name, kind, colour, opacity: opacity(e), layers: layers(back),
  });
  for (const [name, selector] of Object.entries(texts)) {
    for (const root of document.querySelectorAll(selector)) {
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
      for (let n = walker.nextNode(); n; n = walker.nextNode()) {
        const e = n.parentElement;
        if (!n.textContent.trim() || e.closest('script') || !shown(e)) continue;
        add(name, 'text', e, getComputedStyle(e).color, e);
      }
    }
  }
  for (const [name, [selector, side]] of Object.entries(edges)) {
    for (const e of document.querySelectorAll(selector)) {
      const s = getComputedStyle(e);
      if (!shown(e) || !parseFloat(s[`border${side}Width`])) continue;
      add(name, 'edge', e, s[`border${side}Color`], e.parentElement);
    }
  }
  for (const [name, selector] of Object.entries(buttons)) {
    for (const e of document.querySelectorAll(selector)) {
      if (!shown(e)) continue;
      add(name, 'fill', e, getComputedStyle(e).backgroundColor, e.parentElement);
      const shape = e.querySelector('svg path, svg polygon, svg use, svg');
      const fill = shape && getComputedStyle(shape).fill;
      const icon = fill && fill !== 'none' ? fill : getComputedStyle(e).color;
      add(name, 'icon', e, icon, e);
    }
  }
  return found;
}
"""


@pytest.fixture(scope="module")
def live_cards(tmp_path_factory):
    scratch = Cards(tmp_path_factory.mktemp("live") / "scratch.anki2", LIVE_CSS)
    yield scratch
    scratch.col.close()


def _measure(page, html, css, night):
    _load(page, html + EXTRA_HTML, css, night)
    return page.evaluate(MEASURE_JS, [TEXT_TARGETS, EDGE_TARGETS, BUTTON_TARGETS])


def _rgb(colour, background, opacity=1.0):
    parts = [float(v) for v in re.findall(r"[\d.]+", colour)]
    assert len(parts) in (3, 4), colour
    alpha = (parts[3] if len(parts) == 4 else 1.0) * opacity
    return [alpha * f + (1 - alpha) * b for f, b in zip(parts[:3], background)]


def _chroma(rgb):
    return max(rgb) - min(rgb)


def _hue(rgb):
    return colorsys.rgb_to_hls(*(value / 255 for value in rgb))[0] * 360


def _night_problems(light, night):
    assert [(m["name"], m["kind"]) for m in light] == [
        (m["name"], m["kind"]) for m in night
    ]
    problems = []
    for day, dark in zip(light, night):
        name, kind = dark["name"], dark["kind"]
        day_bg = _over(day["layers"], (255, 255, 255))
        dark_bg = _over(dark["layers"], (44, 44, 44))
        before = _rgb(day["colour"], day_bg, day["opacity"])
        after = _rgb(dark["colour"], dark_bg, dark["opacity"])
        if kind in ("text", "icon"):
            minimum = 4.5 if kind == "text" else 3.0
            ratio = _contrast(dark["colour"], dark_bg, dark["opacity"])
            if ratio < minimum:
                problems.append((name, kind, "contrast", dark["colour"], ratio))
        if kind == "icon":
            continue
        shades = (name, kind, day["colour"], dark["colour"])
        if name in HAIRLINES:
            ratio = _contrast(dark["colour"], dark_bg, dark["opacity"])
            if _luminance(after) <= _luminance(dark_bg) or ratio < 1.2:
                problems.append((*shades, "not visible"))
            if ratio >= 4.5:
                problems.append((*shades, "not dim"))
            if _chroma(after) > 40:
                problems.append((*shades, "grey became coloured"))
            continue
        if _luminance(after) <= _luminance(before):
            problems.append((*shades, "not lighter"))
        if _chroma(before) > 30:
            turn = abs(_hue(after) - _hue(before))
            if _chroma(after) < 20 or min(turn, 360 - turn) > 30:
                problems.append((*shades, "lost its hue"))
        elif _chroma(after) > 40:
            problems.append((*shades, "grey became coloured"))
    return problems


def _night_sides(live_cards, kind, name, variant):
    sides, css = live_cards.render(kind, _night_values(kind, variant))
    return sides[name], css


@pytest.mark.parametrize("variant", ["meaning", "plain"])
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_every_coloured_element_is_lighter_and_readable_at_night(
    live_cards, page, kind, name, variant
):
    sides, css = _night_sides(live_cards, kind, name, variant)
    for side in (0, 1):
        light = _measure(page, sides[side], css, False)
        night = _measure(page, sides[side], css, True)
        assert light
        assert page.evaluate("getComputedStyle(document.body).backgroundColor") == (
            "rgb(44, 44, 44)"
        )
        assert sorted(set(_night_problems(light, night))) == [], side


def test_night_check_sees_every_listed_element(live_cards, page):
    seen = set()
    for kind, name in CARD_CASES:
        for variant in ("meaning", "plain"):
            sides, css = _night_sides(live_cards, kind, name, variant)
            for html in sides:
                seen.update(m["name"] for m in _measure(page, html, css, True))
    wanted = {*TEXT_TARGETS, *EDGE_TARGETS, *BUTTON_TARGETS}
    assert wanted - seen == set()


SEEDS = {
    "faint text": (".use-name { color: #555555 !important; }", "use name", "contrast"),
    "faint icon": (
        ".audio-play { color: #777777 !important; "
        "background-color: #777777 !important; }",
        "play button",
        "contrast",
    ),
    "faint divider": (
        ".use-block { border-top-color: #333333 !important; }",
        "use block line",
        "not visible",
    ),
    "darker deck line": (
        "#deck { border-bottom-color: #444444 !important; }",
        "deck divider",
        "not lighter",
    ),
    "purple turned grey": (
        ".title { color: #dddddd !important; }",
        "title",
        "lost its hue",
    ),
    "faint core idea line": (
        "#core-idea .info-text { color: #555555 !important; }",
        "core idea text",
        "contrast",
    ),
}


@pytest.mark.parametrize("seed", SEEDS)
def test_night_check_reports_a_seeded_failure(live_cards, page, seed):
    rule, element, reason = SEEDS[seed]
    sides, css = _night_sides(live_cards, "immutable", "English", "meaning")
    side = 0 if element.startswith("core idea") else 1
    light = _measure(page, sides[side], css, False)
    night = _measure(page, sides[side], f"{css}\n\n.nightMode {rule}", True)
    problems = _night_problems(light, night)
    assert any(p[0] == element and reason in p for p in problems), problems


@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_light_colours_do_not_change(live_cards, page, kind, name):
    values = _night_values(kind, "plain")
    for side in (0, 1):
        measured = []
        for meaning in (False, True):
            sides, css = live_cards.render(kind, values, meaning)
            measured.append(_measure(page, sides[name][side], css, False))
        assert measured[0]
        assert measured[1] == measured[0], side


@pytest.mark.parametrize("kind", SOURCES)
def test_no_front_holds_an_html_comment(cards, kind):
    for variant in (True, "echo"):
        for template in cards.types[kind, variant]["tmpls"]:
            assert "<!--" not in template["qfmt"], template["name"]
            assert "-->" not in template["qfmt"], template["name"]


@pytest.mark.parametrize("name", variant_pairs.TEMPLATE_NAMES)
def test_shipped_pair_front_holds_no_html_comment(name):
    front = variant_pairs.TEMPLATES[name][0]
    assert "<!--" not in front
    assert "-->" not in front


@pytest.mark.parametrize("kind", SOURCES)
def test_english_front_drops_a_comment_that_was_already_there(kind):
    front = SOURCES[kind]["English"][0]
    assert meaning_block.add_english_front(
        front + "<!-- stray {{FrontSide}} -->"
    ) == meaning_block.add_english_front(front)


@pytest.mark.parametrize("kind", ["immutable", "live-pair"])
def test_russian_front_only_loses_its_comments(cards, kind):
    original = SOURCES[kind]["Russian"][0]
    assert any("{{FrontSide}}" in c for c in COMMENT.findall(original))
    for template in cards.types[kind, True]["tmpls"]:
        if template["name"] != "English":
            source = SOURCES[kind][template["name"]][0]
            assert template["qfmt"] == _without_comments(source), template["name"]


def _sides_of(note_type):
    return {t["name"]: (t["qfmt"], t["afmt"]) for t in note_type["tmpls"]}


@pytest.mark.parametrize("kind", SOURCES)
def test_layout_upgrades_the_comment_marked_layout(cards, kind):
    current = cards.types[kind, True]
    previous = copy.deepcopy(current)
    for template in previous["tmpls"]:
        original_front = SOURCES[kind][template["name"]][0]
        if template["name"] == "English":
            template["qfmt"] = _previous_layout(template["qfmt"])
            assert "<!--meaning-->" in template["qfmt"]
        else:
            template["qfmt"] = original_front
        template["afmt"] = _previous_layout(template["afmt"])
    immutable_words.add_meaning_layout(cards.col, previous)
    assert _sides_of(previous) == _sides_of(current)
    assert previous["css"] == current["css"]
    immutable_words.add_meaning_layout(cards.col, previous)
    assert _sides_of(previous) == _sides_of(current)
    assert previous["css"] == current["css"]


@pytest.mark.parametrize("function,kind,name,side", ADD_CASES, ids=ADD_IDS)
def test_add_gives_the_same_result_on_the_comment_marked_layout(
    function, kind, name, side
):
    add = functools.partial(_add, function, kind)
    original = SOURCES[kind][name][side]
    fresh = add(original)
    previous = _previous_layout(fresh)
    assert "<!--meaning-->" in previous
    assert add(previous) == fresh
    assert meaning_block.remove_meaning_blocks(previous) == original


def _comment_fragments():
    templates = [*SOURCES.values(), SHIPPED_PAIR]
    lines = (
        " ".join(line.split()).lower()
        for sides in templates
        for pair in sides.values()
        for html in pair
        for comment in COMMENT.findall(html)
        for line in comment[4:-3].splitlines()
    )
    return {line for line in lines if len(line) >= 25 and "{{" not in line}


def _leaks(page):
    text = " ".join(_text(page).split())
    wanted = {"probehead", "probetail", "<!--", "-->", *_comment_fragments()}
    return sorted(fragment for fragment in wanted if fragment in text)


def _echoed(cards, kind, name, word):
    sides, css = cards.render(kind, _values(kind, word), "echo")
    question, answer = sides[name]
    assert "{{FrontSide}}" not in question + answer
    assert answer.count(FRONT_SLOT) >= 2
    return question, answer, css


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_front_echoed_inside_back_comments_shows_nothing_extra(
    cards, page, kind, name, word
):
    assert _comment_fragments()
    question, answer, css = _echoed(cards, kind, name, word)
    page.goto("about:blank")
    _load(page, question, css)
    _load(page, answer.replace(FRONT_SLOT, question), css)
    assert _leaks(page) == []
    assert _order(page) == _back_order(kind, name, word)
    shown = int(word == "one")
    for selector in ("#translation", "#prompt-hint", ".case-pills"):
        assert len(_visible(page, selector)) == shown, selector
    assert len(_visible(page, "#uses")) == 1 - shown
    assert _visible(page, "#core-idea") == []
    assert len(_visible(page, ".audio-play")) == _expected_buttons(kind, name, 1)


@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_echo_check_detects_the_comment_marked_front(cards, page, kind, name):
    question, answer, css = _echoed(cards, kind, name, "one")
    if name == "English":
        previous = _previous_layout(question)
    else:
        previous = "<!-- old -->" + question
    assert "<!--" in previous
    _load(page, answer.replace(FRONT_SLOT, previous), css)
    assert "probetail" in _leaks(page)
