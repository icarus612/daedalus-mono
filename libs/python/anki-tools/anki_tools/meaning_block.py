"""The meaning text of an immutable word on its card sides and in its CSS.

Everything inserted is marked, so it can be removed exactly. Pure text.
"""

import re

from anki_tools.case_pill import PILL_WRAPPER_CLASS
from anki_tools.examples_field import EXAMPLES_ID
from anki_tools.prompt_hint import CUE_ROW_OPEN, PROMPT_HINT_ID, TRANSLATION_ANCHOR
from anki_tools.stressed_field import PLAIN_WORDS_SCRIPT

_BACK_MARKERS = ("<!--meaning-->", "<!--/meaning-->")
# A front holds no HTML comment: a `{{FrontSide}}` inside a back's comment would
# end that comment at the first `-->`.
_FRONT_MARKERS = (
    "<template data-meaning></template>",
    "<template data-meaning-end></template>",
)
_CHUNK = re.compile(
    "|".join(f"{start}.*?{end}" for start, end in (_BACK_MARKERS, _FRONT_MARKERS)),
    re.S,
)
_COMMENT = re.compile(r"<!--.*?-->", re.S)

_PILL_BLOCK = re.compile(
    rf'\{{\{{#Case\}}\}}<div class="{PILL_WRAPPER_CLASS}".*?</div>\{{\{{/Case\}}\}}',
    re.S,
)
_EXAMPLES_DIV = re.compile(rf'(<div id="{EXAMPLES_ID}">)(.*?)(</div>)', re.S)

_BACK_ID = "back"
_INFO_ID = "additional-info"

_WORDS_SELECTOR = """'#russian, [id^="form-"][id$="-word"], .detail-value'"""
assert _WORDS_SELECTOR in PLAIN_WORDS_SCRIPT
_PLAIN_EXAMPLES_SCRIPT = PLAIN_WORDS_SCRIPT.replace(
    _WORDS_SELECTOR, "'#use-examples .use-ru'"
)


def _when(field: str, markup: str) -> str:
    return f"{{{{#{field}}}}}{markup}{{{{/{field}}}}}"


def _mark(markup: str, markers: tuple[str, str] = _BACK_MARKERS) -> str:
    start, end = markers
    return f"{start}{markup}{end}"


def _element(field: str, markup: str) -> str:
    return _when("Core Idea", _when(field, markup))


_CORE_IDEA = _when(
    "Core Idea",
    '<div id="core-idea"><span class="info-sign">&#9432;</span>'
    '<div class="info-text">{{Core Idea}}</div></div>',
)
_INFO_CORE = _mark(_when("Core Idea", '<div class="info-core">{{Core Idea}}</div>'))
_USES_LIST = '<div id="uses">{{Uses}}</div>'
_USES = _element("Uses", _USES_LIST)
_USE_EXAMPLES = _mark(
    _element(
        "Use Examples",
        '<div id="use-examples">{{Use Examples}}</div>' + _PLAIN_EXAMPLES_SCRIPT,
    )
)
_WATCH_OUT = _mark(
    _element(
        "Watch Out",
        '<div id="watch-out"><span class="watch-label">Watch out</span>'
        "{{Watch Out}}</div>",
    )
)


def _insert(html: str, position: int, chunk: str) -> str:
    return html[:position] + chunk + html[position:]


def _require(html: str, *element_ids: str) -> None:
    for element_id in element_ids:
        if f'id="{element_id}"' not in html:
            raise ValueError(f'template side has no id="{element_id}"')


def _cue_row_start(html: str) -> int:
    anchor = html.index(f'id="{TRANSLATION_ANCHOR}"')
    return html.rindex(CUE_ROW_OPEN, 0, anchor)


def _cue_row_end(html: str) -> int:
    hint = html.index(f'id="{PROMPT_HINT_ID}"')
    return html.index("</div>", hint) + len("</div>")


def _after_gloss(html: str) -> int:
    pills = _PILL_BLOCK.search(html)
    return pills.end() if pills else _cue_row_end(html)


def _meaning_copy(front_html: str) -> str:
    """The front's gloss row and pills, with the uses list, for an answer side."""
    cue_row = front_html[_cue_row_start(front_html) : _cue_row_end(front_html)]
    pills = _PILL_BLOCK.search(front_html)
    pill_row = pills.group(0) if pills else ""
    return _mark(_when("Core Idea", cue_row + pill_row + _when("Uses", _USES_LIST)))


def _add_details(html: str) -> str:
    html = _EXAMPLES_DIV.sub(
        lambda match: (
            match.group(1)
            + _mark("{{^Core Idea}}")
            + match.group(2)
            + _mark("{{/Core Idea}}")
            + match.group(3)
        ),
        html,
        count=1,
    )
    info = html.index(">", html.index(f'<div id="{_INFO_ID}"')) + 1
    html = _insert(html, info, _INFO_CORE)
    examples = html.index(f'<div id="{EXAMPLES_ID}"')
    return _insert(html, examples, _USE_EXAMPLES + _WATCH_OUT)


def add_english_front(template_html: str) -> str:
    """The English question side: gloss or uses, then the core idea."""
    html = clean_front(template_html)
    _require(html, TRANSLATION_ANCHOR, PROMPT_HINT_ID)
    chunks = _mark(_USES, _FRONT_MARKERS) + _mark(_CORE_IDEA, _FRONT_MARKERS)
    return _insert(html, _after_gloss(html), chunks)


def add_english_back(template_html: str, front_html: str) -> str:
    """The answer side of the English-first card.

    The meaning block is repeated from `front_html` below the Russian word; the
    CSS hides the copy that `{{FrontSide}}` brings in above it.
    """
    html = remove_meaning_blocks(template_html)
    _require(html, _BACK_ID, _INFO_ID, EXAMPLES_ID)
    front = remove_meaning_blocks(front_html)
    _require(front, TRANSLATION_ANCHOR, PROMPT_HINT_ID)
    html = _add_details(html)
    info = html.index(f'<div id="{_INFO_ID}"')
    return _insert(html, info, _meaning_copy(front))


def add_russian_back(template_html: str) -> str:
    """The answer side of a Russian-first card."""
    html = remove_meaning_blocks(template_html)
    _require(html, _BACK_ID, TRANSLATION_ANCHOR, PROMPT_HINT_ID, _INFO_ID, EXAMPLES_ID)
    html = _add_details(html)
    return _insert(html, _after_gloss(html), _mark(_USES))


def remove_meaning_blocks(template_html: str) -> str:
    return _CHUNK.sub("", template_html)


def clean_front(template_html: str) -> str:
    """A question side without meaning chunks or HTML comments."""
    return _COMMENT.sub("", remove_meaning_blocks(template_html))


MEANING_CSS = """/* meaning */
#core-idea, #uses, #use-examples, #watch-out {
  box-sizing: border-box;
  width: 100%;
  text-align: left;
  overflow-wrap: break-word;
}

#core-idea {
  display: flex;
  align-items: flex-start;
  padding: 5px 0;
  margin-top: .5rem;
  font-size: 1.2rem;
  color: #656565;
  hyphens: auto;
}

#core-idea .info-sign {
  margin-right: 5px;
  font-weight: bold;
}

#core-idea .info-text {
  min-width: 0;
  padding-top: 2px;
}

#use-examples {
  margin-top: .5rem;
}

#uses .use-row + .use-row, .use-block {
  border-top: 1px solid #ddd;
}

#uses .use-row, .use-block {
  padding: .5rem 0;
}

.use-row {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  column-gap: .25rem;
}

.use-row .case-pill {
  display: inline-block;
  margin: 0;
  font-size: .75rem;
}

.use-name {
  color: #656565;
  font-size: 1rem;
}

.use-row:has(.case-pill) .use-name {
  max-width: calc(100% - 6.5rem);
}

.use-english {
  order: 1;
  flex-basis: 100%;
  font-size: 1.25rem;
  font-weight: bold;
}

#use-examples .use-english {
  display: none;
}

.use-ru {
  font-size: 1.2rem;
  margin-top: .25rem;
}

.use-en {
  color: #656565;
  font-size: 1rem;
}

#watch-out {
  margin-top: .5rem;
  padding: .6rem .7rem;
  background: #f3f2f8;
  border-left: 4px solid #605C8B;
  font-size: 1rem;
}

.watch-label {
  color: #605C8B;
  font-weight: bold;
  margin-right: .3em;
}

:root:has(#core-idea, .info-core) .cue-row:has(#prompt-hint) {
  margin-bottom: .5rem;
}

:is(#front, #back):has(#uses) :is(.cue-row:has(#translation), .case-pills) {
  display: none;
}

:root:has(#front #core-idea) #back .cue-row:has(#translation) {
  margin-top: .25rem;
}

:root:has(#back) #front:has(#core-idea)
  :is(.cue-row:has(#translation), .case-pills, #uses, #core-idea) {
  display: none;
}

:root:has(#core-idea, .info-core) #examples:empty {
  display: none;
}

.nightMode a, .nightMode #path, .nightMode .title {
  color: #b7b3e0;
}

.nightMode #deck {
  border-bottom-color: #8a8a8a;
}

.nightMode #uses .use-row, .nightMode .use-block {
  border-top-color: #6e6e6e;
}

.nightMode #core-idea, .nightMode #part-of-speech, .nightMode #prompt-hint,
.nightMode #russian-distinction, .nightMode .qualifier,
.nightMode #additional-info .title, .nightMode #additional-info .body,
.nightMode #examples .title, .nightMode #examples .body,
.nightMode .pair-label, .nightMode .pair-heading,
.nightMode .use-name, .nightMode .use-en {
  color: #b0b0b0;
}

.nightMode .audio-play {
  background-color: #8682b8;
  color: white;
}

.nightMode #watch-out {
  background: #35333f;
  border-left-color: #b7b3e0;
}

.nightMode .watch-label {
  color: #b7b3e0;
}
/* /meaning */"""

_CSS_CHUNK = re.compile(r"(?:\n\n)?/\* meaning \*/.*?/\* /meaning \*/", re.S)


def add_meaning_css(css: str) -> str:
    return remove_meaning_css(css) + "\n\n" + MEANING_CSS


def remove_meaning_css(css: str) -> str:
    return _CSS_CHUNK.sub("", css)
