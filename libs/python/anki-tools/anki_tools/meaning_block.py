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
    info = html.index(f'<div id="{_INFO_ID}"')
    return _insert(html, info, _USE_EXAMPLES + _WATCH_OUT)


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
    html = _hide_pills_with_uses(_add_details(html))
    return _insert(html, _cue_row_start(html), _CORE_IDEA)


def remove_meaning_blocks(template_html: str) -> str:
    return _CHUNK.sub("", template_html)


MEANING_CSS = """/* meaning */
#core-idea, #uses, #use-examples, #watch-out {
  box-sizing: border-box;
  max-width: 100%;
  text-align: center;
  overflow-wrap: break-word;
}

#core-idea {
  font-size: 1.2rem;
  color: #605C8B;
  padding: .3rem 0;
}

#uses, #use-examples, #watch-out {
  font-size: 1.1rem;
  padding: 5px 0;
}

.use-row {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: center;
  gap: .4rem;
  margin: .3rem 0;
}

.use-row .case-pill {
  display: inline-block;
}

.use-name {
  color: #605C8B;
  font-weight: bold;
}

.use-english, .use-en, .watch-label {
  color: #656565;
}

.use-block {
  margin: .7rem 0;
}

.watch-label {
  display: block;
  font-weight: bold;
}

:root:has(#back) #uses {
  display: none;
}

:root:has(#core-idea) #examples:empty {
  display: none;
}

.nightMode #core-idea, .nightMode .use-name {
  color: #b7b3e0;
}

.nightMode .use-english, .nightMode .use-en, .nightMode .watch-label {
  color: #b0b0b0;
}
/* /meaning */"""

_CSS_CHUNK = re.compile(r"(?:\n\n)?/\* meaning \*/.*?/\* /meaning \*/", re.S)


def add_meaning_css(css: str) -> str:
    return remove_meaning_css(css) + "\n\n" + MEANING_CSS


def remove_meaning_css(css: str) -> str:
    return _CSS_CHUNK.sub("", css)
