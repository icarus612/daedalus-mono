"""Contract tests for anki_tools.meaning_block, written from the contracts alone."""

import re

import pytest
from anki.collection import Collection
from anki.utils import to_json_bytes

from anki_tools import (
    card_audio,
    case_pill,
    examples_field,
    meaning_block,
    prompt_hint,
    variant_pairs,
)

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


IMMUTABLE = _immutable_sides()
PAIR = {
    name: tuple(map(meaning_block.remove_meaning_blocks, variant_pairs.TEMPLATES[name]))
    for name in variant_pairs.TEMPLATE_NAMES
}
SOURCES = {"immutable": IMMUTABLE, "pair": PAIR}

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
}


def _with_meaning(sides):
    out = {}
    for name, (qfmt, afmt) in sides.items():
        if name == "English":
            out[name] = (
                meaning_block.add_english_front(qfmt),
                meaning_block.add_english_back(afmt),
            )
        else:
            out[name] = (qfmt, meaning_block.add_russian_back(afmt))
    return out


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
    "Audio": "[sound:a.mp3]",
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
                "Variant Audio": "[sound:b.mp3]",
            }
        )
    return values


class Cards:
    def __init__(self, path):
        self.col = Collection(str(path))
        self.types = {}
        for kind, sides in SOURCES.items():
            self.types[kind, False] = self._register(kind, "plain", sides, BASE_CSS)
            self.types[kind, True] = self._register(
                kind,
                "meaning",
                _with_meaning(sides),
                meaning_block.add_meaning_css(BASE_CSS),
            )

    def _register(self, kind, label, sides, css):
        models = self.col.models
        note_type = models.new(f"{kind} {label}")
        for name in FIELDS[kind]:
            note_type["flds"].append(models.new_field(name))
        for name, (qfmt, afmt) in sides.items():
            template = models.new_template(name)
            template["qfmt"], template["afmt"] = qfmt, afmt
            note_type["tmpls"].append(template)
        note_type["css"] = css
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


def _load(page, html, css, night=False):
    body_class = "card nightMode" if night else "card"
    page.set_content(
        "<!doctype html><html><head>"
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<style>{css}</style></head><body class="{body_class}">{html}</body></html>'
    )
    page.wait_for_timeout(100)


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
  .filter(e => e.getBoundingClientRect().height > 0)
  .map(e => e.id || e.getAttribute('class').split(' ')[0])
"""

LANDMARKS = (
    "#core-idea, #translation, .case-pills, #uses, .pair-lines, "
    "#use-examples, #watch-out, #additional-info, #examples"
)


def _visible(page, selector=LANDMARKS):
    return page.evaluate(VISIBLE_JS, selector)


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
    middle = "uses" if word == "several" else "case-pills"
    assert _visible(page) == ["core-idea", "translation", middle]


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize(
    "kind,name", [("immutable", "Russian"), ("pair", "Russian"), ("pair", "Variant")]
)
def test_russian_back_order(cards, page, kind, name, word):
    sides, css = cards.render(kind, _values(kind, word))
    _load(page, sides[name][1], css)
    expected = ["core-idea", "translation"]
    if word == "one":
        expected.append("case-pills")
    if kind == "pair":
        expected.append("pair-lines")
    expected += ["use-examples", "watch-out", "additional-info"]
    assert _visible(page) == expected


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("kind", SOURCES)
def test_english_back_order(cards, page, kind, word):
    sides, css = cards.render(kind, _values(kind, word))
    _load(page, sides["English"][1], css)
    expected = ["core-idea", "translation"]
    if word == "one":
        expected.append("case-pills")
    if kind == "pair":
        expected.append("pair-lines")
    expected += ["use-examples", "watch-out", "additional-info"]
    assert _visible(page) == expected


@pytest.mark.parametrize("kind", SOURCES)
def test_template_order_of_english_front(kind):
    out = meaning_block.add_english_front(SOURCES[kind]["English"][0])
    positions = [
        out.index(marker)
        for marker in (
            'id="core-idea"',
            'id="translation"',
            'class="case-pills"',
            'id="uses"',
        )
    ]
    assert positions == sorted(positions)


@pytest.mark.parametrize("kind", SOURCES)
def test_english_back_adds_no_core_idea_or_uses_element(kind):
    out = meaning_block.add_english_back(SOURCES[kind]["English"][1])
    assert 'id="use-examples"' in out
    assert 'id="watch-out"' in out
    assert 'id="core-idea"' not in out
    assert 'id="uses"' not in out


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


@pytest.mark.parametrize(
    "kind,name", [("immutable", "Russian"), ("pair", "Russian"), ("pair", "Variant")]
)
def test_russian_front_is_unchanged_with_fields_filled(cards, page, kind, name):
    snapshots = []
    for meaning in (False, True):
        sides, css = cards.render(kind, _values(kind, "several"), meaning)
        _load(page, sides[name][0], css)
        snapshots.append(page.evaluate(SNAPSHOT_JS))
    assert snapshots[1] == snapshots[0]


@pytest.mark.parametrize("kind", SOURCES)
def test_uses_appear_once_after_the_flip(cards, page, kind):
    sides, css = cards.render(kind, _values(kind, "several"))
    question, answer = sides["English"]
    _load(page, question, css)
    assert _visible(page, "#uses") == ["uses"]
    _load(page, answer, css)
    assert page.locator("#uses").count() == 1
    assert _visible(page, "#uses") == []
    text = _text(page)
    for use_name, _english, _case in USES:
        assert text.count(use_name.lower()) == 1, use_name


PILL_COLOURS = {
    False: {"accusative": "rgb(21, 101, 192)", "instrumental": "rgb(154, 103, 0)"},
    True: {"accusative": "rgb(144, 202, 249)", "instrumental": "rgb(255, 183, 77)"},
}


@pytest.mark.parametrize("night", [False, True], ids=["light", "night"])
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_uses_replace_the_pill_row_and_show_their_pills(cards, page, kind, name, night):
    sides, css = cards.render(kind, _values(kind, "several"))
    question, answer = sides[name]
    loaded = [(answer, "#use-examples")]
    if name == "English":
        loaded.append((question, "#uses"))
    for html, root in loaded:
        _load(page, html, css, night)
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

OLD_CHUNK = "<!--meaning-->old\nstuff {{Core Idea}}<!--/meaning-->"


@pytest.mark.parametrize("function,kind,name,side", ADD_CASES, ids=ADD_IDS)
def test_add_is_marked_idempotent_and_reversible(function, kind, name, side):
    add = getattr(meaning_block, function)
    original = SOURCES[kind][name][side]
    once = add(original)
    assert once != original
    assert once.count("<!--meaning-->") == once.count("<!--/meaning-->") > 0
    assert add(once) == once
    assert meaning_block.remove_meaning_blocks(once) == original
    assert meaning_block.remove_meaning_blocks(original) == original


@pytest.mark.parametrize("function,kind,name,side", ADD_CASES, ids=ADD_IDS)
def test_add_replaces_any_older_chunk(function, kind, name, side):
    add = getattr(meaning_block, function)
    original = SOURCES[kind][name][side]
    fresh = add(original)
    assert add(OLD_CHUNK + original) == fresh
    assert add(original + OLD_CHUNK) == fresh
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
        getattr(meaning_block, function)(broken)


@pytest.mark.parametrize("function", ADDERS)
def test_side_without_a_pill_block_wraps_nothing(function):
    (name, side), _ids = ADDERS[function]
    original = IMMUTABLE[name][side].replace(case_pill.pill_block(), "")
    out = getattr(meaning_block, function)(original)
    assert "{{^Uses}}" not in out
    assert meaning_block.remove_meaning_blocks(out) == original


@pytest.mark.parametrize("function", ["add_english_front", "add_russian_back"])
def test_pill_block_is_wrapped_unless_uses(function):
    (name, side), _ids = ADDERS[function]
    out = getattr(meaning_block, function)(IMMUTABLE[name][side])
    pills = out.index(case_pill.pill_block())
    before = out[:pills]
    after = out[pills + len(case_pill.pill_block()) :]
    assert before.endswith("<!--meaning-->{{^Uses}}<!--/meaning-->")
    assert after.startswith("<!--meaning-->{{/Uses}}<!--/meaning-->")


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


def _use_sides(name):
    return (0, 1) if name == "English" else (1,)


def _root(side, name):
    return "#uses" if name == "English" and side == 0 else "#use-examples"


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_use_blocks_are_left_aligned_and_full_width(cards, page, kind, name, word):
    sides, css = cards.render(kind, _values(kind, word))
    for side in _use_sides(name):
        if word == "one" and side == 0 and name == "English":
            continue
        _load(page, sides[name][side], css)
        root = _root(side, name)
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
    for side in _use_sides(name):
        if word == "one" and side == 0 and name == "English":
            continue
        _load(page, sides[name][side], css, night)
        root = _root(side, name)
        item = ".use-row" if root == "#uses" else ".use-block"
        borders = page.evaluate(BORDERS_JS, f"{root} {item}")
        assert len(borders) == count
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
(root) => Array.from(document.querySelectorAll(root + ' .use-row')).map(row => {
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
    for side in _use_sides(name):
        _load(page, sides[name][side], f"{css}\n\n{PHONE_CARD_CSS}")
        rows = page.evaluate(PILL_LINE_JS, _root(side, name))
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


@pytest.mark.parametrize("word", WORDS)
@pytest.mark.parametrize("kind,name,side", IDEA_CASES, ids=IDEA_IDS)
def test_clear_space_below_the_cue_row(cards, page, kind, name, side, word):
    sides, css = cards.render(kind, _values(kind, word))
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


@pytest.mark.parametrize("night", [False, True], ids=["light", "night"])
@pytest.mark.parametrize("kind,name,side", IDEA_CASES, ids=IDEA_IDS)
def test_core_idea_is_bold_centred_plain_and_large(
    cards, page, kind, name, side, night
):
    sides, css = cards.render(kind, _values(kind, "several"))
    _load(page, sides[name][side], css, night)
    idea = _styles(page, "#core-idea")[0]
    translation = _styles(page, "#translation")[0]
    assert idea["weight"] >= 600, idea
    assert idea["colour"] == idea["normal"], idea
    assert abs(idea["size"] - 21.6) <= 0.5, idea
    assert idea["size"] > translation["size"], (idea, translation)
    centre = page.evaluate(
        "() => { const r = document.createRange();"
        " r.selectNodeContents(document.getElementById('core-idea'));"
        " const b = r.getBoundingClientRect(); return (b.left + b.right) / 2; }"
    )
    assert abs(centre - MOBILE / 2) <= 8


@pytest.mark.parametrize("night", [False, True], ids=["light", "night"])
@pytest.mark.parametrize("kind,name", CARD_CASES, ids=CARD_IDS)
def test_use_text_sizes_weights_and_greys(cards, page, kind, name, night):
    sides, css = cards.render(kind, _values(kind, "several"))
    for side in _use_sides(name):
        _load(page, sides[name][side], css, night)
        root = _root(side, name)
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
  for (const id of ['core-idea', 'uses', 'use-examples', 'watch-out']) {
    const root = document.getElementById(id);
    if (!root || !root.getBoundingClientRect().height) continue;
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
