"""Headword fields hold the plain word; each has a `... Stressed` partner that
the card templates display, falling back to the plain word when it is empty.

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
    """The template markup that displays `field`'s stressed partner, or
    `field` itself when the partner is empty."""
    stressed = STRESSED_FIELDS[field]
    return (
        f"{{{{#{stressed}}}}}{{{{{stressed}}}}}{{{{/{stressed}}}}}"
        f"{{{{^{stressed}}}}}{{{{{field}}}}}{{{{/{stressed}}}}}"
    )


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
