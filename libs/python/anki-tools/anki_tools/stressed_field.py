"""Headword fields hold the plain word, which is what the card templates
display; each has a `... Stressed` partner holding the stressed form. Form
fields (plural, conjugation, pronoun forms, ...) hold only the stressed form,
so the cards drop its marks when they render.

Pure text -- no Anki imports.
"""

from anki_tools.audio_naming import strip_stress

RUSSIAN_STRESSED = "Russian Stressed"

STRESSED_FIELDS: dict[str, str] = {
    "Russian": RUSSIAN_STRESSED,
    "Russian (m)": RUSSIAN_STRESSED,
    "Adverb": RUSSIAN_STRESSED,
    "Imperfective": "Imperfective Stressed",
    "Perfective": "Perfective Stressed",
    "Variant": "Variant Stressed",
}


def headword_pair(displayed: str) -> tuple[str, str]:
    """`(plain, stressed)` for a headword `displayed` with its stress marks."""
    return strip_stress(displayed), displayed


def shown(field: str) -> str:
    """The template markup that displays headword `field`: the plain word."""
    assert field in STRESSED_FIELDS, field
    return f"{{{{{field}}}}}"


def show_stressed(template_html: str, field: str) -> str:
    """Every bare `{{field}}` in `template_html` swapped for `shown(field)`.
    Conditionals on `field` are left alone. Idempotent."""
    markup = shown(field)
    placeholder = "\x00stressed\x00"
    return (
        template_html.replace(markup, placeholder)
        .replace(f"{{{{{field}}}}}", markup)
        .replace(placeholder, markup)
    )


PLAIN_WORDS_SCRIPT = """<script>
(function () {
\tvar words = document.querySelectorAll(
\t\t'#russian, [id^="form-"][id$="-word"], .detail-value'
\t);
\tfor (var i = 0; i < words.length; i++) {
\t\tvar walker = document.createTreeWalker(words[i], NodeFilter.SHOW_TEXT);
\t\twhile (walker.nextNode()) {
\t\t\tvar node = walker.currentNode;
\t\t\tif (node.nodeValue.indexOf("\\u0301") !== -1)
\t\t\t\tnode.nodeValue = node.nodeValue.replace(/\\u0301/g, "");
\t\t}
\t}
})();
</script>"""

_WORD_MARKUP = ('id="russian"', '-word"', 'class="detail-value"')


def add_plain_words_script(template_html: str) -> str:
    """Show every word and form on this side without stress marks. Idempotent.

    Goes right after the side's last script, so it stays inside any
    `{{#field}}` guard around the whole side.
    """
    if PLAIN_WORDS_SCRIPT in template_html or not any(
        markup in template_html for markup in _WORD_MARKUP
    ):
        return template_html
    head, end, tail = template_html.rpartition("</script>")
    assert end, "a side showing a word always has a script"
    return f"{head}{end}\n{PLAIN_WORDS_SCRIPT}{tail}"
