"""The meaning text of an immutable word on its card sides and in its CSS.

Everything inserted is marked, so it can be removed exactly. Pure text.
"""

import re

from anki_tools.case_pill import PILL_WRAPPER_CLASS
from anki_tools.examples_field import EXAMPLES_ID
from anki_tools.prompt_hint import CUE_ROW_OPEN, PROMPT_HINT_ID, TRANSLATION_ANCHOR
from anki_tools.stressed_field import PLAIN_WORDS_SCRIPT

_OPEN = "<!--meaning-->"
_CLOSE = "<!--/meaning-->"
_CHUNK = re.compile(f"{_OPEN}.*?{_CLOSE}", re.S)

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


def _mark(markup: str) -> str:
    return f"{_OPEN}{markup}{_CLOSE}"


def _element(field: str, markup: str) -> str:
    return _mark(_when("Core Idea", _when(field, markup)))


_CORE_IDEA = _mark(_when("Core Idea", '<div id="core-idea">{{Core Idea}}</div>'))
_INFO_CORE = _mark(_when("Core Idea", '<div class="info-core">{{Core Idea}}</div>'))
_USES = _element("Uses", '<div id="uses">{{Uses}}</div>')
_USE_EXAMPLES = _element(
    "Use Examples",
    '<div id="use-examples">{{Use Examples}}</div>' + _PLAIN_EXAMPLES_SCRIPT,
)
_WATCH_OUT = _element(
    "Watch Out",
    '<div id="watch-out"><span class="watch-label">Watch out</span>{{Watch Out}}</div>',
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


def _hide_pills_with_uses(html: str) -> str:
    pills = _PILL_BLOCK.search(html)
    if pills is None:
        return html
    html = _insert(html, pills.end(), _mark("{{/Uses}}"))
    return _insert(html, pills.start(), _mark("{{^Uses}}"))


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
    """The English question side: core idea above the gloss, uses below it."""
    html = remove_meaning_blocks(template_html)
    _require(html, TRANSLATION_ANCHOR, PROMPT_HINT_ID)
    pills = _PILL_BLOCK.search(html)
    if pills:
        after_gloss = pills.end()
    else:
        hint = html.index(f'id="{PROMPT_HINT_ID}"')
        after_gloss = html.index("</div>", hint) + len("</div>")
    html = _hide_pills_with_uses(_insert(html, after_gloss, _USES))
    return _insert(html, _cue_row_start(html), _CORE_IDEA)


def add_english_back(template_html: str) -> str:
    """The answer side of the English-first card."""
    html = remove_meaning_blocks(template_html)
    _require(html, _BACK_ID, _INFO_ID, EXAMPLES_ID)
    return _add_details(html)


def add_russian_back(template_html: str) -> str:
    """The answer side of a Russian-first card."""
    html = remove_meaning_blocks(template_html)
    _require(html, _BACK_ID, TRANSLATION_ANCHOR, PROMPT_HINT_ID, _INFO_ID, EXAMPLES_ID)
    return _hide_pills_with_uses(_add_details(html))


def remove_meaning_blocks(template_html: str) -> str:
    return _CHUNK.sub("", template_html)


MEANING_CSS = """/* meaning */
#core-idea, #uses, #use-examples, #watch-out {
  box-sizing: border-box;
  width: 100%;
  overflow-wrap: break-word;
}

#core-idea {
  text-align: center;
  font-size: 1.35rem;
  font-weight: bold;
  line-height: 1.3;
  margin: .5rem 0 .6rem;
}

#uses, #use-examples, #watch-out {
  text-align: left;
}

#use-examples {
  margin-top: .5rem;
}

#uses .use-row, .use-block {
  border-top: 1px solid #ddd;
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

:root:has(#back) #uses, :root:has(#back) #core-idea {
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

.nightMode #part-of-speech, .nightMode #prompt-hint,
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
