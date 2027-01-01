# Spec: immutable-meaning-cards

### Ask of record

**12-29-26** — i want to make to cards in immutable words (minus nouns and derived adjectives) to have better cards. I want the english side and back aide as a whole tk be better. Words tend to have meanings that can be difficult to capture with a direct single word translation, especially more flexible words like these. I really wanna make sure I understand the underlying meaning of the word as opposed to just trying to map to direct translations.

**12-29-26 — appended, designs** — Draw up  a couple designes for the new cards

**12-29-26 — appended, timing** — to be clear you dont update anki thill things are on main right?

**12-29-26 — appended, design pick** — i want a combo of a and c. i dont like b.

**12-30-26 — appended, go-ahead** — Yes, but first you need to fix the pronouns. Some of the Russian ones have double meetings and the Russian cards don't differentiate very well.

**12-30-26 — appended, sample request** — show me

**12-31-26 — appended, card layout review** — Can you make all the coding cards have a dark mode too? I want the parts circled in the first image moved below the base words and audio. It should be what goes in the info section on the current cards (but still shone in english front(?). Explain to me what the part I circled in the second image is, and lastly, you lose all the colors on your night mode version they should still use colors, but things should just go lighter

**12-31-26 — appended, second layout review (marked picture, no words: circled-3-front.jpg)** — Stop asking me these fucking questions without showing me first

**12-31-26 — appended, third layout review (marked picture: circled-4-uses-replace-translation.png)** — Why are you only showing me the English front and English back and not the Russian front and Russian back?

**12-31-26 — appended, layout approved with one change (pictures: layout-approved-*.png)** — Use this layout, but always put the Russian audio up top (in other words use the structure of the Russian back for the English back as well.)

## Specs

| ID | Spec | Status |
|----|------|--------|
| S1 | Each of the 143 words in the plan's batch table (142 flexible words and несмотря на), including its paired-word cards such as в / во, has a one-sentence core idea in plain English that says more than its gloss | `open` |
| S2 | No card in Indeclinable Nouns, Derived Adverbs or any Mutable Words deck changes, except that Indeclinable Nouns share the lighter dark-mode colours of S13, and the 16 words the user deleted from Anki are not added back | `open` |
| S3 | The English front of a word with more than one use shows the deck header, the list of uses (use, English, and case for prepositions) in place of the translation and cue, then the core idea as a small info line; a one-use word shows its translation, cue and case pills in that place | `open` |
| S4 | The English side never shows the Russian word, any form of it, or any Russian text before the flip | `open` |
| S5 | After the flip, both card directions have one order: audio and the Russian word, the uses list (translation, cue and case pills for a one-use word), the info section (core idea, then the old note), each use with one Russian example and its English translation, then Watch out; a one-use word shows one or two examples; the headword and the new example sentences show no stress marks, and old notes display as before, marks included | `open` |
| S6 | A "Watch out" note shows only on words that have one stored; other cards show no empty label or gap | `open` |
| S7 | Every core idea, use, case and example has a recorded reference to a reputable source, and none rests on memory alone | `open` |
| S8 | A preview of rendered real cards is approved by the user before the bulk text is written: flexible word, one-use word, preposition with cases, longest word; phone width; light and dark | `open` |
| S9 | All new card text for part one is approved by the user in a before/after table before it enters the sources, starting with a pilot batch and then flexible words first | `open` |
| S10 | Existing Translation glosses and cues are identical before and after the change | `open` |
| S11 | Card identity, audio filenames, review history and due dates are identical before and after the change | `open` |
| S12 | The live Anki collection is written only after the change is merged to main | `open` |
| S13 | In dark mode every element that is coloured in light mode keeps its colour, only lighter, on both note types, and text has at least 4.5:1 contrast | `open` |
| S14 | For each word with a uses list, the uses cover every meaning in its current Translation, and the English front tells it apart from look-alike words without the cue; any gap or ambiguous front is marked in the approval table and decided by the user | `open` |

## Rounds

| Date | Change | Result |
|------|--------|--------|
| 12-30-26 | S1 narrowed to part one. Old value: every word in the four decks that is in the user's Anki. The scope is 361 words; the other 218 are S1 of immutable-meaning-cards-part-2-12-30-26 | open |
| 12-30-26 | S2 and S5 made more exact: deleted words stay out, no stress marks in the new Russian text. S9 limited to part one | open |
| 12-30-26 | Plan review round 1. S5 widened by the orchestrator from the user's standing rule, not a new user answer. Old value: Russian in the new text shows no stress marks | open |
| 12-30-26 | The orchestrator withdrew its own S5 change; the user's recorded rule lets old notes keep their marks. Old value: a card with new text shows no stress marks, old notes included | open |
| 12-31-26 | User's layout review. S5: the core idea moves into the info section on both backs; old value: a one-use word shows its core idea, gloss and one or two examples, with no place named for the core idea. S13 added. S2 gains the dark-mode exception for Indeclinable Nouns, which share the note type's styles; old value: no change at all. The coding cards' dark mode is separate work outside this plan | open |
| 12-31-26 | Layout approved by the user with one change: audio and the Russian word on top of the English back too. Old value of S3: The English side shows the deck header, core idea and gloss, plus a list of uses (use, English, and case for prepositions) when the word has more than one use. Old value of S5: After the flip, both card directions show the core idea as the first line of the info section, below the base words and audio, with the old note after it, then each use with one Russian example and its English translation; a one-use word shows one or two examples, with no uses list; the headword and the new example sentences show no stress marks, and old notes display as before, marks included. S14 added by the orchestrator, because the translation and cue no longer show on words with several uses; not a user answer | open |
