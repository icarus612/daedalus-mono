# Known issues

## anki-tools: `anki-meaning-cards` refills a field cleared by hand

On a one-use word, a `Core Idea` cleared in Anki is filled again by the next run without
`--replace`. A cleared `Watch Out` or other single meaning field is refilled the same way. A hand
removal is recognised only when `Uses` is filled (`meaning_cards.py`, `_plan`). Fix in the follow-up
that removes `approved-note-changes.tsv`, before part two starts.

Saved from: immutable-meaning-cards-12-29-26 S1

## anki-tools: `anki-meaning-cards` recovery message is incomplete

When the before-and-after comparison fails, only field values are written back. The changed note
types (new fields, templates, styles) stay, so a full upload is still pending, and the error does not
say so (`meaning_cards.py`, `_apply`). Fix in the follow-up that removes
`approved-note-changes.tsv`, before part two starts.

Saved from: immutable-meaning-cards-12-29-26 S11
