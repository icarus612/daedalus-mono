# Spec: immutable-meaning-cards

### Ask of record

**12-29-26** — i want to make to cards in immutable words (minus nouns and derived adjectives) to have better cards. I want the english side and back aide as a whole tk be better. Words tend to have meanings that can be difficult to capture with a direct single word translation, especially more flexible words like these. I really wanna make sure I understand the underlying meaning of the word as opposed to just trying to map to direct translations.

**12-29-26 — appended, designs** — Draw up  a couple designes for the new cards

**12-29-26 — appended, timing** — to be clear you dont update anki thill things are on main right?

**12-29-26 — appended, design pick** — i want a combo of a and c. i dont like b.

**12-30-26 — appended, go-ahead** — Yes, but first you need to fix the pronouns. Some of the Russian ones have double meetings and the Russian cards don't differentiate very well.

## Specs

| ID | Spec | Status |
|----|------|--------|
| S1 | Each of the 143 words in the plan's batch table (142 flexible words and несмотря на), including its paired-word cards such as в / во, has a one-sentence core idea in plain English that says more than its gloss | `open` |
| S2 | No card in Indeclinable Nouns, Derived Adverbs or any Mutable Words deck changes, and the 16 words the user deleted from Anki are not added back | `open` |
| S3 | The English side shows the deck header, core idea and gloss, plus a list of uses (use, English, and case for prepositions) when the word has more than one use | `open` |
| S4 | The English side never shows the Russian word, any form of it, or any Russian text before the flip | `open` |
| S5 | After the flip, both card directions show each use with one Russian example and its English translation; a one-use word shows its core idea, gloss and one or two examples, with no uses list; the headword and the new example sentences show no stress marks, and old notes display as before, marks included | `open` |
| S6 | A "Watch out" note shows only on words that have one stored; other cards show no empty label or gap | `open` |
| S7 | Every core idea, use, case and example has a recorded reference to a reputable source, and none rests on memory alone | `open` |
| S8 | A preview of rendered real cards is approved by the user before the bulk text is written: flexible word, one-use word, preposition with cases, longest word; phone width; light and dark | `open` |
| S9 | All new card text for part one is approved by the user in a before/after table before it enters the sources, starting with a pilot batch and then flexible words first | `open` |
| S10 | Existing Translation glosses and cues are identical before and after the change | `open` |
| S11 | Card identity, audio filenames, review history and due dates are identical before and after the change | `open` |
| S12 | The live Anki collection is written only after the change is merged to main | `open` |

## Rounds

| Date | Change | Result |
|------|--------|--------|
| 12-30-26 | S1 narrowed to part one. Old value: every word in the four decks that is in the user's Anki. The scope is 361 words; the other 218 are S1 of immutable-meaning-cards-part-2-12-30-26 | open |
| 12-30-26 | S2 and S5 made more exact: deleted words stay out, no stress marks in the new Russian text. S9 limited to part one | open |
| 12-30-26 | Plan review round 1. S5 widened by the orchestrator from the user's standing rule, not a new user answer. Old value: Russian in the new text shows no stress marks | open |
| 12-30-26 | The orchestrator withdrew its own S5 change; the user's recorded rule lets old notes keep their marks. Old value: a card with new text shows no stress marks, old notes included | open |
